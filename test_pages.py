import httpx
import asyncio

async def test():
    async with httpx.AsyncClient(follow_redirects=True) as c:
        for url in [
            'http://127.0.0.1:8000/',
            'http://127.0.0.1:8000/browse',
            'http://127.0.0.1:8000/compare',
            'http://127.0.0.1:8000/auth/sign-in',
        ]:
            r = await c.get(url)
            print(f'{url} -> {r.status_code} ({len(r.text)} bytes)')

asyncio.run(test())
