"""
Shared Redis client used for run streams, approvals and pub/sub notifications.
The read timeout is set explicitly above the longest blocking read the app performs (XREAD/BLPOP/pub-sub waits).
"""
from redis.asyncio import Redis

from app.core.config import get_config

BLOCKING_READ_SECONDS = 10

redis_client: Redis = Redis.from_url(
    get_config().redis_url,
    decode_responses=True,
    socket_timeout=BLOCKING_READ_SECONDS * 4,
    socket_connect_timeout=5,
    health_check_interval=30,
)
