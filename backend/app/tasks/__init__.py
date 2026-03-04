from app.tasks.celery_app import celery_app
import app.tasks.feed_poller  # noqa: F401 – register polling tasks
import app.tasks.pdf_processor  # noqa: F401 – register PDF tasks

__all__ = ["celery_app"]
