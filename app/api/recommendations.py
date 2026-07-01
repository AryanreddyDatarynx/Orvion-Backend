from fastapi import APIRouter, Depends, status

from app.core.dependencies import get_current_user
from app.schema.recommendation import (
    LLMInsightResponse,
    RecommendationRefreshResponse,
)
from app.services.recommendation_service import (
    get_recommendations_for_user,
    refresh_recommendations_for_user,
)
from app.services.rate_limit_service import enforce_rate_limit

router = APIRouter(prefix="/recommendations", tags=["Recommendations"])


@router.get(
    "",
    response_model=LLMInsightResponse,
    status_code=status.HTTP_200_OK,
)
async def get_recommendations(current_user: dict = Depends(get_current_user)):
    return await get_recommendations_for_user(current_user["id"])


@router.post(
    "/generate",
    response_model=RecommendationRefreshResponse,
    status_code=status.HTTP_200_OK,
)
async def generate_recommendations(current_user: dict = Depends(get_current_user)):
    """
    Synchronously generate AI recommendations for the current user.
    Used by the 'Generate First Analysis' button on the AI Insights page.
    Runs generation immediately (no Celery worker required).
    """
    user_id = current_user["id"]

    await enforce_rate_limit(
        key=f"rate_limit:recommendations_generate:{user_id}",
        ttl_seconds=300,
        message="Please wait a few minutes before generating again.",
    )

    return await refresh_recommendations_for_user(user_id)


@router.post(
    "/refresh",
    response_model=RecommendationRefreshResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def refresh_recommendations(current_user: dict = Depends(get_current_user)):
    user_id = current_user["id"]

    await enforce_rate_limit(
        key=f"rate_limit:recommendations_refresh:{user_id}",
        ttl_seconds=10,
        message="You can refresh recommendations only once every 6 hours.",
    )

    from app.tasks.recommendation_tasks import generate_recommendations_task
    generate_recommendations_task.delay(user_id)

    return {
        "message": "Recommendation generation started",
        "status": "queued",
        "generated_at": None,
    }