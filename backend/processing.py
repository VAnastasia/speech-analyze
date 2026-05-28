import base64
import logging
import math
import os
import subprocess
import tempfile
import traceback
from pathlib import Path
from typing import Callable

import httpx
import openai

from database import SessionLocal
from models import Meeting

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)


def _positive_int_env(name: str, default: int) -> int:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be an integer") from exc
    if value <= 0:
        raise RuntimeError(f"{name} must be greater than 0")
    return value


OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "openai/whisper-large-v3-turbo")
_current_model = os.getenv("DEFAULT_MODEL", "openai/gpt-4o-mini")
_current_language = os.getenv("DEFAULT_LANGUAGE", "ru")

CHUNK_DURATION_SEC = _positive_int_env("TRANSCRIPTION_CHUNK_DURATION_SEC", 300)
MAX_DIRECT_SIZE = 25 * 1024 * 1024  # 25 MB
FFMPEG_TIMEOUT_SEC = _positive_int_env("FFMPEG_TIMEOUT_SEC", 600)
OPENROUTER_STT_TIMEOUT_SEC = _positive_int_env("OPENROUTER_STT_TIMEOUT_SEC", 300)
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


def _run_media_command(command: list[str], timeout: int, description: str) -> subprocess.CompletedProcess:
    logger.info("Running %s: %s", description, " ".join(command))
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"{description} timed out after {timeout} seconds") from exc

    if result.returncode != 0:
        stderr = (result.stderr or "").strip()
        stdout = (result.stdout or "").strip()
        details = stderr or stdout or f"exit code {result.returncode}"
        raise RuntimeError(f"{description} failed: {details}")

    return result


def _probe_duration_sec(file_path: str) -> float:
    logger.info("Probing audio duration: path=%s", file_path)
    result = _run_media_command(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            file_path,
        ],
        FFMPEG_TIMEOUT_SEC,
        "ffprobe duration",
    )

    raw_duration = result.stdout.strip()
    try:
        duration_sec = float(raw_duration)
    except ValueError as exc:
        raise RuntimeError(f"ffprobe returned invalid duration: {raw_duration!r}") from exc

    if duration_sec <= 0:
        raise RuntimeError(f"ffprobe returned non-positive duration: {duration_sec}")

    logger.info("Audio duration detected: path=%s duration_sec=%.2f", file_path, duration_sec)
    return duration_sec


def _export_audio_chunk(source_path: str, chunk_path: str, start_sec: float, duration_sec: float):
    logger.info(
        "Exporting audio chunk with ffmpeg: source=%s chunk=%s start_sec=%.2f duration_sec=%.2f",
        source_path,
        chunk_path,
        start_sec,
        duration_sec,
    )
    _run_media_command(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{start_sec:.3f}",
            "-t",
            f"{duration_sec:.3f}",
            "-i",
            source_path,
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-b:a",
            "64k",
            "-y",
            chunk_path,
        ],
        FFMPEG_TIMEOUT_SEC,
        "ffmpeg chunk export",
    )


def _transcribe_with_openrouter(file_path: str, audio_format: str, language: str) -> str:
    file_size = os.path.getsize(file_path)
    logger.info(
        "Sending audio to OpenRouter STT: path=%s size_mb=%.2f format=%s language=%s model=%s",
        file_path,
        file_size / 1024 / 1024,
        audio_format,
        language,
        WHISPER_MODEL,
    )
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
            timeout=OPENROUTER_STT_TIMEOUT_SEC,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        logger.exception(
            "OpenRouter STT returned HTTP error: status=%s response=%s",
            exc.response.status_code,
            exc.response.text,
        )
        raise RuntimeError(
            f"OpenRouter transcription failed: {exc.response.status_code} {exc.response.text}"
        ) from exc
    except httpx.HTTPError as exc:
        logger.exception("OpenRouter STT request failed")
        raise RuntimeError(f"OpenRouter transcription request failed: {exc}") from exc

    data = response.json()
    text = data.get("text")
    if not isinstance(text, str):
        raise RuntimeError("OpenRouter transcription response did not include text")
    logger.info("OpenRouter STT response received: text_chars=%s", len(text))
    return text


