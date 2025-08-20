import os
from fastapi import FastAPI
from app.database import engine
from app import models
from app.routes import auth as auth_routes
from app.routes import files as files_routes

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title='File Parser CRUD API')
app.include_router(auth_routes.router)
app.include_router(files_routes.router)

@app.get('/')
async def root():
    return {"service":"file-parser-api","status":"ok"}