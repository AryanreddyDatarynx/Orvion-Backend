import logging
# pyrefly: ignore [missing-import]
from fastapi import HTTPException, status
from app.core.config import settings
from app.core.redis import redis_cache
from app.repositories.test_repository import (
    get_all_tests,
    get_test_by_id,
    get_test_attempt_for_user,
    get_all_test_attempts_for_user,
    upsert_test_attempt,
)
from app.services.gamification_service import (
    TEST_PASSED_XP,
    add_xp,
    check_level_unlock,
    create_notification,
    trigger_low_test_score_notification,
)
from app.services.cache_service import clear_dashboard_cache

logger = logging.getLogger(__name__)


async def get_tests_for_user(user_id: str):
    cache_key = f"tests:{user_id}"

    if settings.CACHE_ENABLED:
        cached_data = await redis_cache.get(cache_key)
        if cached_data is not None:
            return cached_data

    try:
        tests = await get_all_tests()
        attempts = await get_all_test_attempts_for_user(user_id)
    except Exception as error:
        logger.exception(f"Failed to load tests for user_id={user_id}: {error}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Tests service is temporarily unavailable.",
        )

    attempt_map = {attempt["test_id"]: attempt for attempt in attempts}
    response = []

    for test in tests:
        test_id = test["id"]
        attempt = attempt_map.get(test_id)

        if attempt:
            score = attempt["score"]
            status_str = "completed" if score >= 50 else "failed"
            raw_breakdown = attempt.get("topic_breakdown")
            
            if isinstance(raw_breakdown, dict):
                topic_breakdown_list = [
                    {"topic": k, "score": v} for k, v in raw_breakdown.items()
                ]
            elif isinstance(raw_breakdown, list):
                topic_breakdown_list = raw_breakdown
            else:
                topic_breakdown_list = None

            attempt_history = [
                {
                    "user_id": attempt["user_id"],
                    "test_id": attempt["test_id"],
                    "score": score,
                    "topic_breakdown": raw_breakdown,
                    "attempt_count": attempt.get("attempt_count", 1),
                    "time_taken": attempt.get("time_taken", 0),
                }
            ]
        else:
            score = None
            status_str = "pending"
            topic_breakdown_list = None
            attempt_history = []

        response.append(
            {
                "id": test_id,
                "title": test["title"],
                "topic": test["topic"],
                "level_required": test.get("level_required", 1),
                "status": status_str,
                "score": score,
                "max_score": 100,
                "duration": "45 min",
                "topic_breakdown": topic_breakdown_list,
                "attempt_history": attempt_history,
            }
        )

    if settings.CACHE_ENABLED:
        await redis_cache.set(
            cache_key,
            response,
            ttl=settings.LEVEL_MAP_CACHE_TTL,
        )

    return response


async def submit_test_for_user(test_id: int, payload, current_user: dict):
    user_id = current_user["id"]

    test = await get_test_by_id(test_id)
    if not test:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test not found",
        )

    try:
        existing_attempt = await get_test_attempt_for_user(user_id, test_id)
        already_passed = (existing_attempt is not None and existing_attempt.get("score", 0) >= 50)

        updated_attempt = await upsert_test_attempt(
            user_id=user_id,
            test_id=test_id,
            score=payload.score,
            time_taken=payload.time_taken,
            topic_breakdown=payload.topic_breakdown,
        )

        passed = payload.score >= 50
        newly_passed = passed and not already_passed

        if newly_passed:
            await add_xp(user_id=user_id, xp=TEST_PASSED_XP)
            await check_level_unlock(user_id)
            await create_notification(
                user_id=user_id,
                type="test_passed",
                message=f"Test completed: {test['title']}",
            )
        elif not passed:
            await trigger_low_test_score_notification(
                user_id=user_id,
                topic=test["topic"],
                score=payload.score,
            )

        await clear_dashboard_cache(user_id)

        return {
            "test_id": test_id,
            "score": payload.score,
            "attempt_count": updated_attempt.get("attempt_count", 1) if updated_attempt else 1,
            "time_taken": payload.time_taken,
            "topic_breakdown": payload.topic_breakdown,
            "passed": passed,
            "newly_passed": newly_passed,
        }

    except HTTPException:
        raise
    except Exception as error:
        logger.exception(
            f"Failed to submit test_id={test_id} for user_id={user_id}: {error}"
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Test submission service is temporarily unavailable.",
        )


async def get_test_breakdown_for_user(test_id: int, current_user: dict):
    user_id = current_user["id"]

    test = await get_test_by_id(test_id)
    if not test:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test not found",
        )

    try:
        attempt = await get_test_attempt_for_user(user_id, test_id)
        topic_breakdown = attempt.get("topic_breakdown") if attempt else None

        return {
            "test_id": test_id,
            "title": test["title"],
            "topic": test["topic"],
            "topic_breakdown": topic_breakdown,
        }
    except Exception as error:
        logger.exception(
            f"Failed to retrieve breakdown for test_id={test_id} and user_id={user_id}: {error}"
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Test breakdown service is temporarily unavailable.",
        )
