import logging
from datetime import datetime, timezone

from fastapi import HTTPException, status

from app.core.config import settings
from app.core.redis import redis_cache
from app.repositories.lesson_repository import (
    get_all_lessons,
    get_lesson_by_id,
    get_lesson_progress,
    upsert_lesson_progress,
    get_user_learning_progress_summary,
)
from app.schema.lesson import LessonProgressRequest
from app.services.gamification_service import (
    LESSON_COMPLETED_XP,
    add_xp,
    check_level_unlock,
)
from app.services.cache_service import clear_dashboard_cache

logger = logging.getLogger(__name__)


async def get_lessons_for_user(user_id: str, user_level: int):
    cache_key = f"lessons:{user_id}"

    cached_data = await redis_cache.get(cache_key)
    if cached_data is not None:
        return cached_data

    try:
        lessons = await get_all_lessons()
    except Exception as error:
        logger.exception(f"Failed to load lessons for user_id={user_id}: {error}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Lessons service is temporarily unavailable.",
        )

    response = []

    for lesson in lessons:
        lesson_id = lesson["id"]
        progress = await get_lesson_progress(user_id, lesson_id)

        response.append(
            {
                "id": lesson_id,
                "title": lesson["title"],
                "level_required": lesson.get("level_required", 1),
                "duration": lesson.get("duration", 0),
                "is_locked": user_level < lesson.get("level_required", 1),
                "watch_time": progress.get("watch_time", 0) if progress else 0,
                "completion_status": (
                    progress.get("completion_status", False) if progress else False
                ),
                "rewatch_count": progress.get("rewatch_count", 0) if progress else 0,
                "last_accessed_at": (
                    progress.get("last_accessed_at") if progress else None
                ),
            }
        )

    await redis_cache.set(
        cache_key,
        response,
        ttl=settings.LEVEL_MAP_CACHE_TTL,
    )

    return response


async def update_lesson_progress_for_user(
    user_id: str,
    user_level: int,
    lesson_id: int,
    payload: LessonProgressRequest,
    xp_override: int | None = None,
):
    lesson = await get_lesson_by_id(lesson_id)

    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found",
        )

    if user_level < lesson.get("level_required", 1):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Lesson is locked for this user",
        )

    existing_progress = await get_lesson_progress(user_id, lesson_id)

    was_completed = (
        existing_progress.get("completion_status", False)
        if existing_progress
        else False
    )

    progress = await upsert_lesson_progress(
        user_id=user_id,
        lesson_id=lesson_id,
        watch_time=payload.watch_time,
        completion_status=payload.completion_status,
        rewatch_count=payload.rewatch_count,
        last_accessed_at=datetime.now(timezone.utc),
    )

    newly_completed = (not was_completed) and payload.completion_status is True

    if newly_completed:
        xp_to_award = xp_override if (xp_override and xp_override > 0) else LESSON_COMPLETED_XP
        await add_xp(
            user_id=user_id,
            xp=xp_to_award,
        )

        await check_level_unlock(user_id)
        await clear_dashboard_cache(user_id)
    else:
        await redis_cache.delete(
            f"progress:{user_id}",
            f"lessons:{user_id}",
        )

    return progress


async def get_learning_progress_for_user(user_id: str, user_level: int):
    cache_key = f"progress:{user_id}"

    cached_data = await redis_cache.get(cache_key)
    if cached_data is not None:
        return cached_data

    try:
        summary = await get_user_learning_progress_summary(user_id)
    except Exception as error:
        logger.exception(f"Failed to load progress for user_id={user_id}: {error}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Progress service is temporarily unavailable.",
        )

    response = {
        "completed_lessons": summary["completed_lessons"],
        "total_lessons": summary["total_lessons"],
        "current_level": user_level,
        "total_watch_time": summary["total_watch_time"],
        "nodes": summary.get("nodes", []),
        "completed_nodes": summary.get("completed_nodes", []),
    }

    await redis_cache.set(
        cache_key,
        response,
        ttl=settings.CACHE_DEFAULT_TTL,
    )

    return response


async def complete_node_for_user(
    user_id: str,
    user_level: int,
    node_id: str,
    xp_reward: int = 0,
):
    """
    Marks a curriculum node complete using its frontend node_id string
    (e.g. "node_fsd_m0_w1" or "node_assess_fsd_m0") as the key.

    The curriculum lives in the frontend, so we persist completion against the
    node_id directly rather than guessing a numeric lesson_id. This guarantees
    the learning path unlocks the next node reliably and survives a refresh.

    XP is awarded exactly once per node (idempotent). Returns the updated XP and
    level so the client can reflect progress without a second request.
    """
    from app.repositories.lesson_repository import (
        upsert_node_completion,
        get_lesson_progress,  # noqa: F401  (kept for backward-compat imports)
    )

    if not node_id or not node_id.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="node_id is required",
        )

    node_id = node_id.strip()

    _, newly_completed = await upsert_node_completion(
        user_id=user_id,
        node_id=node_id,
    )

    xp_awarded = 0
    user = None

    if newly_completed:
        xp_awarded = xp_reward if (xp_reward and xp_reward > 0) else LESSON_COMPLETED_XP
        user = await add_xp(user_id=user_id, xp=xp_awarded)
        await check_level_unlock(user_id)
        await clear_dashboard_cache(user_id)
        # Invalidate the learning-progress cache so the next /progress call
        # returns the freshly completed node.
        await redis_cache.delete(f"progress:{user_id}", f"lessons:{user_id}")

    if user is None:
        user = await _get_user_doc(user_id)

    return {
        "success": True,
        "node_id": node_id,
        "newly_completed": newly_completed,
        "xp_awarded": xp_awarded,
        "new_xp": int(user.get("xp", 0)) if user else 0,
        "new_level": int(user.get("level", user_level)) if user else user_level,
    }


async def _get_user_doc(user_id: str):
    from bson import ObjectId
    from app.core.mongodb import get_mongo_db

    db = get_mongo_db()
    try:
        return await db.users.find_one({"_id": ObjectId(user_id)})
    except Exception:
        return None