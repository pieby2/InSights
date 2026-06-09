from fastapi import APIRouter, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from app.db.base import get_db
from app.db.models import AlertRule, Notification
from app.api.auth import get_current_user

router = APIRouter()

@router.post("/api/alerts/read/{notification_id}")
async def mark_alert_read(notification_id: int, db=Depends(get_db), user=Depends(get_current_user)):
    if not user: return RedirectResponse("/auth/sign-in", status_code=303)
    n = await db.get(Notification, notification_id)
    if n and n.user_id == user.id:
        n.is_read = True
        await db.commit()
    return RedirectResponse("/dashboard", status_code=303)
