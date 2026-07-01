from datetime import datetime, timezone, timedelta

from bson import ObjectId

from app.core.mongodb import get_mongo_db


LESSON_COMPLETED_XP = 10
TEST_PASSED_XP = 25
INTERVIEW_COMPLETED_XP = 50
PROJECT_COMPLETED_XP = 100
PASS_SCORE = 50

LEVEL_REQUIREMENTS = {
    2: {"required_lessons": 3, "min_avg_score": 60},
    3: {"required_lessons": 6, "min_avg_score": 65},
    4: {"required_lessons": 10, "min_avg_score": 70},
    5: {"required_lessons": 15, "min_avg_score": 75},
}


def normalize_to_utc(dt: datetime | None) -> datetime | None:
    """
    MongoDB/Motor can sometimes return datetime values as timezone-naive.
    This helper safely converts both naive and aware datetimes to UTC-aware datetimes.
    """
    if dt is None:
        return None

    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)

    return dt.astimezone(timezone.utc)


async def add_xp(user_id: str, xp: int):
    db = get_mongo_db()

    try:
        object_id = ObjectId(user_id)
    except Exception:
        return None

    await db.users.update_one(
        {"_id": object_id},
        {
            "$inc": {"xp": xp},
            "$set": {"last_active": datetime.now(timezone.utc)},
        },
    )

    return await db.users.find_one({"_id": object_id})


async def create_notification(user_id: str, type: str, message: str):
    db = get_mongo_db()

    notification = {
        "user_id": user_id,
        "type": type,
        "message": message,
        "is_read": False,
        "created_at": datetime.now(timezone.utc),
    }

    result = await db.notifications.insert_one(notification)
    notification["_id"] = result.inserted_id

    return notification


async def check_level_unlock(user_id: str):
    db = get_mongo_db()

    try:
        object_id = ObjectId(user_id)
    except Exception:
        return None

    user = await db.users.find_one({"_id": object_id})
    if not user:
        return None

    old_level = user.get("level", 1)
    next_level = old_level + 1

    requirements = LEVEL_REQUIREMENTS.get(next_level)
    if not requirements:
        return await db.users.find_one({"_id": object_id})

    completed_lessons = await db.lesson_progress.count_documents(
        {"user_id": user_id, "completion_status": True}
    )

    if completed_lessons < requirements["required_lessons"]:
        return await db.users.find_one({"_id": object_id})

    test_attempts = await db.test_attempts.find(
        {"user_id": user_id}
    ).to_list(length=500)

    if test_attempts:
        avg_score = sum(
            attempt.get("score", 0)
            for attempt in test_attempts
        ) / len(test_attempts)
    else:
        avg_score = 0.0

    if avg_score < requirements["min_avg_score"]:
        return await db.users.find_one({"_id": object_id})

    await db.users.update_one(
        {"_id": object_id},
        {"$set": {"level": next_level}},
    )

    await create_notification(
        user_id=user_id,
        type="level_unlock",
        message=f"Level {next_level} unlocked — new lessons available",
    )

    return await db.users.find_one({"_id": object_id})


async def update_daily_login_streak(user_id: str):
    db = get_mongo_db()

    try:
        object_id = ObjectId(user_id)
    except Exception:
        return None

    user = await db.users.find_one({"_id": object_id})
    if not user:
        return None

    now = datetime.now(timezone.utc)
    last_active = normalize_to_utc(user.get("last_active"))
    streak_days = user.get("streak_days", 0)

    if last_active is None:
        streak_days = 1
    else:
        day_gap = (now.date() - last_active.date()).days

        if day_gap == 0:
            streak_days = streak_days
        elif day_gap == 1:
            streak_days += 1
        else:
            streak_days = 1

    await db.users.update_one(
        {"_id": object_id},
        {
            "$set": {
                "streak_days": streak_days,
                "last_active": now,
            }
        },
    )

    await check_streak_badges(user_id=user_id, streak_days=streak_days)

    return await db.users.find_one({"_id": object_id})


async def get_or_create_badge_award(
    user_id: str,
    badge_id: int,
    name: str,
    description: str,
):
    db = get_mongo_db()

    existing = await db.user_badges.find_one(
        {
            "user_id": user_id,
            "badge_id": badge_id,
        }
    )

    if existing:
        return existing

    user_badge = {
        "user_id": user_id,
        "badge_id": badge_id,
        "name": name,
        "description": description,
        "awarded_at": datetime.now(timezone.utc),
    }

    result = await db.user_badges.insert_one(user_badge)
    user_badge["_id"] = result.inserted_id

    await create_notification(
        user_id=user_id,
        type="badge",
        message=f"New badge: {name}",
    )

    return user_badge


async def check_streak_badges(user_id: str, streak_days: int):
    if streak_days >= 1:
        await get_or_create_badge_award(
            user_id=user_id,
            badge_id=1,
            name="First Step",
            description="Logged your first active day",
        )

    if streak_days >= 7:
        await get_or_create_badge_award(
            user_id=user_id,
            badge_id=2,
            name="7-Day Streak",
            description="Maintained a 7-day activity streak",
        )

    if streak_days >= 30:
        await get_or_create_badge_award(
            user_id=user_id,
            badge_id=3,
            name="30-Day Streak",
            description="Maintained a 30-day activity streak",
        )


async def check_project_badge_eligibility(user_id: str):
    await get_or_create_badge_award(
        user_id=user_id,
        badge_id=4,
        name="Project Completer",
        description="Completed a project successfully",
    )


async def trigger_low_test_score_notification(
    user_id: str,
    topic: str,
    score: int,
):
    if score < PASS_SCORE:
        await create_notification(
            user_id=user_id,
            type="test_alert",
            message=f"Revise {topic} — you scored below threshold",
        )


async def check_inactivity_and_notify(user_id: str):
    db = get_mongo_db()

    try:
        object_id = ObjectId(user_id)
    except Exception:
        return None

    user = await db.users.find_one({"_id": object_id})
    if not user:
        return None

    last_active = normalize_to_utc(user.get("last_active"))
    if last_active is None:
        return None

    inactive_for = datetime.now(timezone.utc) - last_active

    if inactive_for >= timedelta(hours=20):
        await create_notification(
            user_id=user_id,
            type="reengagement",
            message="Your streak is at risk! Log in to keep it",
        )

    return user