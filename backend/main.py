import logging
import os
import time
import uuid
from contextlib import asynccontextmanager
from typing import Optional

import aiofiles
import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from database import SessionLocal, get_db, init_db
from models import Meeting
from processing import get_settings, process_meeting, update_settings
from schemas import (
    HistoryItem,
    ModelItem,
    ResultResponse,
    SettingsRequest,
    SettingsResponse,
    StatusResponse,
    UploadResponse,
)

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE_MB", "500")) * 1024 * 1024
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

ALLOWED_CONTENT_TYPES = {
    "audio/mpeg",
    "audio/mp3",
    "audio/wav",
    "audio/x-wav",
    "audio/mp4",
    "audio/m4a",
    "audio/x-m4a",
    "audio/ogg",
    "video/mp4",
    "application/octet-stream",
}
ALLOWED_EXTENSIONS = {".mp4", ".mp3", ".wav", ".m4a", ".ogg"}

_models_cache: dict = {"data": None, "ts": 0}
MODELS_CACHE_TTL = 300
ACTIVE_STATUSES = {"pending", "transcribing", "analyzing"}


def _mark_interrupted_jobs():
    db = SessionLocal()
    try:
        interrupted = (
            db.query(Meeting)
            .filter(Meeting.status.in_(ACTIVE_STATUSES))
            .update(
                {
                    "status": "error",
                    "error_msg": "Job was interrupted by backend restart before it could finish.",
                },
                synchronize_session=False,
            )
        )
        db.commit()
        if interrupted:
            logger.warning("Marked interrupted jobs as error: count=%s", interrupted)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    os.makedirs("uploads", exist_ok=True)
    _mark_interrupted_jobs()
    yield


app = FastAPI(title="MeetingLens API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://frontend:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/api/upload", response_model=UploadResponse)
async def upload_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}")

    logger.info(
        "Upload started: filename=%s content_type=%s",
        file.filename,
        file.content_type,
    )
    safe_name = f"{uuid.uuid4()}{ext}"
    file_path = os.path.join("uploads", safe_name)
    size = 0

    async with aiofiles.open(file_path, "wb") as out:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_FILE_SIZE:
                await out.close()
                os.remove(file_path)
                logger.warning(
                    "Upload rejected because file is too large: filename=%s size_mb=%.2f limit_mb=%.2f",
                    file.filename,
                    size / 1024 / 1024,
                    MAX_FILE_SIZE / 1024 / 1024,
                )
                raise HTTPException(status_code=413, detail="File too large")
            await out.write(chunk)

    meeting = Meeting(filename=file.filename, status="pending", progress=0)
    db.add(meeting)
    db.commit()
    db.refresh(meeting)

    settings = get_settings()
    background_tasks.add_task(process_meeting, meeting.id, file_path, settings)
    logger.info(
        "Upload accepted: job_id=%s filename=%s stored_path=%s size_mb=%.2f",
        meeting.id,
        file.filename,
        file_path,
        size / 1024 / 1024,
    )

    return UploadResponse(job_id=meeting.id)


@app.get("/api/status/{job_id}", response_model=StatusResponse)
def get_status(job_id: int, db: Session = Depends(get_db)):
    meeting = db.query(Meeting).filter(Meeting.id == job_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Job not found")
    return StatusResponse(
        job_id=meeting.id,
        filename=meeting.filename,
        status=meeting.status,
        progress=meeting.progress,
        error_msg=meeting.error_msg,
    )


@app.get("/api/result/{job_id}", response_model=ResultResponse)
def get_result(job_id: int, db: Session = Depends(get_db)):
    meeting = db.query(Meeting).filter(Meeting.id == job_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Job not found")
    return ResultResponse(
        job_id=meeting.id,
        filename=meeting.filename,
        transcript=meeting.transcript,
        audit=meeting.audit,
        model_used=meeting.model_used,
        duration_sec=meeting.duration_sec,
    )


@app.get("/api/history", response_model=list[HistoryItem])
def get_history(db: Session = Depends(get_db)):
    meetings = (
        db.query(Meeting).order_by(Meeting.created_at.desc()).limit(20).all()
    )
    result = []
    for m in meetings:
        result.append(
            HistoryItem(
                id=m.id,
                filename=m.filename,
                status=m.status,
                created_at=m.created_at,
                model_used=m.model_used,
                audit_preview=m.audit[:100] if m.audit else None,
            )
        )
    return result


@app.get("/api/models", response_model=list[ModelItem])
async def get_models():
    now = time.time()
    if _models_cache["data"] and now - _models_cache["ts"] < MODELS_CACHE_TTL:
        return _models_cache["data"]

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(
                "https://openrouter.ai/api/v1/models",
                headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}"},
            )
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        return _get_default_models()

    models = []
    for m in data.get("data", []):
        model_id = m.get("id", "")
        name = m.get("name", model_id)
        provider = model_id.split("/")[0] if "/" in model_id else "other"
        models.append(ModelItem(id=model_id, name=name, provider=provider))

    _models_cache["data"] = models
    _models_cache["ts"] = now
    return models


def _get_default_models() -> list[ModelItem]:
    return [
        ModelItem(id="openai/gpt-4o-mini", name="GPT-4o Mini", provider="openai"),
        ModelItem(id="openai/gpt-4o", name="GPT-4o", provider="openai"),
        ModelItem(id="anthropic/claude-3-5-sonnet", name="Claude 3.5 Sonnet", provider="anthropic"),
        ModelItem(id="anthropic/claude-3-haiku", name="Claude 3 Haiku", provider="anthropic"),
        ModelItem(id="google/gemini-flash-1.5", name="Gemini Flash 1.5", provider="google"),
        ModelItem(id="meta-llama/llama-3.1-70b-instruct", name="Llama 3.1 70B", provider="meta-llama"),
    ]


@app.post("/api/settings", response_model=SettingsResponse)
def save_settings(body: SettingsRequest):
    update_settings(body.model, body.language)
    return SettingsResponse(model=body.model, language=body.language)


@app.get("/api/settings", response_model=SettingsResponse)
def load_settings():
    s = get_settings()
    return SettingsResponse(model=s["model"], language=s["language"])
