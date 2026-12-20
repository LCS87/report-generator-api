from contextlib import asynccontextmanager

from fastapi import FastAPI
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

from api.app.core.observability import setup_observability
from api.app.routers import auth, health, reports, websocket
from shared.config import get_settings
from shared.db import engine
from shared.logging import configure_logging
from shared.tracing import configure_tracing

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="API de geração assíncrona de relatórios (FastAPI + Postgres + Redis + SQS/S3).",
    lifespan=lifespan,
)

setup_observability(app)

# Só instrumenta quando há coletor configurado; sem endpoint o tracing fica desligado.
if configure_tracing("report-generator-api", engine=engine):
    FastAPIInstrumentor.instrument_app(app)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(reports.router)
app.include_router(websocket.router)
