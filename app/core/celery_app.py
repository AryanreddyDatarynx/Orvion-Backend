from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "orvion",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.tasks.recommendation_tasks",
        "app.tasks.scheduled_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "refresh-recommendations-every-6-hours": {
            "task": "schedule_recommendation_refresh_for_all_users",
            "schedule": 21600,
        },
    },
)