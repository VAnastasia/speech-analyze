from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class UploadResponse(BaseModel):
    job_id: int


class StatusResponse(BaseModel):
    job_id: int
    filename: str
    status: str
    progress: int
    error_msg: Optional[str] = None


class ResultResponse(BaseModel):
    job_id: int
    filename: str
    transcript: Optional[str] = None
    audit: Optional[str] = None
    model_used: Optional[str] = None
    duration_sec: Optional[float] = None

    class Config:
        from_attributes = True


class HistoryItem(BaseModel):
    id: int
    filename: str
    status: str
    created_at: datetime
    model_used: Optional[str] = None
    audit_preview: Optional[str] = None

    class Config:
        from_attributes = True


class SettingsRequest(BaseModel):
    model: str
    language: str


class SettingsResponse(BaseModel):
    model: str
    language: str


class ModelItem(BaseModel):
    id: str
    name: str
    provider: str
