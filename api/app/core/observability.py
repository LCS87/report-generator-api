import logging
import time
from uuid import uuid4

from fastapi import FastAPI, Request
from prometheus_fastapi_instrumentator import Instrumentator
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

logger = logging.getLogger("api.request")


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Propaga/cria X-Request-ID e loga cada request com duração."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("X-Request-ID") or uuid4().hex
        started_at = time.perf_counter()

        response = await call_next(request)

        duration_ms = round((time.perf_counter() - started_at) * 1000, 1)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response


def setup_observability(app: FastAPI) -> None:
    app.add_middleware(RequestContextMiddleware)
    Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
