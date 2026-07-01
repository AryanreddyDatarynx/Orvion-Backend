from fastapi import APIRouter, Depends, Query, status

from app.core.dependencies import get_current_user
from app.schema.interview import (
    InterviewCreateRequest,
    InterviewCreateResponse,
    InterviewResponse,
    InterviewSyncResponse,
)
from app.services.interview_service import (
    get_interviews_for_user,
    create_interview_for_current_user,
    sync_interviews_for_user,
)

router = APIRouter(prefix="/interviews", tags=["Interviews"])


@router.get(
    "",
    response_model=list[InterviewResponse],
    status_code=status.HTTP_200_OK,
)
async def get_interviews(
    limit: int = Query(default=20, ge=1, le=100),
    skip: int = Query(default=0, ge=0),
    current_user: dict = Depends(get_current_user),
):
    return await get_interviews_for_user(
        user_id=current_user["id"],
        limit=limit,
        skip=skip,
    )


@router.post(
    "",
    response_model=InterviewCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_interview(
    payload: InterviewCreateRequest,
    current_user: dict = Depends(get_current_user),
):
    return await create_interview_for_current_user(
        current_user=current_user,
        technical_score=payload.technical_score,
        communication_score=payload.communication_score,
        feedback_text=payload.feedback_text,
        question_level_breakdown=payload.question_level_breakdown,
    )


@router.post(
    "/sync",
    response_model=InterviewSyncResponse,
    status_code=status.HTTP_200_OK,
)
async def sync_interviews(current_user: dict = Depends(get_current_user)):
    return await sync_interviews_for_user(current_user)