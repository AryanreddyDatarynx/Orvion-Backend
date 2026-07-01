from datetime import datetime, timezone

from app.core.mongodb import get_mongo_db


def serialize_project(project: dict | None):
    if not project:
        return None

    return {
        "id": project.get("id"),
        "title": project.get("title"),
        "level_required": project.get("level_required", 1),
    }


def serialize_project_progress(progress: dict | None):
    if not progress:
        return None

    return {
        "user_id": progress.get("user_id"),
        "project_id": progress.get("project_id"),
        "status": progress.get("status"),
        "completion_time": progress.get("completion_time"),
        "github_url": progress.get("github_url"),
        "code_quality_score": progress.get("code_quality_score"),
        "updated_at": progress.get("updated_at"),
    }


async def get_all_projects():
    db = get_mongo_db()

    cursor = db.projects.find({}).sort([
        ("level_required", 1),
        ("id", 1),
    ])

    projects = await cursor.to_list(length=500)

    return [serialize_project(project) for project in projects]


async def get_project_by_id(project_id: int):
    db = get_mongo_db()

    project = await db.projects.find_one({"id": project_id})

    return serialize_project(project)


async def get_project_progress_for_user(user_id: str):
    db = get_mongo_db()

    cursor = db.project_progress.find({"user_id": user_id})
    rows = await cursor.to_list(length=500)

    return [serialize_project_progress(row) for row in rows]


async def get_project_progress_for_user_and_project(
    user_id: str,
    project_id: int,
):
    db = get_mongo_db()

    progress = await db.project_progress.find_one(
        {
            "user_id": user_id,
            "project_id": project_id,
        }
    )

    return serialize_project_progress(progress)


async def upsert_project_progress(
    user_id: str,
    project_id: int,
    status: str,
    completion_time: int | None = None,
    github_url: str | None = None,
    code_quality_score: int | None = None,
):
    db = get_mongo_db()
    now = datetime.now(timezone.utc)

    await db.project_progress.update_one(
        {
            "user_id": user_id,
            "project_id": project_id,
        },
        {
            "$set": {
                "status": status,
                "completion_time": completion_time,
                "github_url": github_url,
                "code_quality_score": code_quality_score,
                "updated_at": now,
            },
            "$setOnInsert": {
                "user_id": user_id,
                "project_id": project_id,
                "created_at": now,
            },
        },
        upsert=True,
    )

    progress = await db.project_progress.find_one(
        {
            "user_id": user_id,
            "project_id": project_id,
        }
    )

    return serialize_project_progress(progress)