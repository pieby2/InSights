import asyncio
import httpx
from app.config import settings

async def test():
    async with httpx.AsyncClient() as client:
        res = await client.get(
            'https://www.googleapis.com/youtube/v3/channels',
            params={
                'part': 'snippet,statistics',
                'key': settings.youtube_api_key,
                'forHandle': 'mkbhd'
            }
        )
        print("Status:", res.status_code)
        print("Response:", res.json())

if __name__ == "__main__":
    asyncio.run(test())
