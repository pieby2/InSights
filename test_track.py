import asyncio
import httpx
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.db.base import async_session
from app.db.models import Channel, Video

async def test_track_and_check_db():
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000") as client:
        print("1. Registering/Logging in test user...")
        # Registration sets the cookie. We'll follow redirects to make sure it sets.
        res = await client.post(
            "/api/auth/register",
            data={
                "email": "testuser2@example.com",
                "password": "password123",
                "display_name": "Test User 2"
            },
            follow_redirects=True
        )
        
        # In case the user already exists, let's login
        if "Sign In" in res.text:  # Simple check if we ended up on sign in page somehow
            res = await client.post(
                "/api/auth/login",
                data={
                    "email": "testuser2@example.com",
                    "password": "password123"
                },
                follow_redirects=True
            )
            
        print("2. Tracking channel: https://www.youtube.com/@mrtechpedia")
        res_track = await client.post(
            "/api/channels/track",
            data={"channel_input": "https://www.youtube.com/@mrtechpedia"},
            follow_redirects=True
        )
        print(f"Track Response URL: {res_track.url}")
        
    print("3. Checking DB for channel and videos...")
    async with async_session() as session:
        result = await session.execute(select(Channel).where(Channel.channel_handle == 'mrtechpedia'))
        channel = result.scalar_one_or_none()
        if channel:
            print(f"Channel Tracked: {channel.channel_title} ({channel.subscriber_count} subs)")
            v_res = await session.execute(select(Video).where(Video.channel_id == channel.id))
            videos = v_res.scalars().all()
            print(f"Fetched {len(videos)} videos.")
            
            # Show a few
            for v in videos[:5]:
                print(f" - {v.title} [{v.status}]")
                
            # Count statuses
            pending = sum(1 for v in videos if v.status == 'pending')
            analyzing = sum(1 for v in videos if v.status == 'analyzing')
            untracked = sum(1 for v in videos if v.status == 'untracked')
            print(f"Statuses: {pending} pending, {analyzing} analyzing, {untracked} untracked")
            
        else:
            print("Channel not found in DB!")

asyncio.run(test_track_and_check_db())
