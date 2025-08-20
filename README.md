1. Create virtualenv and install `pip install -r requirements.txt`
2. Ensure MySQL running and DATABASE_URL set (or use docker-compose)
3. Create database `file_service`
4. Export env vars from `.env.example`
5. Run `uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`


Auth: POST /auth/login -> Authorization: Bearer <token>
Upload: POST /files (multipart form)
Progress: GET /files/{id}/progress or WS /ws/files/{id} or SSE /files/{id}/events
Get content: GET /files/{id}
List: GET /files
Delete: DELETE /files/{id}


---


If you want, I can:
- add `requirements.txt` to the canvas as a separate file (done above),
- create a `postman_collection.json` example,
- add a `dockerfile` for the web service,
- or finish wiring a simple `progress_manager.connect` implementation to hold websockets.


Tell me which next addition you want and I will add it into the canvas.