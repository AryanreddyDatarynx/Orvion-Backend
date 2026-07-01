from fastapi import APIRouter, Depends, Query, status

from app.core.dependencies import get_current_user
from app.schema.notification import (
    NotificationResponse,
    NotificationReadRequest,
    NotificationReadResponse,
)
from app.services.notification_service import (
    get_notifications_for_user,
    mark_notification_read_for_user,
)

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get(
    "",
    response_model=list[NotificationResponse],
    status_code=status.HTTP_200_OK,
)
async def get_notifications(
    limit: int = Query(default=20, ge=1, le=100),
    skip: int = Query(default=0, ge=0),
    current_user: dict = Depends(get_current_user),
):
    return await get_notifications_for_user(
        user_id=current_user["id"],
        limit=limit,
        skip=skip,
    )


@router.post(
    "/read",
    response_model=NotificationReadResponse,
    status_code=status.HTTP_200_OK,
)
async def mark_notification_read(
    payload: NotificationReadRequest,
    current_user: dict = Depends(get_current_user),
):
    return await mark_notification_read_for_user(
        payload=payload,
        user_id=current_user["id"],
    )