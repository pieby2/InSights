import contextlib
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.db.base import create_tables
from app.api import auth, channels, videos, browse, dashboard, alerts, compare
from app.workers.scheduler import start_scheduler

@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    print("Initializing Database...")
    await create_tables()
    print("Starting background scheduler...")
    start_scheduler()
    yield
    print("Shutting down...")

app = FastAPI(title="Insights", lifespan=lifespan)

app.mount("/static", StaticFiles(directory="app/static"), name="static")

templates = Jinja2Templates(directory="app/templates")
app.state.templates = templates

app.include_router(auth.router)
app.include_router(channels.router)
app.include_router(videos.router)
app.include_router(browse.router)
app.include_router(dashboard.router)
app.include_router(alerts.router)
app.include_router(compare.router)

@app.get("/")
async def landing_page(request: Request):
    from app.api.auth import get_current_user
    user = await get_current_user(request)
    return templates.TemplateResponse(request=request, name="landing.html", context={"request": request, "user": user})
