from fastapi import APIRouter, HTTPException
from app.schemas import Token, LoginRequest
from app.auth import create_access_token, AUTH_USERNAME, AUTH_PASSWORD

router = APIRouter()

@router.post('/auth/login', response_model=Token)
async def login(req: LoginRequest):
    if req.username == AUTH_USERNAME and req.password == AUTH_PASSWORD:
        token = create_access_token({"sub": req.username})
        return {"access_token": token, "token_type": "bearer"}
    raise HTTPException(status_code=401, detail='Invalid credentials')