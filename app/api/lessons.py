from fastapi import APIRouter, Depends, status

from app.core.dependencies import get_current_user
from app.schema.lesson import (
    LessonResponse,
    LessonProgressRequest,
    LessonProgressResponse,
    ProgressResponse,
    CompleteNodeRequest,
    CompleteNodeResponse,
)
from app.services.lesson_service import (
    get_lessons_for_user,
    update_lesson_progress_for_user,
    get_learning_progress_for_user,
    complete_node_for_user,
)
from app.services.cache_service import clear_dashboard_cache

router = APIRouter(tags=["Learning"])


@router.get(
    "/lessons",
    response_model=list[LessonResponse],
    status_code=status.HTTP_200_OK,
)
async def get_lessons(current_user: dict = Depends(get_current_user)):
    return await get_lessons_for_user(
        user_id=current_user["id"],
        user_level=current_user["level"],
    )


@router.post(
    "/lessons/{lesson_id}/progress",
    response_model=LessonProgressResponse,
    status_code=status.HTTP_200_OK,
)
async def update_lesson_progress(
    lesson_id: int,
    payload: LessonProgressRequest,
    current_user: dict = Depends(get_current_user),
):
    result = await update_lesson_progress_for_user(
        user_id=current_user["id"],
        user_level=current_user["level"],
        lesson_id=lesson_id,
        payload=payload,
    )

    await clear_dashboard_cache(current_user["id"])

    return result


@router.get(
    "/progress",
    response_model=ProgressResponse,
    status_code=status.HTTP_200_OK,
)
async def get_progress(current_user: dict = Depends(get_current_user)):
    return await get_learning_progress_for_user(
        user_id=current_user["id"],
        user_level=current_user["level"],
    )

@router.post(
    "/progress/complete",
    response_model=CompleteNodeResponse,
    status_code=status.HTTP_200_OK,
)
async def complete_node(
    payload: CompleteNodeRequest,
    current_user: dict = Depends(get_current_user),
):
    result = await complete_node_for_user(
        user_id=current_user["id"],
        user_level=current_user["level"],
        node_id=payload.node_id,
        xp_reward=payload.xp_reward or 0,
    )

    await clear_dashboard_cache(current_user["id"])

    return result
