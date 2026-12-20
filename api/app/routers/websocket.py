import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from api.app.core.redis import redis_client
from api.app.services.progress import read_progress
from shared.progress import task_channel

router = APIRouter(tags=["websocket"])

TERMINAL_STATUSES = {"completed", "failed", "canceled"}


@router.websocket("/ws/{task_id}")
async def task_status_websocket(websocket: WebSocket, task_id: str) -> None:
    """Notifica o progresso em tempo real via Redis Pub/Sub (sem polling por conexão)."""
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
