import logging

from fastapi import HTTPException, status

from app.core.config import settings
from app.core.redis import redis_cache
from app.repositories.dashboard_repository import (
    get_dashboard_summary,
    get_latest_readiness_score,
)

logger = logging.getLogger(__name__)


def dashboard_cache_key(user_id: str) -> str:
    return f"dashboard:{user_id}"


def readiness_cache_key(user_id: str) -> str:
    return f"readiness:{user_id}"


async def get_dashboard_data(user_id: str):
    cache_key = dashboard_cache_key(user_id)

    cached_data = await redis_cache.get(cache_key)
    if cached_data is not None:
        return cached_data

    try:
        dashboard_data = await get_dashboard_summary(user_id)
    except Exception as error:
        logger.exception(
            f"Failed to load dashboard for user_id={user_id}: {error}"
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Dashboard service is temporarily unavailable.",
        )

    if not dashboard_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dashboard data not found",
        )

    await redis_cache.set(
        cache_key,
        dashboard_data,
        ttl=settings.DASHBOARD_CACHE_TTL,
    )

    return dashboard_data


async def get_readiness_score_data(user_id: str):
    cache_key = readiness_cache_key(user_id)

    cached_data = await redis_cache.get(cache_key)
    if cached_data is not None:
        return cached_data

    try:
        readiness_data = await get_latest_readiness_score(user_id)
    except Exception as error:
        logger.exception(
            f"Failed to load readiness score for user_id={user_id}: {error}"
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Readiness score service is temporarily unavailable.",
        )

    if not readiness_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Readiness score not found",
        )

    await redis_cache.set(
        cache_key,
        readiness_data,
        ttl=settings.CACHE_DEFAULT_TTL,
    )

    return readiness_data