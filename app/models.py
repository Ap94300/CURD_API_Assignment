from sqlalchemy import Column, String, Integer, DateTime, Text
from datetime import datetime
from .database import Base


class FileRecord(Base):
    __tablename__ = "files"
    id = Column(String(36), primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    content_type = Column(String(255), nullable=True)
    path = Column(String(1024), nullable=False)
    status = Column(String(32), default="uploading")
    progress = Column(Integer, default=0)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ParsedContent(Base):
    __tablename__ = "file_parsed"
    id = Column(String(36), primary_key=True)
    content_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)