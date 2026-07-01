import logging
from datetime import date, datetime

from fastapi import HTTPException, status

from app.core.config import settings
from app.core.redis import redis_cache
from app.repositories.activity_repository import (
    get_activity_for_user_by_date,
    get_latest_activity_for_user,
    upsert_activity_log,
    get_activity_history_for_user,
    update_user_xp_and_streak,
    get_leaderboard_users,
    get_user_badges,
    get_user_badge,
    award_badge,
)

logger = logging.getLogger(__name__)

XP_PER_ACTIVE_SESSION = 5
MIN_ACTIVE_MINUTES_FOR_XP = 10


def _calculate_streak_and_inactivity(latest_activity, today: date):
    if not latest_activity:
        return 1, 0

    latest_date = latest_activity["date"]

    if isinstance(latest_date, str):
        latest_date = date.fromisoformat(latest_date)

    elif isinstance(latest_date, datetime):
        latest_date = latest_date.date()

    gap = (today - latest_date).days

    if gap == 0:
        return latest_activity.get("streak_days", 1), 0

    if gap == 1:
        return latest_activity.get("streak_days", 0) + 1, 0

    return 1, gap - 1


async def _check_and_award_badges(user_id: str, streak_days: int):
    if streak_days >= 1 and not await get_user_badge(user_id, 1):
        await award_badge(user_id, 1)

    if streak_days >= 7 and not await get_user_badge(user_id, 2):
        await award_badge(user_id, 2)

    if streak_days >= 30 and not await get_user_badge(user_id, 3):
        await award_badge(user_id, 3)


async def log_activity_for_user(payload, current_user: dict):
    user_id = current_user["id"]
    today = date.today()

    try:
        existing_activity = await get_activity_for_user_by_date(
            user_id,
            today,
        )

        latest_activity = await get_latest_activity_for_user(user_id)

        new_streak, inactivity_days = _calculate_streak_and_inactivity(
            latest_activity,
            today,
        )

        previous_active_time = (
            existing_activity.get("active_time_mins", 0)
            if existing_activity
            else 0
        )

        updated_activity = await upsert_activity_log(
            user_id=user_id,
            activity_date=today,
            active_time_mins=(
                previous_active_time + payload.active_time_mins
            ),
            streak_days=new_streak,
            inactivity_days=inactivity_days,
        )

        xp_to_award = (
            XP_PER_ACTIVE_SESSION
            if payload.active_time_mins >= MIN_ACTIVE_MINUTES_FOR_XP
            else 0
        )

        updated_user = await update_user_xp_and_streak(
            user_id=user_id,
            xp_to_add=xp_to_award,
            streak_days=new_streak,
        )

        if not updated_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )

        await _check_and_award_badges(
            user_id,
            updated_user["streak_days"],
        )

        await redis_cache.delete(
            f"dashboard:{user_id}",
            f"readiness:{user_id}",
            f"progress:{user_id}",
        )

        await redis_cache.delete_pattern("leaderboard:*")

        return {
            "message": "Activity logged successfully",
            "activity_date": updated_activity["date"],
            "active_time_mins": updated_activity["active_time_mins"],
            "current_streak": updated_user["streak_days"],
            "streak_days": updated_user["streak_days"],   # frontend alias
            "inactivity_days": updated_activity["inactivity_days"],
            "total_xp": updated_user["xp"],
            "xp": updated_user["xp"],                    # frontend alias
        }

    except HTTPException:
        raise

    except Exception as error:
        logger.exception(
            f"Failed to log activity for user_id={user_id}: {error}"
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Activity service is temporarily unavailable.",
        )


async def get_streak_for_user(current_user: dict):
    user_id = current_user["id"]

    try:
        history = await get_activity_history_for_user(user_id)

        # Compute longest streak from history for the frontend
        longest = current_user.get("streak_days", 0)
        running = 0
        for item in sorted(history, key=lambda x: x.get("date", "")):
            running = item.get("streak_days", running)
            if running > longest:
                longest = running

        return {
            "current_streak": current_user.get("streak_days", 0),
            "longest_streak": longest,
            "history": history,
        }

    except Exception as error:
        logger.exception(
            f"Failed to load streaks for user_id={user_id}: {error}"
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Streak service is temporarily unavailable.",
        )


async def get_badges_for_user(current_user: dict):
    user_id = current_user["id"]

    try:
        badges = await get_user_badges(user_id)

        BADGE_DEFINITIONS = {
            1: {"name": "First Step", "description": "Logged your first active day.", "icon": "zap", "rarity": "common"},
            2: {"name": "Week Warrior", "description": "Maintained a 7-day streak.", "icon": "flame", "rarity": "rare"},
            3: {"name": "Monthly Master", "description": "Maintained a 30-day streak.", "icon": "trophy", "rarity": "epic"},
        }

        result = []

        for badge in badges:
            raw_id = (
                badge.get("badge_id")
                or badge.get("_id")
                or badge.get("id")
            )
            numeric_id = int(raw_id) if str(raw_id).isdigit() else None
            definition = BADGE_DEFINITIONS.get(numeric_id, {})
            awarded_at = (
                badge.get("awarded_at")
                or badge.get("earned_at")
                or badge.get("created_at")
            )

            result.append(
                {
                    "id": str(raw_id),
                    "name": definition.get("name") or badge.get("name") or "Badge",
                    "description": definition.get("description") or badge.get("description") or "",
                    "icon": definition.get("icon", "award"),
                    "rarity": definition.get("rarity", "common"),
                    "is_earned": awarded_at is not None,
                    "awarded_at": awarded_at,
                }
            )

        return result

    except Exception as error:
        logger.exception(
            f"Failed to load badges for user_id={user_id}: {error}"
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Badge service is temporarily unavailable.",
        )


async def get_leaderboard(
    limit: int = 10,
    skip: int = 0,
):
    cache_key = f"leaderboard:{limit}:{skip}"

    cached_data = await redis_cache.get(cache_key)

    if cached_data is not None:
        return cached_data

    try:
        users = await get_leaderboard_users(
            limit=limit,
            skip=skip,
        )

        result = []

        for index, user in enumerate(users, start=skip + 1):
            result.append(
                {
                    "user_id": user["id"],
                    "name": user["name"],
                    "xp": user.get("xp", 0),
                    "level": user.get("level", 1),
                    "streak_days": user.get("streak_days", 0),
                    "rank": index,
                }
            )

        await redis_cache.set(
            cache_key,
            result,
            ttl=settings.LEADERBOARD_CACHE_TTL,
        )

        return result

    except Exception as error:
        logger.exception(f"Failed to load leaderboard: {error}")

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Leaderboard service is temporarily unavailable.",
        )