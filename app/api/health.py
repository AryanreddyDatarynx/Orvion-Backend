from fastapi import APIRouter
from pydantic import BaseModel

from app.core.redis import redis_cache
from app.core.mongodb import get_mongo_db


class HealthResponse(BaseModel):
    status: str
    redis: str
    mongodb: str


router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
async def health_check():
    redis_ok = await redis_cache.ping()

    mongo_ok = False
    db = get_mongo_db()

    if db is not None:
        try:
            await db.command("ping")
            mongo_ok = True
        except Exception:
            mongo_ok = False

    return {
        "status": "ok" if redis_ok and mongo_ok else "degraded",
        "redis": "connected" if redis_ok else "disconnected",
        "mongodb": "connected" if mongo_ok else "disconnected",
    }