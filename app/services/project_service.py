import logging
from datetime import datetime, timezone

from fastapi import HTTPException, status
import tempfile
import shutil
from git import Repo
from pathlib import Path

from app.core.mongodb import get_mongo_db
from app.core.redis import redis_cache
from app.repositories.project_repository import (
    get_all_projects,
    get_project_by_id,
    get_project_progress_for_user,
    get_project_progress_for_user_and_project,
    upsert_project_progress,
)
from app.services.gamification_service import (
    PROJECT_COMPLETED_XP,
    add_xp,
    check_level_unlock,
    check_project_badge_eligibility,
    create_notification,
)
from app.services.project_review_service import (
    review_project_with_gemini,
)
from app.tasks.recommendation_tasks import (
    generate_recommendations_task,
)

logger = logging.getLogger(__name__)


async def get_projects_for_user(user_id: str, user_level: int):
    try:
        projects = await get_all_projects()
        progress_rows = await get_project_progress_for_user(user_id)

    except Exception as error:
        logger.exception(
            f"Failed to load projects for user_id={user_id}: {error}"
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Projects service is temporarily unavailable.",
        )

    progress_map = {
        row["project_id"]: row
        for row in progress_rows
    }

    result = []

    for i, project in enumerate(projects):
        progress = progress_map.get(project["id"])
        level_required = project.get("level_required", 1)

        # First project always unlocked.
        # Each subsequent project unlocks only when the previous is completed.
        if i == 0:
            is_locked = False
        else:
            prev_status = result[i - 1].get("status")
            is_locked = prev_status != "completed"

        result.append(
            {
                "id": project["id"],
                "title": project["title"],
                "level_required": level_required,
                "is_locked": is_locked,
                "status": progress.get("status") if progress else None,
                "completion_time": (
                    progress.get("completion_time") if progress else None
                ),
                "github_url": (
                    progress.get("github_url") if progress else None
                ),
                "code_quality_score": (
                    progress.get("code_quality_score") if progress else None
                ),
            }
        )

    return result


async def update_project_for_user(
    project_id: int,
    payload,
    current_user: dict,
):
    user_id = current_user["id"]
    user_level = current_user["level"]

    try:
        project = await get_project_by_id(project_id)

        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found",
            )

        level_required = project.get("level_required", 1)

        existing_progress = (
            await get_project_progress_for_user_and_project(
                user_id,
                project_id,
            )
        )

        old_status = (
            existing_progress.get("status") if existing_progress else None
        )

        github_url = (
            str(payload.github_url) if payload.github_url else None
        )

        progress = await upsert_project_progress(
            user_id=user_id,
            project_id=project_id,
            status=payload.status,
            completion_time=payload.completion_time,
            github_url=github_url,
            code_quality_score=payload.code_quality_score,
        )

        newly_completed = (
            old_status != "completed"
            and progress.get("status") == "completed"
        )

        if newly_completed:
            await add_xp(user_id=user_id, xp=PROJECT_COMPLETED_XP)
            await check_level_unlock(user_id)
            await check_project_badge_eligibility(user_id)
            await create_notification(
                user_id=user_id,
                type="project_completed",
                message=f"Project completed: {project['title']}",
            )
            generate_recommendations_task.delay(user_id)

        await redis_cache.delete(
            f"dashboard:{user_id}",
            f"readiness:{user_id}",
            f"progress:{user_id}",
            f"insights:{user_id}",
        )

        return {
            "id": project["id"],
            "title": project["title"],
            "level_required": level_required,
            "is_locked": False,
            "status": progress.get("status"),
            "completion_time": progress.get("completion_time"),
            "github_url": progress.get("github_url"),
            "code_quality_score": progress.get("code_quality_score"),
        }

    except HTTPException:
        raise

    except Exception as error:
        logger.exception(
            f"Failed to update project_id={project_id} "
            f"for user_id={user_id}: {error}"
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Project update service is temporarily unavailable.",
        )


async def upload_project_for_user(file, current_user):
    import os
    import uuid

    upload_dir = "uploads/projects"
    os.makedirs(upload_dir, exist_ok=True)
    filename = f"{uuid.uuid4()}_{file.filename}"
    path = os.path.join(upload_dir, filename)
    content = await file.read()

    with open(path, "wb") as buffer:
        buffer.write(content)

    return {"success": True, "filename": filename, "path": path}


async def analyze_project_for_user(payload, current_user):
    project = await get_project_by_id(payload.project_id)

    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    temp_dir = tempfile.mkdtemp()

    try:
        Repo.clone_from(str(payload.github_url), temp_dir, depth=1)

        repo_path = Path(temp_dir)
        code_files = []
        test_files = []
        readme_exists = False

        for file in repo_path.rglob("*"):
            if not file.is_file():
                continue
            if file.name.lower().startswith("readme"):
                readme_exists = True
            if file.suffix in [".py", ".js", ".ts", ".tsx", ".java", ".cpp", ".cs"]:
                code_files.append(file)
            if "test" in file.name.lower() or "tests" in str(file).lower():
                test_files.append(file)

        score = 50
        if readme_exists:
            score += 10
        if len(code_files) >= 10:
            score += 15
        if len(test_files) > 0:
            score += 15
        score = min(score, 100)

        return {
            "success": True,
            "project_id": payload.project_id,
            "github_url": str(payload.github_url),
            "analysis": {
                "repository_accessible": True,
                "readme_present": readme_exists,
                "code_files": len(code_files),
                "test_files": len(test_files),
                "estimated_quality": score,
            },
        }

    except Exception as e:
        return {
            "success": False,
            "repository_accessible": False,
            "error": str(e),
        }

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


async def review_project_for_user(payload, current_user):
    project = await get_project_by_id(payload.project_id)

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    review = await review_project_with_gemini(
        {
            "project_id": payload.project_id,
            "github_url": str(payload.github_url),
        }
    )

    return {"success": True, "project_id": payload.project_id, "review": review}


async def submit_project_for_user(payload, current_user):
    user_id = current_user["id"]

    project_record = await get_project_by_id(payload.project_id)

    if not project_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    try:
        review = await review_project_with_gemini(
            {
                "project_id": payload.project_id,
                "github_url": str(payload.github_url),
            }
        )
    except Exception as error:
        logger.warning(f"Gemini review unavailable: {error}")
        review = {
            "score": 70,
            "strengths": [],
            "weaknesses": [],
            "suggestions": ["AI review temporarily unavailable"],
        }

    score = review.get("score", 70)
    try:
        score = int(score)
    except Exception:
        score = 70

    db = get_mongo_db()

    await db.project_submissions.update_one(
        {
            "user_id": user_id,
            "project_id": payload.project_id,
        },
        {
            "$set": {
                "github_url": str(payload.github_url),
                "review": review,
                "score": score,
                "updated_at": datetime.now(timezone.utc),
            },
            "$setOnInsert": {
                "created_at": datetime.now(timezone.utc),
            },
        },
        upsert=True,
    )

    class SubmissionPayload:
        status = "completed"
        completion_time = 0
        github_url = payload.github_url
        code_quality_score = score

    project = await update_project_for_user(
        project_id=payload.project_id,
        payload=SubmissionPayload(),
        current_user=current_user,
    )

    return {
        "success": True,
        "score": score,
        "review": review,
        "project": project,
    }