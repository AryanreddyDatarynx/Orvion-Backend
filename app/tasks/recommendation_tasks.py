# app/tasks/recommendation_tasks.py
import asyncio
import logging

from app.core.celery_app import celery_app
from app.services.recommendation_service import refresh_recommendations_for_user
# ── ADD THESE CONNECTOR IMPORTS ──────────────────────────────────────
from app.core.mongodb import connect_mongo, get_mongo_db

logger = logging.getLogger(__name__)


def run_async_safely(coro):
    loop = asyncio.new_event_loop()
    try:
        asyncio.set_event_loop(loop)
        return loop.run_until_complete(coro)
    finally:
        loop.close()
        asyncio.set_event_loop(None)


# ── ADD THIS HELPER TO AUTO-INITIALIZE WORKER THREAD POOLS ────────────
async def _ensure_mongo_connected():
    db = get_mongo_db()
    if db is None:
        await connect_mongo()
    return get_mongo_db()


@celery_app.task(
    name="generate_recommendations_task",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def generate_recommendations_task(self, user_id: str):
    try:
        # ── EXECUTE CONNECTION ASSURANCE PASS BEFORE ROUTING ───────────
        run_async_safely(_ensure_mongo_connected())

        return run_async_safely(
            refresh_recommendations_for_user(user_id)
        )
    except Exception as error:
        logger.exception(
            f"Recommendation task failed for user_id={user_id}: {error}"
        )
        raise self.retry(exc=error)


refresh_recommendations_task = generate_recommendations_task