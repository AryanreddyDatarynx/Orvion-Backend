from bson import ObjectId

from app.core.mongodb import get_mongo_db
from app.services.analytics_service import (
    calculate_average_test_score,
    calculate_average_interview_score,
    calculate_project_completion_score,
    calculate_total_active_minutes,
    calculate_weighted_engagement_score,
    calculate_readiness_score,
)


def to_object_id(user_id: str):
    try:
        return ObjectId(user_id)
    except Exception:
        return None


async def calculate_actual_readiness_score_for_user(user_id: str):
    db = get_mongo_db()

    test_attempts = await db.test_attempts.find(
        {
            "user_id": user_id,
        }
    ).to_list(length=500)

    interviews = await db.interviews.find(
        {
            "user_id": user_id,
        }
    ).to_list(length=500)

    all_projects = await db.projects.find({}).to_list(length=500)

    project_progress = await db.project_progress.find(
        {
            "user_id": user_id,
        }
    ).to_list(length=500)

    progress_map = {
        str(row.get("project_id")): row
        for row in project_progress
    }

    projects = []

    for project in all_projects:
        project_id = project.get("id")
        progress = progress_map.get(str(project_id), {})

        projects.append(
            {
                "id": project_id,
                "title": project.get("title"),
                "status": progress.get("status"),
            }
        )

    activity_history = await db.activity_log.find(
        {
            "user_id": user_id,
        }
    ).sort("date", -1).limit(30).to_list(length=30)

    total_active_minutes = calculate_total_active_minutes(activity_history)
    recent_active_days = len(activity_history)

    latest_activity = activity_history[0] if activity_history else {}

    latest_inactivity_days = latest_activity.get("inactivity_days", 0)
    latest_streak = latest_activity.get("streak_days", 0)

    avg_test_score = calculate_average_test_score(test_attempts)
    avg_interview_score = calculate_average_interview_score(interviews)
    project_score = calculate_project_completion_score(projects)

    engagement_score = calculate_weighted_engagement_score(
        streak_days=latest_streak,
        total_active_minutes=total_active_minutes,
        recent_active_days=recent_active_days,
        inactivity_days=latest_inactivity_days,
    )

    readiness_score = calculate_readiness_score(
        avg_test_score=avg_test_score,
        avg_interview_score=avg_interview_score,
        project_completion_score=project_score,
        engagement_score=engagement_score,
    )

    return {
        "readiness_score": readiness_score,
        "avg_test_score": avg_test_score,
        "avg_interview_score": avg_interview_score,
        "project_score": project_score,
        "engagement_score": engagement_score,
    }


async def get_dashboard_summary(user_id: str):
    db = get_mongo_db()
    object_id = to_object_id(user_id)

    if object_id is None:
        return None

    user = await db.users.find_one({"_id": object_id})
    if not user:
        return None

    # Learning-path progress is tracked by node_id (curriculum owned by the
    # frontend). Count completed nodes so the dashboard matches the Learn page.
    completed_lessons = await db.node_progress.count_documents(
        {
            "user_id": user_id,
            "completion_status": True,
        }
    )

    # Previously this counted lesson_progress rows for the user, which is the
    # number of *touched* lessons, not the catalog total. Use the catalog.
    total_lessons = await db.lessons.count_documents({})

    completed_projects = await db.project_progress.count_documents(
        {
            "user_id": user_id,
            "status": "completed",
        }
    )

    total_projects = await db.project_progress.count_documents(
        {
            "user_id": user_id,
        }
    )

    total_tests_taken = await db.test_attempts.count_documents(
        {
            "user_id": user_id,
        }
    )

    latest_insight = await db.llm_insights.find_one(
        {"user_id": user_id},
        sort=[("generated_at", -1)],
    )

    readiness_data = await calculate_actual_readiness_score_for_user(user_id)

    latest_insight_generated_at = (
        latest_insight.get("generated_at")
        if latest_insight
        else None
    )

    # watched_lessons = lessons with any watch time recorded
    watched_lessons = await db.lesson_progress.count_documents(
        {
            "user_id": user_id,
            "watch_time": {"$gt": 0},
        }
    )

    badges_earned = await db.user_badges.count_documents(
        {
            "user_id": user_id,
        }
    )

    completion_pct = (
        round((completed_lessons / total_lessons) * 100, 1)
        if total_lessons > 0
        else 0.0
    )

    pending_lessons = total_lessons - completed_lessons

    readiness_score = readiness_data["readiness_score"]

    if readiness_score >= 80:
        readiness_level = "Top Talent"
    elif readiness_score >= 60:
        readiness_level = "Ready"
    elif readiness_score >= 40:
        readiness_level = "Rising Star"
    else:
        readiness_level = "Beginner"

    return {
        "user_id": str(user["_id"]),
        "level": user.get("level", 1),
        "xp": user.get("xp", 0),
        "streak_days": user.get("streak_days", 0),
        "readiness_score": readiness_score,
        "readiness_level": readiness_level,
        "completed_lessons": completed_lessons,
        "total_lessons": total_lessons,
        "completion_pct": completion_pct,
        "watched_lessons": watched_lessons,
        "pending_lessons": pending_lessons,
        "badges_earned": badges_earned,
        "completed_projects": completed_projects,
        "total_projects": total_projects,
        "total_tests_taken": total_tests_taken,
        "latest_insight_generated_at": latest_insight_generated_at,
    }


async def get_latest_readiness_score(user_id: str):
    db = get_mongo_db()
    object_id = to_object_id(user_id)

    if object_id is None:
        return None

    user = await db.users.find_one({"_id": object_id})
    if not user:
        return None

    readiness_data = await calculate_actual_readiness_score_for_user(user_id)

    return {
        "readiness_score": readiness_data["readiness_score"],
        "level": user.get("level", 1),
    }