import json

import redis

from shared.config import get_settings
from shared.progress import task_channel, task_key

_client: redis.Redis | None = None


def _redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis.from_url(get_settings().redis_url, decode_responses=True)
    return _client


def update_progress(
    task_id: str,
    *,
    status: str,
    progress: int,
    file_url: str | None = None,
    error_message: str | None = None,
) -> None:
    """Grava o progresso no hash do Redis (com TTL) e publica para os WebSockets."""
    payload: dict[str, str | int] = {"status": status, "progress": progress}
    if file_url:
        payload["file_url"] = file_url
    if error_message:
        payload["error_message"] = error_message

    client = _redis()
    key = task_key(task_id)
    client.hset(key, mapping={key_: str(value) for key_, value in payload.items()})
    client.expire(key, get_settings().task_ttl_seconds)
    client.publish(task_channel(task_id), json.dumps(payload))
