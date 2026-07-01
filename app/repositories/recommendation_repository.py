from datetime import datetime, timezone

from app.core.mongodb import get_mongo_db

TIP_FALLBACK = "Focus on your weakest topic for 20 minutes today — consistency beats intensity."


def serialize_insight(insight: dict | None):
    if not insight:
        return None

    return {
        "user_id": insight.get("user_id"),
        "weak_areas": insight.get("weak_areas"),
        "strengths": insight.get("strengths"),
        "next_actions": insight.get("next_actions"),
        "readiness_level": insight.get("readiness_level", "Beginner"),
        "confidence_score": insight.get("confidence_score", 0.0),
        "generated_at": insight.get("generated_at"),
        "tip_of_day": insight.get("tip_of_day") or TIP_FALLBACK,
    }


async def get_latest_insight_for_user(user_id: str):
    db = get_mongo_db()

    insight = await db.llm_insights.find_one(
        {"user_id": user_id},
        sort=[("generated_at", -1)],
    )

    return serialize_insight(insight)


async def create_or_update_insight(
    user_id: str,
    weak_areas,
    strengths,
    next_actions,
    readiness_level: str,
    confidence_score: float,
    tip_of_day: str | None = None,
):
    db = get_mongo_db()
    generated_at = datetime.now(timezone.utc)

    await db.llm_insights.update_one(
        {"user_id": user_id},
        {
            "$set": {
                "weak_areas": weak_areas,
                "strengths": strengths,
                "next_actions": next_actions,
                "readiness_level": readiness_level,
                "confidence_score": confidence_score,
                "generated_at": generated_at,
                "updated_at": generated_at,
                "tip_of_day": tip_of_day or TIP_FALLBACK,
            },
            "$setOnInsert": {
                "user_id": user_id,
                "created_at": generated_at,
            },
        },
        upsert=True,
    )

    insight = await db.llm_insights.find_one({"user_id": user_id})

    return serialize_insight(insight)
