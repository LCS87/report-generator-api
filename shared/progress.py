"""Chaves canônicas de progresso usadas pela API, worker e WebSocket."""


def task_key(task_id: str) -> str:
    return f"task:{task_id}"


def task_channel(task_id: str) -> str:
    return f"task:{task_id}:events"
