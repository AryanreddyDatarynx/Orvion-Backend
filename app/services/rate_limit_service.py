from fastapi import HTTPException, status

from app.core.redis import redis_cache


async def enforce_rate_limit(
    key: str,
    ttl_seconds: int,
    message: str = "Too many requests. Please try again later.",
):
    existing = await redis_cache.get(key)

    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=message,
        )

    await redis_cache.set(
        key,
        {"limited": True},
        ttl=ttl_seconds,
    )