def transcribe_file(
    file_path: str,
    language: str,
    on_progress: Callable[[int], None] | None = None,
) -> tuple[str, float]:
    file_size = os.path.getsize(file_path)
    logger.info("Starting transcription: path=%s size_mb=%.2f", file_path, file_size / 1024 / 1024)
    duration_sec = _probe_duration_sec(file_path)

    if file_size <= MAX_DIRECT_SIZE:
        transcript = _transcribe_with_openrouter(file_path, _audio_format(file_path), language)
        if on_progress:
            on_progress(60)
        logger.info("Direct transcription finished: duration_sec=%.2f", duration_sec)
        return transcript, duration_sec

    total_chunks = max(1, math.ceil(duration_sec / CHUNK_DURATION_SEC))
    chunks_text = []
    logger.info(
        "Large file transcription will use chunks: duration_sec=%.2f chunk_duration_sec=%s total_chunks=%s",
        duration_sec,
        CHUNK_DURATION_SEC,
        total_chunks,
    )

    with tempfile.TemporaryDirectory() as tmp_dir:
        for idx in range(total_chunks):
            start_sec = idx * CHUNK_DURATION_SEC
            chunk_duration_sec = min(CHUNK_DURATION_SEC, duration_sec - start_sec)
            chunk_path = os.path.join(tmp_dir, f"chunk_{idx}.mp3")
            _export_audio_chunk(file_path, chunk_path, start_sec, chunk_duration_sec)
            chunk_size = os.path.getsize(chunk_path)
            if chunk_size > MAX_DIRECT_SIZE:
                raise RuntimeError(
                    "Transcription chunk is too large after export: "
                    f"chunk={idx + 1}/{total_chunks}, size_mb={chunk_size / 1024 / 1024:.2f}, "
                    f"limit_mb={MAX_DIRECT_SIZE / 1024 / 1024:.0f}"
                )

            logger.info(
                "Transcribing chunk %s/%s: start_sec=%.2f end_sec=%.2f size_mb=%.2f",
                idx + 1,
                total_chunks,
                start_sec,
                start_sec + chunk_duration_sec,
                chunk_size / 1024 / 1024,
            )
            chunks_text.append(_transcribe_with_openrouter(chunk_path, "mp3", language))
            os.remove(chunk_path)
            if on_progress:
                on_progress(min(60, 10 + math.floor(((idx + 1) / total_chunks) * 50)))

    logger.info("Chunked transcription finished: chunks=%s duration_sec=%.2f", total_chunks, duration_sec)
    return " ".join(chunks_text), duration_sec


def analyze_transcript(transcript: str, model: str) -> str:
    logger.info("Starting transcript analysis: transcript_chars=%s model=%s", len(transcript), model)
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
    content = response.choices[0].message.content
    logger.info("Transcript analysis finished: audit_chars=%s", len(content or ""))
    return content


def process_meeting(job_id: int, file_path: str, settings: dict):
    db = SessionLocal()
    try:
        logger.info("Processing meeting started: job_id=%s file_path=%s settings=%s", job_id, file_path, settings)
        _update_meeting(db, job_id, status="transcribing", progress=10)

        def update_transcription_progress(progress: int):
            _update_meeting(db, job_id, status="transcribing", progress=progress)

        transcript, duration_sec = transcribe_file(
            file_path,
            settings["language"],
            on_progress=update_transcription_progress,
        )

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
        logger.info("Processing meeting finished: job_id=%s", job_id)
    except Exception:
        logger.exception("Processing meeting failed: job_id=%s file_path=%s", job_id, file_path)
        error_msg = traceback.format_exc()
        _update_meeting(db, job_id, status="error", error_msg=error_msg)
    finally:
        db.close()
        if os.path.exists(file_path):
            logger.info("Removing uploaded file: job_id=%s file_path=%s", job_id, file_path)
            os.remove(file_path)
