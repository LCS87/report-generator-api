import json
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from api.app.core.redis import redis_client
from api.app.core.security import get_user_from_token
from api.app.services.progress import read_progress
from shared.db import SessionLocal
from shared.models import ReportRequest
from shared.progress import task_channel

router = APIRouter(tags=["websocket"])

TERMINAL_STATUSES = {"completed", "failed", "canceled"}


def _owns_task(task_id: str, user_id: UUID) -> bool:
    try:
        parsed_id = UUID(task_id)
    except ValueError:
        return False
    with SessionLocal() as session:
        report_request = session.get(ReportRequest, parsed_id)
        return report_request is not None and report_request.user_id == user_id


@router.websocket("/ws/{task_id}")
async def task_status_websocket(
    websocket: WebSocket,
    task_id: str,
    token: str | None = None,
) -> None:
    """Progresso em tempo real via Redis Pub/Sub. Autentique com ?token=<jwt>."""
    with SessionLocal() as session:
        user = get_user_from_token(token, session) if token else None

    if user is None or not _owns_task(task_id, user.id):
        await websocket.close(code=1008)
        return

    await websocket.accept()
    pubsub = redis_client.pubsub()
    await pubsub.subscribe(task_channel(task_id))

    try:
        initial = await read_progress(task_id)
        await websocket.send_json(
            {
                "status": initial.get("status", "pending"),
                "progress": initial.get("progress", 0),
            }
        )
        if initial.get("status") in TERMINAL_STATUSES:
            return

        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=10)
            if message is None:
                continue

            payload = json.loads(message["data"])
            await websocket.send_json(payload)
            if payload.get("status") in TERMINAL_STATUSES:
                break
    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe(task_channel(task_id))
        await pubsub.aclose()
