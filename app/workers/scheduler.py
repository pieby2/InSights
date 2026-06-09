from apscheduler.schedulers.asyncio import AsyncIOScheduler
from app.config import settings
from sqlalchemy import select
from app.db.base import async_session
from app.db.models import Channel, Video, Notification, User
from app.services.youtube import get_recent_videos
from app.services.email import send_email
from app.graphs.pipeline import pipeline

scheduler = AsyncIOScheduler()

async def poll_channels():
    async with async_session() as session:
        result = await session.execute(select(Channel))
        channels = result.scalars().all()
        for c in channels:
            videos = await get_recent_videos(c.channel_id, max_results=5)
            for v in videos:
                existing = await session.execute(select(Video).where(Video.video_id == v["video_id"]))
                if not existing.scalar_one_or_none():
                    session.add(Video(channel_id=c.id, video_id=v["video_id"], title=v["title"], thumbnail_url=v["thumbnail_url"], published_at=v["published_at"], status="untracked"))
        await session.commit()

async def dispatch_analysis():
    async with async_session() as session:
        result = await session.execute(select(Video).where(Video.status == "pending").limit(5))
        videos = result.scalars().all()
        for v in videos:
            v.status = "analyzing"
        await session.commit()
        
    for v in videos:
        try:
            state = {"video_id": v.video_id, "video_db_id": v.id, "user_id": 1, "video_title": v.title}
            await pipeline.ainvoke(state)
        except Exception as e:
            print(f"Analysis failed for {v.video_id}: {e}")
            async with async_session() as s2:
                vid = await s2.get(Video, v.id)
                vid.status = "failed"
                await s2.commit()

async def send_notifications():
    async with async_session() as session:
        result = await session.execute(select(Notification).where(Notification.is_read == False))
        notifs = result.scalars().all()
        for n in notifs:
            user = await session.get(User, n.user_id)
            if user:
                await send_email(user.email, n.title, n.message)
            n.is_read = True
        await session.commit()

def start_scheduler():
    scheduler.add_job(poll_channels, 'interval', minutes=settings.poll_interval_minutes)
    scheduler.add_job(dispatch_analysis, 'interval', minutes=settings.analysis_dispatch_interval_minutes)
    scheduler.add_job(send_notifications, 'interval', minutes=5)
    scheduler.start()
