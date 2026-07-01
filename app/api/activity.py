from fastapi import APIRouter, Depends, Query, status

from app.core.dependencies import get_current_user
from app.schema.activity import (
    ActivityLogRequest,
    ActivityLogResponse,
    StreakResponse,
    BadgeResponse,
    LeaderboardItem,
)
from app.services.activity_service import (
    log_activity_for_user,
    get_streak_for_user,
    get_badges_for_user,
    get_leaderboard,
)

router = APIRouter(tags=["Activity & Gamification"])


@router.post(
    "/activity",
    response_model=ActivityLogResponse,
    status_code=status.HTTP_200_OK,
)
async def log_activity(
    payload: ActivityLogRequest,
    current_user: dict = Depends(get_current_user),
):
    return await log_activity_for_user(
        payload=payload,
        current_user=current_user,
    )


@router.get(
    "/streaks",
    response_model=StreakResponse,
    status_code=status.HTTP_200_OK,
)
async def get_streaks(current_user: dict = Depends(get_current_user)):
    return await get_streak_for_user(current_user)


@router.get(
    "/badges",
    response_model=list[BadgeResponse],
    status_code=status.HTTP_200_OK,
)
async def get_badges(current_user: dict = Depends(get_current_user)):
    return await get_badges_for_user(current_user)


@router.get(
    "/leaderboard",
    response_model=list[LeaderboardItem],
    status_code=status.HTTP_200_OK,
)
async def get_leaderboard_api(
    limit: int = Query(default=10, ge=1, le=100),
    skip: int = Query(default=0, ge=0),
    current_user: dict = Depends(get_current_user),
):
    return await get_leaderboard(limit=limit, skip=skip)