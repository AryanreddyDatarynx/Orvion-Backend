import logging

from fastapi import HTTPException, status

from app.repositories.notification_repository import (
    get_all_notifications_for_user,
    get_notification_by_id_for_user,
    mark_notification_as_read,
)

logger = logging.getLogger(__name__)


async def get_notifications_for_user(
    user_id: str,
    limit: int = 20,
    skip: int = 0,
):
    try:
        return await get_all_notifications_for_user(
            user_id=user_id,
            limit=limit,
            skip=skip,
        )

    except Exception as error:
        logger.exception(f"Failed to load notifications for user_id={user_id}: {error}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Notifications service is temporarily unavailable.",
        )


async def mark_notification_read_for_user(payload, user_id: str):
    try:
        notification = await get_notification_by_id_for_user(
            notification_id=payload.notification_id,
            user_id=user_id,
        )

        if not notification:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Notification not found",
            )

        updated = await mark_notification_as_read(
            notification_id=payload.notification_id,
            user_id=user_id,
        )

        return {
            "message": "Notification marked as read",
            "notification_id": updated["id"],
            "is_read": updated["is_read"],
        }

    except HTTPException:
        raise

    except Exception as error:
        logger.exception(
            f"Failed to mark notification read for user_id={user_id}: {error}"
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Notification update service is temporarily unavailable.",
        )