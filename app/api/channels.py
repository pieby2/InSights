from fastapi import APIRouter, Request, Form, Depends
from fastapi.responses import RedirectResponse, JSONResponse
from sqlalchemy import select, delete
from sqlalchemy.orm import joinedload
from app.db.base import get_db
from app.db.models import Channel, TrackedChannel, Video, VideoInsight
from app.services.youtube import get_channel_info, get_recent_videos
from app.api.auth import get_current_user

router = APIRouter()

@router.post("/api/channels/track")
async def track_channel(channel_input: str = Form(...), db=Depends(get_db), user=Depends(get_current_user)):
    if not user: return RedirectResponse("/auth/sign-in", status_code=303)
    info = await get_channel_info(channel_input)
    if not info: return RedirectResponse("/dashboard", status_code=303)
    
    result = await db.execute(select(Channel).where(Channel.channel_id == info["channel_id"]))
    channel = result.scalar_one_or_none()
    if not channel:
        channel = Channel(channel_id=info["channel_id"], channel_handle=channel_input.replace("@", ""), channel_title=info["title"], thumbnail_url=info["thumbnail_url"], subscriber_count=info["subscriber_count"])
        db.add(channel)
        await db.commit()
        await db.refresh(channel)
        
    result = await db.execute(select(TrackedChannel).where(TrackedChannel.user_id == user.id, TrackedChannel.channel_id == channel.id))
    if not result.scalar_one_or_none():
        db.add(TrackedChannel(user_id=user.id, channel_id=channel.id))
        await db.commit()
        
    # Fetch up to 50 recent videos for backlog
    recent_videos = await get_recent_videos(channel.channel_id, max_results=50)
    for i, v in enumerate(recent_videos):
        existing_vid = await db.execute(select(Video).where(Video.video_id == v["video_id"]))
        if not existing_vid.scalar_one_or_none():
            new_vid = Video(
                channel_id=channel.id,
                video_id=v["video_id"],
                title=v["title"],
                thumbnail_url=v["thumbnail_url"],
                published_at=v["published_at"],
                status="untracked"
            )
            db.add(new_vid)
            await db.commit()
            
            # Optionally trigger analysis immediately in background for the first 2 videos
            if i < 2:
                from app.graphs.pipeline import pipeline
                import asyncio
                state = {"video_id": new_vid.video_id, "video_db_id": new_vid.id, "user_id": user.id, "video_title": new_vid.title}
                new_vid.status = "analyzing"
                await db.commit()
                asyncio.create_task(pipeline.ainvoke(state))
        
    return RedirectResponse("/dashboard", status_code=303)

@router.delete("/api/channels/{channel_db_id}")
async def untrack_channel(channel_db_id: int, db=Depends(get_db), user=Depends(get_current_user)):
    """Untrack a channel for the current user."""
    if not user: return JSONResponse({"error": "unauthorized"}, status_code=401)
    result = await db.execute(
        select(TrackedChannel).where(TrackedChannel.user_id == user.id, TrackedChannel.channel_id == channel_db_id)
    )
    tc = result.scalar_one_or_none()
    if tc:
        await db.delete(tc)
        await db.commit()
    return JSONResponse({"status": "ok"})

@router.get("/channel/{handle}")
async def channel_page(request: Request, handle: str, db=Depends(get_db), user=Depends(get_current_user)):
    result = await db.execute(select(Channel).where(Channel.channel_handle == handle.replace("@", "")))
    channel = result.scalar_one_or_none()
    if not channel: return RedirectResponse("/browse", status_code=303)
    
    vid_res = await db.execute(select(Video).where(Video.channel_id == channel.id).options(joinedload(Video.insights)).order_by(Video.published_at.desc()))
    videos = vid_res.scalars().unique().all()
    
    # Build sentiment trend data for Chart.js
    trend_labels = []
    trend_overall = []
    trend_creator = []
    total_comments = 0
    
    # Engagement heatmap: count videos published per day of week
    day_counts = [0] * 7  # Mon=0, Sun=6
    
    for v in reversed(videos):  # chronological order for charts
        if v.insights:
            insight = v.insights[0]
            label = v.published_at.strftime('%b %d') if v.published_at else v.title[:15]
            trend_labels.append(label)
            trend_overall.append(round(insight.overall_sentiment, 1))
            trend_creator.append(round(insight.creator_sentiment, 1))
        total_comments += v.comment_count or 0
        if v.published_at:
            day_counts[v.published_at.weekday()] += 1
    
    # Compute channel-level avg sentiment
    avg_sentiment = 0.0
    if trend_overall:
        avg_sentiment = round(sum(trend_overall) / len(trend_overall), 1)
    
    chart_data = {
        "labels": trend_labels,
        "overall": trend_overall,
        "creator": trend_creator,
    }
    
    heatmap_data = {
        "days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "counts": day_counts,
    }
    
    channel_stats = {
        "avg_sentiment": avg_sentiment,
        "total_comments": total_comments,
        "total_videos": len(videos),
        "analyzed_videos": len(trend_overall),
    }
    
    return request.app.state.templates.TemplateResponse(
        request=request, name="channel.html",
        context={
            "request": request, "user": user, "channel": channel,
            "videos": videos, "chart_data": chart_data,
            "heatmap_data": heatmap_data, "channel_stats": channel_stats
        }
    )
