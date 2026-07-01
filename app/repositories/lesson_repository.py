from datetime import datetime, timezone
import logging

from app.core.mongodb import get_mongo_db

logger = logging.getLogger(__name__)


def serialize_lesson(lesson: dict | None) -> dict | None:
    if not lesson:
        return None

    lesson_id = lesson.get("id")
    duration = lesson.get("duration", 0)

    # Defensively skip lessons with no id — they are corrupt/legacy records
    if lesson_id is None:
        logger.warning(f"Skipping lesson with missing id: {lesson.get('title')!r}")
        return None

    # Defensively coerce duration if it was stored as a string e.g. "40 min"
    if isinstance(duration, str):
        logger.warning(
            f"Lesson id={lesson_id} has non-integer duration={duration!r}, coercing."
        )
        try:
            duration = int("".join(filter(str.isdigit, duration))) or 0
        except (ValueError, TypeError):
            duration = 0

    return {
        "id": int(lesson_id),
        "title": lesson.get("title", ""),
        "level_required": lesson.get("level_required", 1),
        "duration": duration,
    }


def serialize_lesson_progress(progress: dict | None) -> dict | None:
    if not progress:
        return None

    return {
        "user_id": progress.get("user_id"),
        "lesson_id": progress.get("lesson_id"),
        "watch_time": progress.get("watch_time", 0),
        "completion_status": progress.get("completion_status", False),
        "rewatch_count": progress.get("rewatch_count", 0),
        "last_accessed_at": progress.get("last_accessed_at"),
    }


async def get_all_lessons() -> list[dict]:
    db = get_mongo_db()

    cursor = db.lessons.find({}, {"_id": 0}).sort([
        ("level_required", 1),
        ("id", 1),
    ])

    lessons = await cursor.to_list(length=500)

    # Filter out None results from serialize_lesson (corrupt/legacy records)
    return [s for lesson in lessons if (s := serialize_lesson(lesson)) is not None]


async def get_lesson_by_id(lesson_id: int) -> dict | None:
    db = get_mongo_db()

    lesson = await db.lessons.find_one({"id": lesson_id}, {"_id": 0})

    return serialize_lesson(lesson)


async def get_lesson_progress(user_id: str, lesson_id: int) -> dict | None:
    db = get_mongo_db()

    progress = await db.lesson_progress.find_one(
        {
            "user_id": user_id,
            "lesson_id": lesson_id,
        },
        {"_id": 0},
    )

    return serialize_lesson_progress(progress)


async def upsert_lesson_progress(
    user_id: str,
    lesson_id: int,
    watch_time: int,
    completion_status: bool,
    rewatch_count: int,
    last_accessed_at: datetime,
) -> dict | None:
    db = get_mongo_db()

    await db.lesson_progress.update_one(
        {
            "user_id": user_id,
            "lesson_id": lesson_id,
        },
        {
            "$set": {
                "watch_time": watch_time,
                "completion_status": completion_status,
                "rewatch_count": rewatch_count,
                "last_accessed_at": last_accessed_at,
            },
            "$setOnInsert": {
                "user_id": user_id,
                "lesson_id": lesson_id,
                "created_at": datetime.now(timezone.utc),
            },
        },
        upsert=True,
    )

    progress = await db.lesson_progress.find_one(
        {
            "user_id": user_id,
            "lesson_id": lesson_id,
        },
        {"_id": 0},
    )

    return serialize_lesson_progress(progress)


async def upsert_node_completion(
    user_id: str,
    node_id: str,
) -> tuple[dict, bool]:
    """
    Marks a curriculum node (identified by its frontend node_id string, e.g.
    "node_fsd_m0_w1") as completed for the user.

    Returns (node_progress_doc, newly_completed) where ``newly_completed`` is
    True only the first time the node is completed. This makes XP awards
    idempotent — re-completing a node never double-awards XP.
    """
    db = get_mongo_db()

    existing = await db.node_progress.find_one(
        {"user_id": user_id, "node_id": node_id},
        {"_id": 0},
    )

    if existing and existing.get("completion_status"):
        return existing, False

    now = datetime.now(timezone.utc)

    await db.node_progress.update_one(
        {"user_id": user_id, "node_id": node_id},
        {
            "$set": {
                "completion_status": True,
                "completed_at": now,
            },
            "$setOnInsert": {
                "user_id": user_id,
                "node_id": node_id,
                "created_at": now,
            },
        },
        upsert=True,
    )

    doc = await db.node_progress.find_one(
        {"user_id": user_id, "node_id": node_id},
        {"_id": 0},
    )

    return doc, True


async def get_completed_node_ids(user_id: str) -> list[str]:
    db = get_mongo_db()

    cursor = db.node_progress.find(
        {"user_id": user_id, "completion_status": True},
        {"_id": 0, "node_id": 1},
    )

    docs = await cursor.to_list(length=2000)

    return [d["node_id"] for d in docs if d.get("node_id")]


async def get_user_learning_progress_summary(user_id: str) -> dict:
    db = get_mongo_db()

    # Learning-path completions are tracked by node_id (the curriculum is owned
    # by the frontend), so completed_lessons is the count of completed nodes.
    completed_node_ids = await get_completed_node_ids(user_id)
    completed_lessons = len(completed_node_ids)

    total_lessons = await db.lessons.count_documents({})

    pipeline = [
        {
            "$match": {
                "user_id": user_id,
            }
        },
        {
            "$group": {
                "_id": None,
                "total_watch_time": {
                    "$sum": "$watch_time",
                },
            }
        },
    ]

    result = await db.lesson_progress.aggregate(pipeline).to_list(length=1)

    total_watch_time = result[0]["total_watch_time"] if result else 0

    # Fetch per-lesson completion statuses for the nodes array
    all_lessons = await db.lessons.find({}, {"_id": 0, "id": 1}).sort([
        ("level_required", 1),
        ("id", 1),
    ]).to_list(length=500)

    progress_docs = await db.lesson_progress.find(
        {"user_id": user_id},
        {"_id": 0, "lesson_id": 1, "completion_status": 1, "watch_time": 1},
    ).to_list(length=500)

    progress_map = {p["lesson_id"]: p for p in progress_docs}

    nodes = []
    found_first_active = False

    for lesson in all_lessons:
        lesson_id = lesson.get("id")
        if lesson_id is None:
            continue

        progress = progress_map.get(lesson_id)

        if progress and progress.get("completion_status"):
            node_status = "completed"
        elif not found_first_active and progress and progress.get("watch_time", 0) > 0:
            node_status = "active"
            found_first_active = True
        elif not found_first_active and not progress:
            node_status = "active"
            found_first_active = True
        elif found_first_active:
            node_status = "locked"
        else:
            node_status = "locked"

        nodes.append({
            "node_id": f"node_{lesson_id}",
            "lesson_id": lesson_id,
            "status": node_status,
        })

    return {
        "completed_lessons": completed_lessons,
        "total_lessons": total_lessons,
        "total_watch_time": total_watch_time,
        "nodes": nodes,
        "completed_nodes": completed_node_ids,
    }