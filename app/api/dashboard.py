from fastapi import APIRouter, Request, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy import select, func
from app.db.base import get_db
from app.db.models import Channel, TrackedChannel, Notification, Video, VideoInsight
from app.api.auth import get_current_user

router = APIRouter()

@router.get("/dashboard")
async def dashboard_page(request: Request, db=Depends(get_db), user=Depends(get_current_user)):
    if not user: return RedirectResponse("/auth/sign-in", status_code=303)
    
    tc_res = await db.execute(select(TrackedChannel).where(TrackedChannel.user_id == user.id))
    tracked = tc_res.scalars().all()
    channel_ids = [t.channel_id for t in tracked]
    
    channels = []
    if channel_ids:
        c_res = await db.execute(select(Channel).where(Channel.id.in_(channel_ids)))
        channels = c_res.scalars().all()
        
    n_res = await db.execute(select(Notification).where(Notification.user_id == user.id).order_by(Notification.created_at.desc()).limit(10))
    notifications = n_res.scalars().all()
    
    # Aggregate stats
    total_channels = len(channels)
    
    # Count analyzed videos across tracked channels
    total_videos_analyzed = 0
    avg_sentiment = 0.0
    if channel_ids:
        vid_count_res = await db.execute(
            select(func.count(Video.id)).where(Video.channel_id.in_(channel_ids), Video.status == "done")
        )
        total_videos_analyzed = vid_count_res.scalar() or 0
        
        # Average sentiment across all insights for tracked channels
        avg_res = await db.execute(
            select(func.avg(VideoInsight.overall_sentiment))
            .join(Video, VideoInsight.video_id == Video.id)
            .where(Video.channel_id.in_(channel_ids))
        )
        avg_sentiment = round(avg_res.scalar() or 0.0, 1)
    
    # Unread notifications count
    unread_res = await db.execute(
        select(func.count(Notification.id)).where(Notification.user_id == user.id, Notification.is_read == False)
    )
    unread_count = unread_res.scalar() or 0
    
    stats = {
        "total_channels": total_channels,
        "total_videos_analyzed": total_videos_analyzed,
        "avg_sentiment": avg_sentiment,
        "unread_count": unread_count,
    }
    
    return request.app.state.templates.TemplateResponse(
        request=request, name="dashboard.html",
        context={"request": request, "user": user, "channels": channels, "notifications": notifications, "stats": stats}
    )
