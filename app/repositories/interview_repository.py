from datetime import datetime, timezone

from app.core.mongodb import get_mongo_db


def serialize_interview(interview: dict | None):
    if not interview:
        return None

    technical_score = interview.get("technical_score") or 0
    communication_score = interview.get("communication_score") or 0
    problem_solving_score = interview.get("problem_solving_score") or 0
    clarity_score = interview.get("clarity_score") or 0

    # Compute a simple average as the overall score
    scored_fields = [s for s in [technical_score, communication_score, problem_solving_score, clarity_score] if s]
    overall_score = round(sum(scored_fields) / len(scored_fields)) if scored_fields else None

    created_at = interview.get("created_at")
    date_str = created_at.isoformat() if hasattr(created_at, "isoformat") else str(created_at) if created_at else None

    return {
        "id": str(interview["_id"]),
        "user_id": interview.get("user_id"),
        "title": interview.get("title") or interview.get("session_title") or f"Mock Interview",
        "date": date_str,
        "overall_score": overall_score,
        "technical_score": technical_score,
        "communication_score": communication_score,
        "problem_solving_score": problem_solving_score,
        "clarity_score": clarity_score,
        "feedback_text": interview.get("feedback_text"),
        "question_level_breakdown": interview.get("question_level_breakdown"),
        "created_at": created_at,
    }


async def get_all_interviews_for_user(
    user_id: str,
    limit: int = 20,
    skip: int = 0,
):
    db = get_mongo_db()

    cursor = (
        db.interviews.find({"user_id": user_id})
        .sort("created_at", -1)
        .skip(skip)
        .limit(limit)
    )

    rows = await cursor.to_list(length=limit)

    return [serialize_interview(row) for row in rows]


async def get_latest_interview_for_user(user_id: str):
    db = get_mongo_db()

    interview = await db.interviews.find_one(
        {"user_id": user_id},
        sort=[("created_at", -1)],
    )

    return serialize_interview(interview)


async def create_interview_for_user(
    user_id: str,
    technical_score: int,
    communication_score: int,
    feedback_text: str | None = None,
    question_level_breakdown: dict | None = None,
):
    db = get_mongo_db()

    interview_doc = {
        "user_id": user_id,
        "technical_score": technical_score,
        "communication_score": communication_score,
        "feedback_text": feedback_text,
        "question_level_breakdown": question_level_breakdown or {},
        "created_at": datetime.now(timezone.utc),
    }

    result = await db.interviews.insert_one(interview_doc)
    interview_doc["_id"] = result.inserted_id

    return serialize_interview(interview_doc)


create_interview = create_interview_for_user