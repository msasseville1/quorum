from celery import Celery
from app.config import settings

celery_app = Celery("scholarfeed", broker=settings.redis_url)
celery_app.conf.update(
    result_backend=settings.redis_url,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "poll-feeds": {
            "task": "app.tasks.feed_poller.poll_all_feeds",
            "schedule": settings.feed_poll_interval_minutes * 60,
        },
    },
)
celery_app.autodiscover_tasks(["app.tasks"])
