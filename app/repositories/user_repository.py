from datetime import datetime, timezone

from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from app.core.mongodb import get_mongo_db

DEFAULT_PROGRAM_ID = "fsd"
DEFAULT_PROGRAM = "Full-Stack Developer"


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
        "program_id": user.get("program_id", DEFAULT_PROGRAM_ID),
        "program": user.get("program", DEFAULT_PROGRAM),
        "joined_at": user.get("joined_at") or user.get("created_at"),
    }


async def get_user_by_email(email: str):
    db = get_mongo_db()

    return await db.users.find_one(
        {
            "email": email.lower(),
        }
    )


async def create_user(name: str, email: str, hashed_password: str):
    db = get_mongo_db()

    now = datetime.now(timezone.utc)

    user_doc = {
        "name": name,
        "email": email.lower(),
        "hashed_password": hashed_password,
        "level": 1,
        "xp": 0,
        "streak_days": 0,
        "last_active": None,
        "program_id": DEFAULT_PROGRAM_ID,
        "program": DEFAULT_PROGRAM,
        "joined_at": now,
        "created_at": now,
    }

    try:
        result = await db.users.insert_one(user_doc)
    except DuplicateKeyError:
        return None

    user_doc["_id"] = result.inserted_id

    return serialize_user(user_doc)


async def get_user_by_id(user_id: str):
    db = get_mongo_db()

    try:
        object_id = ObjectId(user_id)
    except Exception:
        return None

    return await db.users.find_one(
        {
            "_id": object_id,
        }
    )
