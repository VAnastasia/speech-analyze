import base64
import os
import tempfile
import traceback
from pathlib import Path

import httpx
import openai
from pydub import AudioSegment

from database import SessionLocal
from models import Meeting

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "openai/whisper-large-v3-turbo")
_current_model = os.getenv("DEFAULT_MODEL", "openai/gpt-4o-mini")
_current_language = os.getenv("DEFAULT_LANGUAGE", "ru")

CHUNK_DURATION_MS = 600_000  # 10 minutes
MAX_DIRECT_SIZE = 25 * 1024 * 1024  # 25 MB
OPENROUTER_STT_URL = "https://openrouter.ai/api/v1/audio/transcriptions"

_system_prompt: str | None = None


def get_system_prompt() -> str:
    global _system_prompt
    if _system_prompt is None:
        prompt_path = next(
            (
                path
                for path in (
                    Path(os.getenv("SYSTEM_PROMPT_PATH", "")),
                    Path(__file__).resolve().parent / "prompt.md",
                    Path(__file__).resolve().parent.parent / "prompt.md",
                )
                if str(path) != "." and path.exists()
            ),
            None,
        )
        if prompt_path is None:
            raise FileNotFoundError("System prompt file prompt.md was not found")
        _system_prompt = prompt_path.read_text(encoding="utf-8")
    return _system_prompt


def get_settings() -> dict:
    return {"model": _current_model, "language": _current_language}


def update_settings(model: str, language: str):
    global _current_model, _current_language
    _current_model = model
    _current_language = language


def _update_meeting(db, job_id: int, **kwargs):
    db.query(Meeting).filter(Meeting.id == job_id).update(kwargs)
    db.commit()


def _require_openrouter_api_key() -> str:
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is required for transcription and analysis")
    return OPENROUTER_API_KEY


def _audio_format(file_path: str) -> str:
    return Path(file_path).suffix.lower().lstrip(".")


def _transcribe_with_openrouter(file_path: str, audio_format: str, language: str) -> str:
    with open(file_path, "rb") as f:
        audio_base64 = base64.b64encode(f.read()).decode("utf-8")

    payload = {
        "model": WHISPER_MODEL,
        "input_audio": {
            "data": audio_base64,
            "format": audio_format,
        },
    }
    if language != "auto":
        payload["language"] = language

    try:
        response = httpx.post(
            OPENROUTER_STT_URL,
            headers={
                "Authorization": f"Bearer {_require_openrouter_api_key()}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=120,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(
            f"OpenRouter transcription failed: {exc.response.status_code} {exc.response.text}"
        ) from exc
    except httpx.HTTPError as exc:
        raise RuntimeError(f"OpenRouter transcription request failed: {exc}") from exc

    data = response.json()
    text = data.get("text")
    if not isinstance(text, str):
        raise RuntimeError("OpenRouter transcription response did not include text")
    return text


def transcribe_file(file_path: str, language: str) -> tuple[str, float]:
    file_size = os.path.getsize(file_path)

    if file_size <= MAX_DIRECT_SIZE:
        transcript = _transcribe_with_openrouter(file_path, _audio_format(file_path), language)
        audio = AudioSegment.from_file(file_path)
        duration_sec = len(audio) / 1000.0
        return transcript, duration_sec

    audio = AudioSegment.from_file(file_path)
    duration_sec = len(audio) / 1000.0
    total_ms = len(audio)
    chunks_text = []

    with tempfile.TemporaryDirectory() as tmp_dir:
        start = 0
        idx = 0
        while start < total_ms:
            end = min(start + CHUNK_DURATION_MS, total_ms)
            chunk = audio[start:end]
            chunk_path = os.path.join(tmp_dir, f"chunk_{idx}.mp3")
            chunk.export(chunk_path, format="mp3", bitrate="128k")

            chunks_text.append(_transcribe_with_openrouter(chunk_path, "mp3", language))
            start = end
            idx += 1

    return " ".join(chunks_text), duration_sec


def analyze_transcript(transcript: str, model: str) -> str:
    client = openai.OpenAI(
        api_key=_require_openrouter_api_key(),
        base_url="https://openrouter.ai/api/v1",
    )
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": get_system_prompt()},
            {"role": "user", "content": transcript},
        ],
    )
    return response.choices[0].message.content


def process_meeting(job_id: int, file_path: str, settings: dict):
    db = SessionLocal()
    try:
        _update_meeting(db, job_id, status="transcribing", progress=10)

        transcript, duration_sec = transcribe_file(file_path, settings["language"])

        _update_meeting(
            db, job_id,
            status="analyzing",
            progress=60,
            transcript=transcript,
            duration_sec=duration_sec,
        )

        audit = analyze_transcript(transcript, settings["model"])

        _update_meeting(
            db, job_id,
            status="done",
            progress=100,
            audit=audit,
            model_used=settings["model"],
        )
    except Exception:
        error_msg = traceback.format_exc()
        _update_meeting(db, job_id, status="error", error_msg=error_msg)
    finally:
        db.close()
        if os.path.exists(file_path):
            os.remove(file_path)
