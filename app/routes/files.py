import os
import uuid
import json
import asyncio
from typing import List

from fastapi import APIRouter, UploadFile, File, Depends, BackgroundTasks, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth import get_current_user
from app import models
from app.schemas import ProgressResponse, FileItem
from app.tasks import parse_file_and_store, progress_manager, update_progress

router = APIRouter()

DATA_DIR = os.getenv('DATA_DIR', './data')
os.makedirs(DATA_DIR, exist_ok=True)


# Upload route
@router.post('/files')
async def upload_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    username: str = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    file_id = str(uuid.uuid4())
    safe_name = file.filename or f'upload_{file_id}'
    save_path = os.path.join(DATA_DIR, f"{file_id}_{safe_name}")

    try:
        # stream file to disk in 1MB chunks to avoid high memory usage
        with open(save_path, 'wb') as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {e}")
    finally:
        await file.close()

    rec = models.FileRecord(
        id=file_id,
        filename=safe_name,
        content_type=file.content_type,
        path=save_path,
        status='processing',
        progress=0,
    )
    db.add(rec)
    db.commit()

    # schedule parsing as a background task
    background_tasks.add_task(parse_file_and_store, db, file_id, save_path, safe_name)

    return {"file_id": file_id, "filename": safe_name, "status": rec.status}


# Progress
@router.get('/files/{file_id}/progress')
async def get_progress(file_id: str, username: str = Depends(get_current_user), db: Session = Depends(get_db)):
    rec = db.get(models.FileRecord, file_id)
    if not rec:
        raise HTTPException(status_code=404, detail='File not found')
    return {"file_id": file_id, "status": rec.status, "progress": rec.progress, "error": rec.error}


# Get parsed content
@router.get('/files/{file_id}')
async def get_file_content(file_id: str, username: str = Depends(get_current_user), db: Session = Depends(get_db)):
    rec = db.get(models.FileRecord, file_id)
    if not rec:
        raise HTTPException(status_code=404, detail='File not found')
    if rec.status != 'ready':
        return JSONResponse({"message": "File upload or processing in progress. Please try again later."}, status_code=202)

    parsed = db.get(models.ParsedContent, file_id)
    if not parsed or not parsed.content_json:
        return {"file_id": file_id, "content": []}
    try:
        content = json.loads(parsed.content_json)
    except Exception:
        content = parsed.content_json
    return {"file_id": file_id, "filename": rec.filename, "content": content}


# List files
@router.get('/files', response_model=List[FileItem])
async def list_files(username: str = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(models.FileRecord).order_by(models.FileRecord.created_at.desc()).all()
    return [
        FileItem(
            id=r.id,
            filename=r.filename,
            status=r.status,
            progress=r.progress,
            created_at=r.created_at,
        )
        for r in q
    ]


# Delete file
@router.delete('/files/{file_id}')
async def delete_file(file_id: str, username: str = Depends(get_current_user), db: Session = Depends(get_db)):
    rec = db.get(models.FileRecord, file_id)
    if not rec:
        raise HTTPException(status_code=404, detail='File not found')

    parsed = db.get(models.ParsedContent, file_id)
    if parsed:
        db.delete(parsed)

    try:
        if os.path.exists(rec.path):
            os.remove(rec.path)
    except Exception:
        pass

    db.delete(rec)
    db.commit()
    return {"deleted": file_id}


# WebSocket progress
@router.websocket('/ws/files/{file_id}')
async def ws_progress(websocket: WebSocket, file_id: str):
    # Note: authentication isn't applied here; add token handling on the WS client if needed
    await websocket.accept()
    try:
        # progress_manager is expected to implement connect/disconnect that accept websocket
        await progress_manager.connect(file_id, websocket)
        while True:
            # keep the connection alive; client can send ping messages if desired
            await websocket.receive_text()
    except WebSocketDisconnect:
        progress_manager.disconnect(file_id, websocket)
    except Exception:
        # ensure we unregister websocket on unexpected exceptions
        progress_manager.disconnect(file_id, websocket)


# SSE progress
@router.get('/files/{file_id}/events')
async def sse_progress(file_id: str, username: str = Depends(get_current_user), db: Session = Depends(get_db)):
    async def event_stream():
        while True:
            rec = db.get(models.FileRecord, file_id)
            if not rec:
                # SSE: each event must end with a blank line
                yield f"data: {json.dumps({'error': 'not found'})}\n\n"
                break

            payload = {"file_id": file_id, "status": rec.status, "progress": rec.progress, "error": rec.error}
            yield f"data: {json.dumps(payload)}\n\n"

            if rec.status in ('ready', 'failed'):
                break
            await asyncio.sleep(1)

    return StreamingResponse(event_stream(), media_type='text/event-stream')
