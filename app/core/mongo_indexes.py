async def create_indexes(db):
    await db.users.create_index(
        [("email", 1)],
        unique=True,
    )

    await db.lesson_progress.create_index(
        [("user_id", 1), ("lesson_id", 1)],
        unique=True,
    )

    await db.lesson_progress.create_index(
        [("completion_status", 1)],
    )

    await db.test_attempts.create_index(
        [("user_id", 1), ("test_id", 1)],
        unique=True,
    )

    await db.test_attempts.create_index(
        [("user_id", 1)],
    )

    await db.activity_log.create_index(
        [("user_id", 1), ("date", -1)],
    )

    await db.notifications.create_index(
        [("user_id", 1), ("is_read", 1)],
    )

    await db.notifications.create_index(
        [("user_id", 1), ("created_at", -1)],
    )

    await db.notifications.create_index(
        [("created_at", -1)],
    )

    await db.interviews.create_index(
        [("user_id", 1)],
    )

    await db.interviews.create_index(
        [("user_id", 1), ("created_at", -1)],
    )

    await db.interviews.create_index(
        [("created_at", -1)],
    )

    await db.project_progress.create_index(
        [("user_id", 1), ("project_id", 1)],
    )

    await db.project_progress.create_index(
        [("status", 1)],
    )

    await db.llm_insights.create_index(
        [("user_id", 1)],
    )

    await db.user_badges.create_index(
        [("user_id", 1), ("badge_id", 1)],
    )

    await db.project_submissions.create_index(
        [
            ("user_id", 1),
            ("project_id", 1),
        ],
        unique=True,
    )

    await db.project_submissions.create_index(
        [("created_at", -1)],
    )