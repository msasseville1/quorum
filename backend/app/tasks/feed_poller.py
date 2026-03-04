from datetime import datetime, timezone

import httpx
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session

from app.config import settings
from app.models.feed import Feed
from app.models.paper import Paper
from app.tasks.celery_app import celery_app
from app.utils.feed_parser import parse_feed_entries

# Sync database URL for Celery tasks
sync_db_url = settings.database_url.replace("+asyncpg", "+psycopg2")


@celery_app.task(name="app.tasks.feed_poller.poll_all_feeds", bind=True, max_retries=3)
def poll_all_feeds(self):
    """Poll all feeds that are due for polling."""
    engine = create_engine(sync_db_url)
    with Session(engine) as db:
        now = datetime.now(timezone.utc)
        # Get feeds that haven't been polled recently.
        # Use PostgreSQL interval arithmetic so each feed's own poll_interval
        # column is honoured.
        feeds = (
            db.execute(
                select(Feed).where(
                    (Feed.last_polled_at.is_(None))
                    | (
                        Feed.last_polled_at
                        < now - func.make_interval(0, 0, 0, 0, 0, Feed.poll_interval, 0)
                    )
                )
            )
            .scalars()
            .all()
        )

        for feed in feeds:
            try:
                _poll_single_feed(db, feed)
                feed.last_polled_at = now
                feed.error_count = 0
            except Exception:
                feed.error_count += 1
        db.commit()
    engine.dispose()


def _poll_single_feed(db: Session, feed: Feed):
    """Fetch and parse a single feed, creating new Paper records."""
    with httpx.Client(timeout=30.0, follow_redirects=True) as client:
        response = client.get(feed.url)
        response.raise_for_status()

    entries = parse_feed_entries(response.content)
    for entry in entries:
        # Deduplicate by DOI or URL
        existing = None
        if entry.get("doi"):
            existing = db.execute(
                select(Paper).where(Paper.doi == entry["doi"])
            ).scalar_one_or_none()
        if not existing and entry.get("url"):
            existing = db.execute(
                select(Paper).where(Paper.url == entry["url"], Paper.feed_id == feed.id)
            ).scalar_one_or_none()

        if not existing:
            paper = Paper(
                feed_id=feed.id,
                title=entry["title"],
                authors=entry["authors"],
                abstract=entry["abstract"],
                doi=entry["doi"],
                url=entry["url"],
                published_at=entry["published_at"],
                raw_metadata=entry["raw_metadata"],
            )
            db.add(paper)
