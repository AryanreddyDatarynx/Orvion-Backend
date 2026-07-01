from datetime import date, datetime, timezone

from bson import ObjectId

from app.core.mongodb import get_mongo_db


def serialize_activity(activity: dict | None):
    if not activity:
        return None

    return {
        "user_id": activity.get("user_id"),
        "date": activity.get("date"),
        "active_time_mins": activity.get("active_time_mins", 0),
        "streak_days": activity.get("streak_days", 0),
        "inactivity_days": activity.get("inactivity_days", 0),
    }


def serialize_user(user: dict | None):
    if not user:
        return None

    return {
        "id": str(user["_id"]),
        "name": user.get("name"),
        "email": user.get("email"),
        "level": user.get("level", 1),
        "xp": user.get("xp", 0),
        "streak_days": user.get("streak_days", 0),
        "last_active": user.get("last_active"),
    }


async def get_activity_for_user_by_date(user_id: str, activity_date: date):
    db = get_mongo_db()

    activity = await db.activity_log.find_one(
        {
            "user_id": user_id,
            "date": activity_date.isoformat(),
        }
    )

    return serialize_activity(activity)


async def get_latest_activity_for_user(user_id: str):
    db = get_mongo_db()

    activity = await db.activity_log.find_one(
        {"user_id": user_id},
        sort=[("date", -1)],
    )

    return serialize_activity(activity)


async def upsert_activity_log(
    user_id: str,
    activity_date: date,
    active_time_mins: int,
    streak_days: int,
    inactivity_days: int,
):
    db = get_mongo_db()
    activity_date_str = activity_date.isoformat()
    now = datetime.now(timezone.utc)

    await db.activity_log.update_one(
        {
            "user_id": user_id,
            "date": activity_date_str,
        },
        {
            "$set": {
                "active_time_mins": active_time_mins,
                "streak_days": streak_days,
                "inactivity_days": inactivity_days,
                "updated_at": now,
            },
            "$setOnInsert": {
                "user_id": user_id,
                "date": activity_date_str,
                "created_at": now,
            },
        },
        upsert=True,
    )

    activity = await db.activity_log.find_one(
        {
            "user_id": user_id,
            "date": activity_date_str,
        }
    )

    return serialize_activity(activity)


async def get_activity_history_for_user(user_id: str, limit: int = 30):
    db = get_mongo_db()

    cursor = (
        db.activity_log.find({"user_id": user_id})
        .sort("date", -1)
        .limit(limit)
    )

    rows = await cursor.to_list(length=limit)

    return [serialize_activity(row) for row in rows]


async def update_user_xp_and_streak(
    user_id: str,
    xp_to_add: int,
    streak_days: int,
):
    db = get_mongo_db()

    try:
        object_id = ObjectId(user_id)
    except Exception:
        return None

    await db.users.update_one(
        {"_id": object_id},
        {
            "$inc": {"xp": xp_to_add},
            "$set": {
                "streak_days": streak_days,
                "last_active": datetime.now(timezone.utc),
            },
        },
    )

    user = await db.users.find_one({"_id": object_id})

    return serialize_user(user)


async def get_leaderboard_users(
    limit: int = 10,
    skip: int = 0,
):
    db = get_mongo_db()

    cursor = (
        db.users.find({})
        .sort([
            ("xp", -1),
            ("streak_days", -1),
            ("name", 1),
        ])
        .skip(skip)
        .limit(limit)
    )

    users = await cursor.to_list(length=limit)

    return [serialize_user(user) for user in users]


async def get_user_badges(user_id: str):
    db = get_mongo_db()

    cursor = db.user_badges.find({"user_id": user_id}).sort("awarded_at", -1)
    rows = await cursor.to_list(length=100)

    return [
        {
            "badge_id": row.get("badge_id"),
            "name": row.get("name"),
            "description": row.get("description"),
            "awarded_at": row.get("awarded_at"),
        }
        for row in rows
    ]


async def get_user_badge(user_id: str, badge_id: int):
    db = get_mongo_db()

    return await db.user_badges.find_one(
        {
            "user_id": user_id,
            "badge_id": badge_id,
        }
    )


async def award_badge(user_id: str, badge_id: int):
    db = get_mongo_db()

    badge_map = {
        1: {
            "name": "First Activity",
            "description": "Logged activity for the first time",
        },
        2: {
            "name": "7-Day Streak",
            "description": "Maintained a 7-day activity streak",
        },
        3: {
            "name": "30-Day Streak",
            "description": "Maintained a 30-day activity streak",
        },
    }

    badge = badge_map.get(
        badge_id,
        {
            "name": f"Badge {badge_id}",
            "description": "Achievement badge",
        },
    )

    await db.user_badges.update_one(
        {
            "user_id": user_id,
            "badge_id": badge_id,
        },
        {
            "$setOnInsert": {
                "user_id": user_id,
                "badge_id": badge_id,
                "name": badge["name"],
                "description": badge["description"],
                "awarded_at": datetime.now(timezone.utc),
            }
        },
        upsert=True,
    )

    return await get_user_badge(user_id, badge_id)