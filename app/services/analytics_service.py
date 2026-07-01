from statistics import mean


READINESS_WEIGHTS = {
    "tests": 0.30,
    "interviews": 0.30,
    "projects": 0.20,
    "engagement": 0.20,
}

XP_RULES = {
    "lesson_completed": 10,
    "test_passed": 25,
    "interview_synced": 50,
    "project_completed": 100,
}


def calculate_average_test_score(test_attempts: list[dict]) -> float:
    if not test_attempts:
        return 0.0

    scores = [attempt.get("score", 0) for attempt in test_attempts]
    return round(mean(scores), 2)


def calculate_average_interview_score(interviews: list[dict]) -> float:
    if not interviews:
        return 0.0

    combined_scores = []

    for interview in interviews:
        technical = interview.get("technical_score", 0)
        communication = interview.get("communication_score", 0)
        combined_scores.append((technical + communication) / 2)

    return round(mean(combined_scores), 2)


def calculate_project_completion_score(projects: list[dict]) -> float:
    if not projects:
        return 0.0

    completed = sum(1 for project in projects if project.get("status") == "completed")
    return round((completed / len(projects)) * 100, 2)


def calculate_total_active_minutes(activity_history: list[dict]) -> int:
    return sum(activity.get("active_time_mins", 0) for activity in activity_history)


def calculate_readiness_score(
    avg_test_score: float,
    avg_interview_score: float,
    project_completion_score: float,
    engagement_score: float,
) -> float:
    readiness = (
        avg_test_score * READINESS_WEIGHTS["tests"]
        + avg_interview_score * READINESS_WEIGHTS["interviews"]
        + project_completion_score * READINESS_WEIGHTS["projects"]
        + engagement_score * READINESS_WEIGHTS["engagement"]
    )

    return round(readiness, 2)


def determine_readiness_level(score: float) -> str:
    if score >= 85:
        return "Advanced"
    if score >= 70:
        return "Intermediate"
    if score >= 50:
        return "Beginner"
    return "Starter"


def detect_weak_areas(test_attempts: list[dict]) -> list[dict]:
    topic_scores = {}

    for attempt in test_attempts:
        breakdown = attempt.get("topic_breakdown", {})

        if not isinstance(breakdown, dict):
            continue

        for topic, score in breakdown.items():
            topic_scores.setdefault(topic, []).append(score)

    weak_areas = []

    for topic, scores in topic_scores.items():
        if len(scores) >= 2 and mean(scores) < 60:
            weak_areas.append(
                {
                    "topic": topic,
                    "average_score": round(mean(scores), 2),
                    "attempts": len(scores),
                }
            )

    return weak_areas


def detect_strengths(test_attempts: list[dict]) -> list[dict]:
    topic_scores = {}

    for attempt in test_attempts:
        breakdown = attempt.get("topic_breakdown", {})

        if not isinstance(breakdown, dict):
            continue

        for topic, score in breakdown.items():
            topic_scores.setdefault(topic, []).append(score)

    strengths = []

    for topic, scores in topic_scores.items():
        if len(scores) >= 2 and mean(scores) >= 80:
            strengths.append(
                {
                    "topic": topic,
                    "average_score": round(mean(scores), 2),
                    "attempts": len(scores),
                }
            )

    return strengths


def analyze_topic_trends(test_attempts: list[dict]) -> list[dict]:
    topic_history = {}

    for attempt in test_attempts:
        breakdown = attempt.get("topic_breakdown", {})

        if not isinstance(breakdown, dict):
            continue

        for topic, score in breakdown.items():
            topic_history.setdefault(topic, []).append(score)

    trends = []

    for topic, scores in topic_history.items():
        if len(scores) < 2:
            continue

        first_score = scores[0]
        latest_score = scores[-1]
        improvement = latest_score - first_score

        trend = "stable"

        if improvement >= 10:
            trend = "improving"
        elif improvement <= -10:
            trend = "declining"

        trends.append(
            {
                "topic": topic,
                "scores": scores,
                "improvement": improvement,
                "trend": trend,
            }
        )

    return trends


def calculate_weighted_engagement_score(
    streak_days: int,
    total_active_minutes: int,
    recent_active_days: int,
    inactivity_days: int,
) -> float:
    streak_component = min(streak_days * 1.5, 30)
    activity_component = min(total_active_minutes / 15, 40)
    consistency_component = min(recent_active_days * 3, 20)
    inactivity_penalty = min(inactivity_days * 5, 25)

    score = (
        streak_component
        + activity_component
        + consistency_component
        - inactivity_penalty
    )

    return round(max(score, 0), 2)


def calculate_predictive_readiness(
    current_readiness: float,
    topic_trends: list[dict],
    engagement_score: float,
) -> float:
    trend_bonus = 0

    for trend in topic_trends:
        if trend.get("trend") == "improving":
            trend_bonus += 2
        elif trend.get("trend") == "declining":
            trend_bonus -= 3

    engagement_bonus = engagement_score * 0.10
    predicted_score = current_readiness + trend_bonus + engagement_bonus

    return round(min(max(predicted_score, 0), 100), 2)


def check_level_unlock(
    completed_lessons: int,
    required_lessons: int,
    average_test_score: float,
    minimum_required_score: float = 60,
) -> bool:
    return (
        completed_lessons >= required_lessons
        and average_test_score >= minimum_required_score
    )


def check_advanced_level_unlock(
    completed_lessons: int,
    required_lessons: int,
    average_test_score: float,
    project_completion_score: float,
    engagement_score: float,
) -> bool:
    return (
        completed_lessons >= required_lessons
        and average_test_score >= 60
        and project_completion_score >= 50
        and engagement_score >= 40
    )


def determine_next_actions(
    weak_areas: list[dict],
    readiness_level: str,
) -> list[str]:
    actions = []

    for weak in weak_areas[:3]:
        actions.append(f"Revise {weak['topic']} concepts and retake assessments.")

    if readiness_level == "Starter":
        actions.append("Complete beginner learning path lessons.")
    elif readiness_level == "Beginner":
        actions.append("Practice intermediate backend and SQL problems.")
    elif readiness_level == "Intermediate":
        actions.append("Focus on advanced system design and architecture.")
    elif readiness_level == "Advanced":
        actions.append("Attempt mock leadership and scalability interviews.")

    return actions


def calculate_confidence_score(
    total_tests: int,
    total_interviews: int,
    total_projects: int,
) -> float:
    confidence = (
        min(total_tests * 5, 40)
        + min(total_interviews * 10, 30)
        + min(total_projects * 15, 30)
    )

    return round(min(confidence, 100), 2)


def build_recommendation_context(
    readiness_score: float,
    readiness_level: str,
    weak_areas: list[dict],
    strengths: list[dict],
    topic_trends: list[dict],
    engagement_score: float,
    predictive_readiness: float,
    next_actions: list[str],
) -> dict:
    return {
        "readiness": {
            "score": readiness_score,
            "level": readiness_level,
            "predicted_score": predictive_readiness,
        },
        "engagement": {
            "score": engagement_score,
        },
        "weak_areas": weak_areas,
        "strengths": strengths,
        "topic_trends": topic_trends,
        "next_actions": next_actions,
    }