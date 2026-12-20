from api.app.core.redis import redis_client
from shared.progress import task_key


async def read_progress(task_id: str) -> dict:
    """Lê o progresso em tempo real do Redis (cache); o Postgres é a fonte da verdade."""
    data = await redis_client.hgetall(task_key(task_id))
    if not data:
        return {}
    return {
        "status": data.get("status"),
        "progress": int(data.get("progress", 0)),
        "error_message": data.get("error_message"),
    }
