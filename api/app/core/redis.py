import redis.asyncio as aioredis

from shared.config import get_settings

# from_url não abre conexão até o primeiro comando.
redis_client = aioredis.from_url(get_settings().redis_url, decode_responses=True)
