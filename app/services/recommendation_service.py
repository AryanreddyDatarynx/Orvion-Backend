import logging
from datetime import datetime, timezone

from fastapi import HTTPException, status

from app.core.config import settings
from app.core.redis import redis_cache
from app.repositories.recommendation_repository import (
    get_latest_insight_for_user,
    create_or_update_insight,
)
from app.repositories.test_repository import get_all_test_attempts_for_user
from app.repositories.interview_repository import get_all_interviews_for_user
from app.repositories.project_repository import (
    get_all_projects,
    get_project_progress_for_user,
)
from app.repositories.activity_repository import get_activity_history_for_user
from app.services.analytics_service import (
    calculate_average_test_score,
    calculate_average_interview_score,
    calculate_project_completion_score,
    calculate_total_active_minutes,
    calculate_weighted_engagement_score,
    calculate_readiness_score,
    determine_readiness_level,
    detect_weak_areas,
    detect_strengths,
    analyze_topic_trends,
    calculate_predictive_readiness,
    determine_next_actions,
    calculate_confidence_score,
    build_recommendation_context,
)
from app.services.llm_service import generate_llm_recommendations
from app.services.pii_service import sanitize_llm_context

logger = logging.getLogger(__name__)


async def get_recommendations_for_user(user_id: str):
    insight = await get_latest_insight_for_user(user_id)

    if not insight:
        return {
            "user_id": user_id,
            "weak_areas": [],
            "strengths": [],
            "next_actions": {"actions": [], "analytics_context": {}},
            "readiness_level": "not_assessed",
            "confidence_score": 0,
            "generated_at": datetime.now(timezone.utc),
            "tip_of_day": None,
        }

    # Normalise weak_areas / strengths to list[str] regardless of storage format
    def _to_str_list(val) -> list:
        if isinstance(val, list):
            return [str(v) for v in val]
        if isinstance(val, dict):
            return list(val.keys())
        return []

    insight["weak_areas"] = _to_str_list(insight.get("weak_areas"))
    insight["strengths"] = _to_str_list(insight.get("strengths"))

    # Ensure next_actions is always a dict with an "actions" key
    na = insight.get("next_actions")
    if isinstance(na, list):
        insight["next_actions"] = {"actions": [str(a) for a in na], "analytics_context": {}}
    elif not isinstance(na, dict):
        insight["next_actions"] = {"actions": [], "analytics_context": {}}
    elif "actions" not in na:
        insight["next_actions"]["actions"] = []

    return insight


async def refresh_recommendations_for_user(user_id: str):
    try:
        previous_insight = await get_latest_insight_for_user(user_id)

        previous_score = 0
        if previous_insight:
            previous_score = previous_insight.get("confidence_score", 0) or 0

        test_attempts = await get_all_test_attempts_for_user(user_id)

        interviews = await get_all_interviews_for_user(
            user_id,
            limit=100,
            skip=0,
        )

        all_projects = await get_all_projects()
        project_progress = await get_project_progress_for_user(user_id)

        activity_history = await get_activity_history_for_user(
            user_id,
            limit=30,
        )

        progress_map = {
            str(row["project_id"]): row
            for row in project_progress
        }

        projects = []

        for project in all_projects:
            progress = progress_map.get(str(project["id"]), {})

            projects.append(
                {
                    "id": project["id"],
                    "title": project["title"],
                    "status": progress.get("status"),
                }
            )

        avg_test_score = calculate_average_test_score(test_attempts)
        avg_interview_score = calculate_average_interview_score(interviews)
        project_score = calculate_project_completion_score(projects)

        total_active_minutes = calculate_total_active_minutes(activity_history)
        recent_active_days = len(activity_history)

        latest_inactivity_days = (
            activity_history[0].get("inactivity_days", 0)
            if activity_history
            else 0
        )

        latest_streak = (
            activity_history[0].get("streak_days", 0)
            if activity_history
            else 0
        )

        engagement_score = calculate_weighted_engagement_score(
            streak_days=latest_streak,
            total_active_minutes=total_active_minutes,
            recent_active_days=recent_active_days,
            inactivity_days=latest_inactivity_days,
        )

        readiness_score = calculate_readiness_score(
            avg_test_score=avg_test_score,
            avg_interview_score=avg_interview_score,
            project_completion_score=project_score,
            engagement_score=engagement_score,
        )

        readiness_level = determine_readiness_level(readiness_score)
        weak_areas = detect_weak_areas(test_attempts)
        strengths = detect_strengths(test_attempts)
        topic_trends = analyze_topic_trends(test_attempts)

        predictive_readiness = calculate_predictive_readiness(
            current_readiness=readiness_score,
            topic_trends=topic_trends,
            engagement_score=engagement_score,
        )

        next_actions = determine_next_actions(
            weak_areas=weak_areas,
            readiness_level=readiness_level,
        )

        fallback_confidence_score = calculate_confidence_score(
            total_tests=len(test_attempts),
            total_interviews=len(interviews),
            total_projects=len(projects),
        )

        recommendation_context = build_recommendation_context(
            readiness_score=readiness_score,
            readiness_level=readiness_level,
            weak_areas=weak_areas,
            strengths=strengths,
            topic_trends=topic_trends,
            engagement_score=engagement_score,
            predictive_readiness=predictive_readiness,
            next_actions=next_actions,
        )

        safe_recommendation_context = sanitize_llm_context(
            recommendation_context
        )

        llm_result = await generate_llm_recommendations(
            safe_recommendation_context
        )

        new_score = llm_result.get(
            "confidence_score",
            fallback_confidence_score,
        )

        if new_score is None:
            new_score = fallback_confidence_score

        new_readiness_level = llm_result.get(
            "readiness_level",
            readiness_level,
        )

        insight = await create_or_update_insight(
            user_id=user_id,
            weak_areas=llm_result.get("weak_areas", weak_areas),
            strengths=llm_result.get("strengths", strengths),
            next_actions={
                "actions": llm_result.get("next_actions", next_actions),
                "analytics_context": safe_recommendation_context,
            },
            readiness_level=new_readiness_level,
            confidence_score=new_score,
        )

        if new_score - previous_score >= 10:
            from app.services.gamification_service import create_notification

            await create_notification(
                user_id=user_id,
                type="readiness_jump",
                message=f"You've crossed into {new_readiness_level} — keep going",
            )

        await redis_cache.delete(
            f"insights:{user_id}",
            f"dashboard:{user_id}",
            f"readiness:{user_id}",
        )

        await redis_cache.set(
            f"insights:{user_id}",
            insight,
            ttl=settings.INSIGHTS_CACHE_TTL,
        )

        return {
            "message": "Recommendations refreshed successfully",
            "status": "completed",
            "generated_at": datetime.now(timezone.utc),
        }

    except HTTPException:
        raise

    except Exception as error:
        logger.exception(
            f"Failed to refresh recommendations for user_id={user_id}: {error}"
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Recommendation refresh service is temporarily unavailable.",
        )