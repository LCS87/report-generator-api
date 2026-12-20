from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from api.app.core.deps import DbSession
from api.app.core.redis import redis_client

router = APIRouter(tags=["health"])


@router.get("/health/live")
async def live() -> dict:
    """O processo está vivo."""
    return {"status": "ok"}


@router.get("/health/ready")
async def ready(session: DbSession) -> JSONResponse:
    """Dependências externas acessíveis (para load balancer / orchestrator)."""
    checks: dict[str, str] = {}

    try:
        session.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:  # noqa: BLE001 - health check agrega qualquer tipo de falha
        checks["database"] = "error"

    try:
        await redis_client.ping()
        checks["redis"] = "ok"
    except Exception:  # noqa: BLE001 - health check agrega qualquer tipo de falha
        checks["redis"] = "error"

    healthy = all(value == "ok" for value in checks.values())
    return JSONResponse(
        status_code=200 if healthy else 503,
        content={"status": "ok" if healthy else "degraded", **checks},
    )
