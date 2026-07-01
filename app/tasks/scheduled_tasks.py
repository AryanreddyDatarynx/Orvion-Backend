import logging

from app.core.celery_app import celery_app
from app.core.mongodb import connect_mongo, get_mongo_db
from app.services.gamification_service import check_inactivity_and_notify
from app.tasks.recommendation_tasks import (
    generate_recommendations_task,
    run_async_safely,
)

logger = logging.getLogger(__name__)


async def _ensure_mongo_connected():
    try:
        return get_mongo_db()
    except RuntimeError:
        await connect_mongo()
        return get_mongo_db()


async def _get_active_user_ids():
    db = await _ensure_mongo_connected()

    cursor = db.users.find(
        {},
        {"_id": 1},
    )

    users = await cursor.to_list(length=10000)

    return [str(user["_id"]) for user in users]


@celery_app.task(
    name="check_inactivity_task",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def check_inactivity_task(self, user_id: str):
    try:
        return run_async_safely(
            check_inactivity_and_notify(user_id)
        )

    except Exception as error:
        logger.exception(
            f"Inactivity check failed for user_id={user_id}: {error}"
        )

        raise self.retry(exc=error)


@celery_app.task(
    name="schedule_recommendation_refresh_for_all_users",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def schedule_recommendation_refresh_for_all_users(self):
    try:
        user_ids = run_async_safely(_get_active_user_ids())

        for user_id in user_ids:
            generate_recommendations_task.delay(user_id)
            check_inactivity_task.delay(user_id)

        return {
            "message": "Recommendation refresh and inactivity checks scheduled",
            "user_count": len(user_ids),
        }

    except Exception as error:
        logger.exception(f"Scheduled recommendation refresh failed: {error}")

        raise self.retry(exc=error)