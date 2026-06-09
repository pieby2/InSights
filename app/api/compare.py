from typing import List
from datetime import datetime
from fastapi import APIRouter, Request, Depends, Query
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from app.db.base import get_db
from app.db.models import Channel, Video, VideoInsight
from app.api.auth import get_current_user
from app.graphs.pipeline import pipeline

router = APIRouter()

async def _get_channel_comparison_data(db, handle: str) -> dict:
    """Get comparison data for a single channel."""
    result = await db.execute(select(Channel).where(Channel.channel_handle == handle.replace("@", "")))
    channel = result.scalar_one_or_none()
    if not channel:
        return None
    
    vid_res = await db.execute(
        select(Video).where(Video.channel_id == channel.id, Video.status == "done")
        .options(joinedload(Video.insights)).order_by(Video.published_at.desc())
    )
    videos = vid_res.scalars().unique().all()
    
    sentiments = []
    all_praises = []
    all_complaints = []
    all_requests = []
    topic_labels = []
    total_comments = 0
    
    for v in videos:
        if v.insights:
            insight = v.insights[0]
            sentiments.append(insight.overall_sentiment)
            all_praises.extend(insight.top_praises or [])
            all_complaints.extend(insight.top_complaints or [])
            all_requests.extend(insight.top_requests or [])
        total_comments += v.comment_count or 0
    
    avg_sentiment = round(sum(sentiments) / len(sentiments), 1) if sentiments else 0.0
    
    return {
        "channel": channel,
        "avg_sentiment": avg_sentiment,
        "total_videos": len(videos),
        "total_comments": total_comments,
        "subscriber_count": channel.subscriber_count,
        "top_praises": all_praises[:5],
        "top_complaints": all_complaints[:5],
        "top_requests": all_requests[:5],
        "sentiments": sentiments[:10],  # Last 10 for radar/bar chart
    }

@router.get("/compare")
async def compare_page(request: Request, a: str = None, b: str = None, db=Depends(get_db), user=Depends(get_current_user)):
    # Get all channels for the dropdown
    all_channels_res = await db.execute(select(Channel).order_by(Channel.channel_title))
    all_channels = all_channels_res.scalars().all()
    
    channel_a_data = None
    channel_b_data = None
    
    if a:
        channel_a_data = await _get_channel_comparison_data(db, a)
    if b:
        channel_b_data = await _get_channel_comparison_data(db, b)
    
    return request.app.state.templates.TemplateResponse(
        request=request, name="compare.html",
        context={
            "request": request, "user": user,
            "all_channels": all_channels,
            "channel_a": channel_a_data,
            "channel_b": channel_b_data,
            "handle_a": a or "",
            "handle_b": b or "",
        }
    )

@router.get("/compare/videos")
async def compare_multiple_videos(
    request: Request,
    v: List[str] = Query(None),
    db=Depends(get_db),
    user=Depends(get_current_user)
):
    if not v:
        return RedirectResponse("/browse", status_code=303)
        
    # Fetch all requested videos
    result = await db.execute(
        select(Video)
        .where(Video.video_id.in_(v))
        .options(joinedload(Video.channel), joinedload(Video.insights))
    )
    videos = result.scalars().unique().all()
    
    analyzing_count = 0
    completed_videos = []
    
    for video in videos:
        # Force analysis if pending/untracked/failed
        if video.status in ["pending", "untracked", "failed"]:
            video.status = "analyzing"
            await db.commit()
            state = {"video_id": video.video_id, "video_db_id": video.id, "user_id": user.id, "video_title": video.title}
            import asyncio
            asyncio.create_task(pipeline.ainvoke(state))
            analyzing_count += 1
        elif video.status == "analyzing":
            analyzing_count += 1
        elif video.status == "done":
            completed_videos.append(video)
            
    # Sort completed videos by published date (oldest to newest for graph)
    completed_videos.sort(key=lambda x: x.published_at or datetime.min)
            
    # Extract data for chart
    labels = [vid.title[:30] + '...' if len(vid.title) > 30 else vid.title for vid in completed_videos]
    sentiments = [vid.insights[0].overall_sentiment if vid.insights else 0 for vid in completed_videos]
    
    total_comments = sum(vid.comment_count or 0 for vid in completed_videos)
    avg_sentiment = round(sum(sentiments) / len(sentiments), 1) if sentiments else 0.0
    
    return request.app.state.templates.TemplateResponse(
        request=request, name="compare_videos.html",
        context={
            "request": request,
            "user": user,
            "videos": completed_videos,
            "analyzing_count": analyzing_count,
            "total_requested": len(v),
            "chart_data": {
                "labels": labels,
                "sentiments": sentiments
            },
            "stats": {
                "total_comments": total_comments,
                "avg_sentiment": avg_sentiment,
            }
        }
    )
