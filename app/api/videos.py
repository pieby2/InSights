from fastapi import APIRouter, Request, Depends
from fastapi.responses import RedirectResponse, JSONResponse
from sqlalchemy import select, delete
from sqlalchemy.orm import joinedload
from app.db.base import get_db
from app.db.models import Video, VideoInsight, TopicCluster, AnalysisRun
from app.api.auth import get_current_user
from app.graphs.pipeline import pipeline

router = APIRouter()

@router.get("/video/{video_id}")
async def video_page(request: Request, video_id: str, db=Depends(get_db), user=Depends(get_current_user)):
    result = await db.execute(select(Video).where(Video.video_id == video_id).options(joinedload(Video.channel)))
    video = result.scalar_one_or_none()
    if not video: return RedirectResponse("/browse", status_code=303)
    
    # Get the most recent insight (order by id desc to get latest)
    insight_res = await db.execute(
        select(VideoInsight).where(VideoInsight.video_id == video.id).order_by(VideoInsight.id.desc())
    )
    insight = insight_res.scalars().first()
    
    clusters = []
    if insight:
        cluster_res = await db.execute(select(TopicCluster).where(TopicCluster.analysis_run_id == insight.analysis_run_id))
        clusters = cluster_res.scalars().all()
        
    # Get comment texts for the Comment Explorer
    comment_texts = []
    if insight and insight.comment_texts:
        comment_texts = insight.comment_texts
    
    # If video is "done" but has no insight (corrupted state), reset to allow re-analysis
    if video.status == "done" and not insight:
        video.status = "untracked"
        await db.commit()
        
    return request.app.state.templates.TemplateResponse(
        request=request, name="video.html",
        context={
            "request": request, "user": user, "video": video,
            "insight": insight, "topic_clusters": clusters,
            "comment_texts": comment_texts
        }
    )

@router.post("/api/videos/{video_id}/analyze")
async def analyze_video(video_id: str, db=Depends(get_db), user=Depends(get_current_user)):
    if not user: return JSONResponse({"error": "unauthorized"}, status_code=401)
    result = await db.execute(select(Video).where(Video.video_id == video_id))
    video = result.scalar_one_or_none()
    if not video:
        return JSONResponse({"error": "not found"}, status_code=404)
    if video.status in ["pending", "untracked", "failed"]:
        video.status = "analyzing"
        await db.commit()
        # Trigger background pipeline
        state = {"video_id": video.video_id, "video_db_id": video.id, "user_id": user.id, "video_title": video.title}
        import asyncio
        asyncio.create_task(pipeline.ainvoke(state))
    return JSONResponse({"status": "ok", "video_id": video_id})

@router.post("/api/videos/{video_id}/reanalyze")
async def reanalyze_video(video_id: str, db=Depends(get_db), user=Depends(get_current_user)):
    """Re-run analysis on an already-analyzed video."""
    if not user: return JSONResponse({"error": "unauthorized"}, status_code=401)
    result = await db.execute(select(Video).where(Video.video_id == video_id))
    video = result.scalar_one_or_none()
    if not video:
        return JSONResponse({"error": "not found"}, status_code=404)
    
    # Delete ALL old insights and analysis runs for this video
    old_insights = await db.execute(select(VideoInsight).where(VideoInsight.video_id == video.id))
    for oi in old_insights.scalars().all():
        # Delete topic clusters for the old run
        await db.execute(delete(TopicCluster).where(TopicCluster.analysis_run_id == oi.analysis_run_id))
        old_run = await db.get(AnalysisRun, oi.analysis_run_id)
        if old_run:
            await db.delete(old_run)
        await db.delete(oi)
    
    # Also delete orphaned analysis runs (runs without insights)
    orphan_runs = await db.execute(select(AnalysisRun).where(AnalysisRun.video_id == video.id))
    for orph in orphan_runs.scalars().all():
        await db.execute(delete(TopicCluster).where(TopicCluster.analysis_run_id == orph.id))
        await db.delete(orph)
    
    video.status = "analyzing"
    await db.commit()
    
    state = {"video_id": video.video_id, "video_db_id": video.id, "user_id": user.id, "video_title": video.title}
    import asyncio
    asyncio.create_task(pipeline.ainvoke(state))
    
    return JSONResponse({"status": "ok", "video_id": video_id})

@router.get("/api/videos/{video_id}/export")
async def export_video_analysis(video_id: str, db=Depends(get_db), user=Depends(get_current_user)):
    """Export full analysis as JSON download."""
    result = await db.execute(select(Video).where(Video.video_id == video_id).options(joinedload(Video.channel)))
    video = result.scalar_one_or_none()
    if not video:
        return JSONResponse({"error": "not found"}, status_code=404)
    
    insight_res = await db.execute(
        select(VideoInsight).where(VideoInsight.video_id == video.id).order_by(VideoInsight.id.desc())
    )
    insight = insight_res.scalars().first()
    
    clusters = []
    if insight:
        cluster_res = await db.execute(select(TopicCluster).where(TopicCluster.analysis_run_id == insight.analysis_run_id))
        clusters = cluster_res.scalars().all()
    
    export_data = {
        "video": {
            "video_id": video.video_id,
            "title": video.title,
            "channel": video.channel.channel_title if video.channel else "Unknown",
            "published_at": video.published_at.isoformat() if video.published_at else None,
            "comment_count": video.comment_count,
            "view_count": video.view_count,
        },
        "analysis": None
    }
    
    if insight:
        export_data["analysis"] = {
            "overall_sentiment": insight.overall_sentiment,
            "creator_sentiment": insight.creator_sentiment,
            "summary": insight.summary_text,
            "top_praises": insight.top_praises,
            "top_complaints": insight.top_complaints,
            "top_requests": insight.top_requests,
            "top_questions": insight.top_questions,
            "topic_sentiment": insight.topic_sentiment,
            "analyzed_at": insight.analyzed_at.isoformat() if insight.analyzed_at else None,
            "topic_clusters": [
                {
                    "label": c.label,
                    "comment_count": c.comment_count,
                    "avg_sentiment": c.avg_sentiment,
                    "representative_comments": c.representative_comments
                }
                for c in clusters
            ]
        }
    
    return JSONResponse(
        content=export_data,
        headers={"Content-Disposition": f'attachment; filename="insights-report-{video_id}.json"'}
    )
