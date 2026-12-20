from fastapi import FastAPI

from api.app.routers import health, reports, websocket
from shared.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="API de geração assíncrona de relatórios (FastAPI + Postgres + Redis + SQS/S3).",
)

app.include_router(health.router)
app.include_router(reports.router)
app.include_router(websocket.router)
