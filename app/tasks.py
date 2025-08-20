import os
import json
import asyncio
import pandas as pd
from typing import Any, Dict, List
from sqlalchemy.orm import Session
from .models import ParsedContent, FileRecord

# In-memory progress subscribers for WebSocket
class ProgressManager:
    def __init__(self):
        self.subs = {}  # file_id -> list of websockets

    async def broadcast(self, file_id: str, payload: dict):
        # placeholder: websockets will call this manager from route file
        pass

progress_manager = ProgressManager()

async def update_progress(db: Session, file_id: str, status: str = None, progress: int = None, error: str = None):
    rec = db.get(FileRecord, file_id)
    if not rec:
        return
    if status is not None:
        rec.status = status
    if progress is not None:
        rec.progress = max(0, min(100, int(progress)))
    if error is not None:
        rec.error = error
    db.add(rec)
    db.commit()
    # Broadcast via progress_manager (if websockets attached)
    try:
        await progress_manager.broadcast(file_id, {
            "file_id": file_id,
            "status": rec.status,
            "progress": rec.progress,
            "error": rec.error,
        })
    except Exception:
        pass

async def parse_file_and_store(db: Session, file_id: str, path: str, filename: str):
    try:
        await update_progress(db, file_id, status="processing", progress=0)
        ext = os.path.splitext(filename)[1].lower()
        rows = []
        if ext == ".csv":
            total = os.path.getsize(path)
            processed = 0
            with open(path, "rb") as f:
                while True:
                    chunk = f.read(1024*1024)
                    if not chunk:
                        break
                    processed += len(chunk)
                    await update_progress(db, file_id, progress=int(processed * 40 / total))
            df = pd.read_csv(path)
            rows = df.to_dict(orient="records")
            await update_progress(db, file_id, progress=90)
        elif ext in (".xls", ".xlsx"):
            df = pd.read_excel(path)
            rows = df.to_dict(orient="records")
            await update_progress(db, file_id, progress=90)
        elif ext == ".json":
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            rows = data if isinstance(data, list) else [data]
            await update_progress(db, file_id, progress=90)
        else:
            rows = [{"note": f"Unsupported parser for {ext}. File stored only."}]
            await update_progress(db, file_id, progress=70)

        serialized = json.dumps(rows)
        existing = db.get(ParsedContent, file_id)
        if existing:
            existing.content_json = serialized
            db.add(existing)
        else:
            db.add(ParsedContent(id=file_id, content_json=serialized))
        db.commit()
        await update_progress(db, file_id, status="ready", progress=100)
    except Exception as e:
        await update_progress(db, file_id, status="failed", progress=0, error=str(e))