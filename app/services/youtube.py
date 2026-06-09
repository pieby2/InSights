import httpx
from app.config import settings

YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"

async def get_channel_info(channel_identifier: str) -> dict:
    channel_identifier = channel_identifier.strip()
    if "youtube.com" in channel_identifier or "youtu.be" in channel_identifier:
        if "/@" in channel_identifier:
            channel_identifier = channel_identifier.split("/@")[1].split("/")[0]
            channel_identifier = "@" + channel_identifier
        elif "/channel/" in channel_identifier:
            channel_identifier = channel_identifier.split("/channel/")[1].split("/")[0]
        elif "/c/" in channel_identifier:
            channel_identifier = channel_identifier.split("/c/")[1].split("/")[0]
            channel_identifier = "@" + channel_identifier

    if not channel_identifier.startswith("UC") and not channel_identifier.startswith("@"):
        channel_identifier = "@" + channel_identifier

    async with httpx.AsyncClient() as client:
        params = {"part": "snippet,statistics", "key": settings.youtube_api_key}
        if channel_identifier.startswith("UC"):
            params["id"] = channel_identifier
        else:
            params["forHandle"] = channel_identifier
            
        res = await client.get(f"{YOUTUBE_API_BASE}/channels", params=params)
        data = res.json()
        if not data.get("items"):
            return {}
        item = data["items"][0]
        return {
            "channel_id": item["id"],
            "title": item["snippet"]["title"],
            "thumbnail_url": item["snippet"]["thumbnails"]["default"]["url"],
            "subscriber_count": int(item["statistics"].get("subscriberCount", 0))
        }

from datetime import datetime

async def get_recent_videos(channel_id: str, max_results: int = 10) -> list:
    async with httpx.AsyncClient() as client:
        playlist_id = channel_id.replace("UC", "UU", 1)
        params = {
            "part": "snippet",
            "playlistId": playlist_id,
            "maxResults": max_results,
            "key": settings.youtube_api_key
        }
        res = await client.get(f"{YOUTUBE_API_BASE}/playlistItems", params=params)
        data = res.json()
        videos = []
        for item in data.get("items", []):
            snippet = item["snippet"]
            pub_date_str = snippet["publishedAt"]
            try:
                pub_date = datetime.fromisoformat(pub_date_str.replace('Z', '+00:00'))
            except Exception:
                pub_date = None
            videos.append({
                "video_id": snippet["resourceId"]["videoId"],
                "title": snippet["title"],
                "thumbnail_url": snippet["thumbnails"]["high"]["url"] if "high" in snippet["thumbnails"] else "",
                "published_at": pub_date
            })
        return videos

async def get_comment_threads(video_id: str, max_results: int = 200) -> list:
    async with httpx.AsyncClient() as client:
        params = {
            "part": "snippet,replies",
            "videoId": video_id,
            "maxResults": min(max_results, 100),
            "order": "relevance",
            "key": settings.youtube_api_key
        }
        threads = []
        page_token = ""
        while len(threads) < max_results:
            if page_token:
                params["pageToken"] = page_token
            res = await client.get(f"{YOUTUBE_API_BASE}/commentThreads", params=params)
            data = res.json()
            if "items" not in data:
                break
            for item in data["items"]:
                snippet = item["snippet"]["topLevelComment"]["snippet"]
                replies_data = item.get("replies", {}).get("comments", [])
                replies = [{
                    "comment_id": r["id"],
                    "text": r["snippet"]["textOriginal"],
                    "author": r["snippet"]["authorDisplayName"],
                    "like_count": r["snippet"].get("likeCount", 0)
                } for r in replies_data]
                threads.append({
                    "comment_id": item["id"],
                    "text": snippet["textOriginal"],
                    "author": snippet["authorDisplayName"],
                    "like_count": snippet.get("likeCount", 0),
                    "reply_count": item["snippet"]["totalReplyCount"],
                    "replies": replies
                })
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        return threads

async def get_video_stats(video_id: str) -> dict:
    """Fetch view count and comment count for a video."""
    async with httpx.AsyncClient() as client:
        params = {
            "part": "statistics",
            "id": video_id,
            "key": settings.youtube_api_key
        }
        res = await client.get(f"{YOUTUBE_API_BASE}/videos", params=params)
        data = res.json()
        if not data.get("items"):
            return {"view_count": 0, "comment_count": 0}
        stats = data["items"][0].get("statistics", {})
        return {
            "view_count": int(stats.get("viewCount", 0)),
            "comment_count": int(stats.get("commentCount", 0))
        }

async def get_replies(comment_id: str, max_results: int = 50) -> list:
    return [] # Stubbed for simplification
