from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Float, DateTime
from database import Base


class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, nullable=False)
    status = Column(String, default="pending")
    progress = Column(Integer, default=0)
    transcript = Column(Text, nullable=True)
    audit = Column(Text, nullable=True)
    model_used = Column(String, nullable=True)
    duration_sec = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    error_msg = Column(Text, nullable=True)
