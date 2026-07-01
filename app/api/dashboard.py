from fastapi import APIRouter, Depends, status

from app.core.dependencies import get_current_user
from app.schema.dashboard import DashboardResponse, ReadinessScoreResponse
from app.services.dashboard_service import (
    get_dashboard_data,
    get_readiness_score_data,
)

router = APIRouter(tags=["Dashboard"])


@router.get(
    "/dashboard",
    response_model=DashboardResponse,
    status_code=status.HTTP_200_OK,
)
async def dashboard(current_user: dict = Depends(get_current_user)):
    return await get_dashboard_data(current_user["id"])


@router.get(
    "/readiness-score",
    response_model=ReadinessScoreResponse,
    status_code=status.HTTP_200_OK,
)
async def readiness_score(current_user: dict = Depends(get_current_user)):
    return await get_readiness_score_data(current_user["id"])