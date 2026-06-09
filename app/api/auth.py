from fastapi import APIRouter, Request, Form, Depends
from fastapi.responses import RedirectResponse
import bcrypt
from jose import jwt
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from app.db.base import get_db
from app.db.models import User
from app.config import settings

router = APIRouter()


def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)

async def get_current_user(request: Request, db=Depends(get_db)):
    token = request.cookies.get("access_token")
    if not token: return None
    try:
        if token.startswith("Bearer "):
            token = token[7:]
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        user_id = payload.get("sub")
        if user_id is None: return None
        result = await db.execute(select(User).where(User.id == int(user_id)))
        return result.scalar_one_or_none()
    except Exception:
        return None

@router.get("/auth/sign-in")
async def sign_in_page(request: Request):
    return request.app.state.templates.TemplateResponse(request=request, name="auth/sign_in.html", context={"request": request})

@router.get("/auth/sign-up")
async def sign_up_page(request: Request):
    return request.app.state.templates.TemplateResponse(request=request, name="auth/sign_up.html", context={"request": request})

@router.post("/api/auth/register")
async def register(email: str = Form(...), password: str = Form(...), display_name: str = Form(""), db=Depends(get_db)):
    result = await db.execute(select(User).where(User.email == email))
    if result.scalar_one_or_none():
        return RedirectResponse("/auth/sign-in", status_code=303)
    hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    user = User(email=email, hashed_password=hashed, display_name=display_name)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    response = RedirectResponse("/dashboard", status_code=303)
    response.set_cookie(key="access_token", value=f"Bearer {create_access_token({'sub': str(user.id)})}", httponly=True)
    return response

@router.post("/api/auth/login")
async def login(email: str = Form(...), password: str = Form(...), db=Depends(get_db)):
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user or not bcrypt.checkpw(password.encode('utf-8'), user.hashed_password.encode('utf-8')):
        return RedirectResponse("/auth/sign-in", status_code=303)
    response = RedirectResponse("/dashboard", status_code=303)
    response.set_cookie(key="access_token", value=f"Bearer {create_access_token({'sub': str(user.id)})}", httponly=True)
    return response

@router.post("/api/auth/logout")
async def logout():
    response = RedirectResponse("/", status_code=303)
    response.delete_cookie("access_token")
    return response
