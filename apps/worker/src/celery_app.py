import os

from celery import Celery

broker_url = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/1")
result_backend = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/2")

celery_app = Celery(
    "replypilot_worker",
    broker=broker_url,
    backend=result_backend,
    include=[
        "src.tasks.sync",
        "src.tasks.publish",
        "src.tasks.ingestion_tasks",
        "src.tasks.publishing_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "poll-gbp-reviews-every-15-mins": {
            "task": "src.tasks.sync.poll_all_active_locations",
            "schedule": 900.0,  # 15 minutes
        },
        "process-scheduled-replies-every-minute": {
            "task": "src.tasks.publish.publish_scheduled_replies",
            "schedule": 60.0,   # 1 minute
        },
    },
)
