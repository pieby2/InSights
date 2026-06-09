from fastapi import APIRouter, Request, Depends
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from app.db.base import get_db
from app.db.models import Channel, Video, VideoInsight
from app.api.auth import get_current_user

router = APIRouter()

@router.get("/browse")
@router.get("/browse/{niche_id}")
async def browse_page(request: Request, niche_id: str = None, q: str = None, db=Depends(get_db), user=Depends(get_current_user)):
    query = select(Channel)
    if q:
        query = query.where(Channel.channel_title.ilike(f"%{q}%"))
    
    result = await db.execute(query)
    channels = result.scalars().all()
    
    channels_data = []
    for c in channels:
        v_res = await db.execute(select(Video).where(Video.channel_id == c.id).order_by(Video.published_at.desc()).limit(1))
        latest_video = v_res.scalar_one_or_none()
        insight = None
        if latest_video:
            i_res = await db.execute(select(VideoInsight).where(VideoInsight.video_id == latest_video.id))
            insight = i_res.scalar_one_or_none()
            
        channels_data.append({"channel": c, "latest_video": latest_video, "insight": insight})
        
    return request.app.state.templates.TemplateResponse(request=request, name="browse.html", context={"request": request, "user": user, "channels_data": channels_data, "search_query": q, "niches": [], "active_niche": niche_id})
