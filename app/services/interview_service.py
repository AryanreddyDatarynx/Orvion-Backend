import logging

from bson import ObjectId
from fastapi import HTTPException, status

from app.core.mongodb import get_mongo_db
from app.core.redis import redis_cache
from app.repositories.interview_repository import (
    get_all_interviews_for_user,
    create_interview_for_user,
)
from app.services.gamification_service import (
    INTERVIEW_COMPLETED_XP,
    add_xp,
    check_level_unlock,
)
from app.tasks.recommendation_tasks import refresh_recommendations_task

logger = logging.getLogger(__name__)


async def get_interviews_for_user(
    user_id: str,
    limit: int = 20,
    skip: int = 0,
):
    try:
        return await get_all_interviews_for_user(
            user_id=user_id,
            limit=limit,
            skip=skip,
        )

    except Exception as error:
        logger.exception(
            f"Failed to load interviews for user_id={user_id}: {error}"
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Interview service is temporarily unavailable.",
        )


async def create_interview_for_current_user(
    current_user: dict,
    technical_score: int,
    communication_score: int,
    feedback_text: str | None,
    question_level_breakdown: dict | list | None,
):
    user_id = current_user["id"]

    try:
        interview = await create_interview_for_user(
            user_id=user_id,
            technical_score=technical_score,
            communication_score=communication_score,
            feedback_text=feedback_text,
            question_level_breakdown=question_level_breakdown,
        )

        await add_xp(
            user_id=user_id,
            xp=INTERVIEW_COMPLETED_XP,
        )

        await check_level_unlock(user_id)

        await redis_cache.delete(
            f"dashboard:{user_id}",
            f"readiness:{user_id}",
            f"insights:{user_id}",
        )

        refresh_recommendations_task.delay(user_id)

        return {
            "message": "Interview result saved successfully.",
            "interview": interview,
        }

    except HTTPException:
        raise

    except Exception as error:
        logger.exception(
            f"Failed to save interview for user_id={user_id}: {error}"
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Interview save service is temporarily unavailable.",
        )


async def sync_interviews_for_user(current_user: dict):
    user_id = current_user["id"]
    db = get_mongo_db()

    try:
        object_id = ObjectId(user_id)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user id.",
        )

    try:
        total_interviews = await db.interviews.count_documents(
            {
                "user_id": user_id,
            }
        )

        if total_interviews == 0:
            return {
                "message": "No interview records found to sync.",
                "synced_count": 0,
                "synced": 0,
                "new_records": 0,
                "updated_records": 0,
                "xp_awarded": False,
                "recommendation_triggered": False,
            }

        user = await db.users.find_one({"_id": object_id})
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found.",
            )

        already_awarded_count = user.get("interview_sync_awarded_count", 0)
        new_records = max(total_interviews - already_awarded_count, 0)

        xp_awarded = False

        if new_records > 0:
            await add_xp(
                user_id=user_id,
                xp=INTERVIEW_COMPLETED_XP * new_records,
            )

            await check_level_unlock(user_id)

            await db.users.update_one(
                {"_id": object_id},
                {
                    "$set": {
                        "interview_sync_awarded_count": total_interviews,
                    }
                },
            )

            xp_awarded = True

        await redis_cache.delete(
            f"dashboard:{user_id}",
            f"readiness:{user_id}",
            f"insights:{user_id}",
        )

        refresh_recommendations_task.delay(user_id)

        return {
            "message": "Interview records synced successfully.",
            "synced_count": total_interviews,
            "synced": total_interviews,
            "new_records": new_records,
            "updated_records": 0,
            "xp_awarded": xp_awarded,
            "recommendation_triggered": True,
        }

    except HTTPException:
        raise

    except Exception as error:
        logger.exception(
            f"Failed to sync interviews for user_id={user_id}: {error}"
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Interview sync service is temporarily unavailable.",
        )