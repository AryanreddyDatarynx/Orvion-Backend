from datetime import datetime, timezone

from bson import ObjectId

from app.core.mongodb import get_mongo_db


def _split_message(message: str | None):
    """
    Derive title and description from a single message string.
    If the message contains a period or newline, the first sentence
    becomes the title and the rest becomes the description.
    """
    if not message:
        return "", ""

    for sep in (".\n", "\n", ". "):
        if sep in message:
            idx = message.index(sep)
            title = message[:idx + 1].strip()
            description = message[idx + len(sep):].strip()
            return title, description

    # Single sentence — use as both title and truncate for title if long
    if len(message) <= 80:
        return message, ""

    return message[:80].rstrip() + "…", message


def serialize_notification(notification: dict | None):
    if not notification:
        return None

    message = notification.get("message", "")

    # Support explicit title/description fields stored in MongoDB,
    # otherwise derive them from the message string
    title = notification.get("title") or None
    description = notification.get("description") or None

    if title is None or description is None:
        derived_title, derived_description = _split_message(message)
        title = title or derived_title
        description = description or derived_description

    return {
        "id": str(notification["_id"]),
        "user_id": notification.get("user_id"),
        "type": notification.get("type"),
        "message": message,
        "title": title,
        "description": description,
        "is_read": notification.get("is_read", False),
        "created_at": notification.get("created_at"),
    }


async def get_all_notifications_for_user(
    user_id: str,
    limit: int = 20,
    skip: int = 0,
):
    db = get_mongo_db()

    cursor = (
        db.notifications.find({"user_id": user_id})
        .sort("created_at", -1)
        .skip(skip)
        .limit(limit)
    )

    rows = await cursor.to_list(length=limit)

    return [serialize_notification(row) for row in rows]


async def get_notification_by_id_for_user(notification_id: str, user_id: str):
    db = get_mongo_db()

    try:
        object_id = ObjectId(notification_id)
    except Exception:
        return None

    notification = await db.notifications.find_one(
        {
            "_id": object_id,
            "user_id": user_id,
        }
    )

    return serialize_notification(notification)


async def mark_notification_as_read(notification_id: str, user_id: str):
    db = get_mongo_db()

    try:
        object_id = ObjectId(notification_id)
    except Exception:
        return None

    await db.notifications.update_one(
        {
            "_id": object_id,
            "user_id": user_id,
        },
        {
            "$set": {
                "is_read": True,
                "read_at": datetime.now(timezone.utc),
            }
        },
    )

    notification = await db.notifications.find_one(
        {
            "_id": object_id,
            "user_id": user_id,
        }
    )

    return serialize_notification(notification)
