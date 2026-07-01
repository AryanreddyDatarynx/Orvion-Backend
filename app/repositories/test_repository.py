import logging
from datetime import datetime, timezone
from app.core.mongodb import get_mongo_db

logger = logging.getLogger(__name__)


def serialize_test(test: dict | None) -> dict | None:
    if not test:
        return None

    test_id = test.get("id")

    # FIX: Prevents ResponseValidationError if the ID is missing or None
    if test_id is None:
        logger.warning(f"Skipping corrupt test record missing an ID: {test.get('title')!r}")
        return None

    try:
        validated_id = int(test_id)
    except (ValueError, TypeError):
        logger.warning(f"Coercing invalid test ID format: {test_id!r} to 0")
        validated_id = 0

    return {
        "id": validated_id,
        "title": test.get("title", ""),
        "topic": test.get("topic", "General"),
        "level_required": test.get("level_required", 1),
    }


def serialize_test_attempt(attempt: dict | None) -> dict | None:
    if not attempt:
        return None
    return {
        "user_id": attempt.get("user_id"),
        "test_id": attempt.get("test_id"),
        "score": attempt.get("score", 0),
        "time_taken": attempt.get("time_taken", 0),
        "topic_breakdown": attempt.get("topic_breakdown", {}),
        "attempt_count": attempt.get("attempt_count", 1),
        "updated_at": attempt.get("updated_at"),
    }


async def get_all_tests():
    db = get_mongo_db()
    cursor = db.tests.find({}).sort([
        ("level_required", 1),
        ("id", 1),
    ])
    tests = await cursor.to_list(length=500)
    serialized_tests = [serialize_test(t) for t in tests]
    return [t for t in serialized_tests if t is not None]


async def get_test_by_id(test_id: int):
    db = get_mongo_db()
    # FIX: Changed 'project_id' bug to correct 'test_id' argument query
    test = await db.tests.find_one({"id": test_id})
    return serialize_test(test)


# FIX: Added missing function requested explicitly by test_service.py
async def get_test_attempt_for_user(user_id: str, test_id: int):
    db = get_mongo_db()
    attempt = await db.test_attempts.find_one({
        "user_id": user_id,
        "test_id": test_id
    })
    return serialize_test_attempt(attempt)


async def get_all_test_attempts_for_user(user_id: str):
    db = get_mongo_db()
    cursor = db.test_attempts.find({"user_id": user_id})
    attempts = await cursor.to_list(length=500)
    return [serialize_test_attempt(attempt) for attempt in attempts]


async def upsert_test_attempt(user_id: str, test_id: int, score: int, time_taken: int, topic_breakdown=None):
    db = get_mongo_db()
    existing_attempt = await db.test_attempts.find_one({"user_id": user_id, "test_id": test_id})
    attempt_count = (existing_attempt.get("attempt_count", 1) + 1) if existing_attempt else 1
    now = datetime.now(timezone.utc)
    
    await db.test_attempts.update_one(
        {"user_id": user_id, "test_id": test_id},
        {
            "$set": {
                "score": score,
                "time_taken": time_taken,
                "topic_breakdown": topic_breakdown or {},
                "attempt_count": attempt_count,
                "updated_at": now,
            },
            "$setOnInsert": {
                "user_id": user_id,
                "test_id": test_id,
                "created_at": now,
            }
        },
        upsert=True
    )
    
    updated_attempt = await db.test_attempts.find_one({"user_id": user_id, "test_id": test_id})
    return serialize_test_attempt(updated_attempt)