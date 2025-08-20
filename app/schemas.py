from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    username: str
    password: str


class FileItem(BaseModel):
    id: str
    filename: str
    status: str
    progress: int
    created_at: datetime


class ProgressResponse(BaseModel):
    file_id: str
    status: str
    progress: int
    error: Optional[str] = None