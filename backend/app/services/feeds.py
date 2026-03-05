import uuid
from datetime import datetime, timezone

import feedparser
import httpx
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.feed import Feed, UserSubscription
from app.models.paper import Paper, UserPaperState
from app.utils.feed_parser import parse_feed_entries


async def create_papers_from_content(
    db: AsyncSession, feed: Feed, content: str | bytes,
) -> None:
    """Parse feed content and create Paper records for new entries.

    Deduplicates by DOI globally and by URL per-feed, matching the logic
    in the Celery feed poller.  Also marks the feed as polled so the
    poller doesn't immediately re-fetch.
    """
    entries = parse_feed_entries(content)
    for entry in entries:
        existing = None
        if entry.get("doi"):
            result = await db.execute(
                select(Paper).where(Paper.doi == entry["doi"])
            )
            existing = result.scalar_one_or_none()
        if not existing and entry.get("url"):
            result = await db.execute(
                select(Paper).where(
                    Paper.url == entry["url"], Paper.feed_id == feed.id
                )
            )
            existing = result.scalar_one_or_none()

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

    feed.last_polled_at = datetime.now(timezone.utc)


async def subscribe(db: AsyncSession, user_id: uuid.UUID, url: str) -> Feed:
    """Subscribe a user to an RSS/Atom feed by URL.

    If the feed already exists in the database, reuse it.
    If the user is already subscribed, raise a 409 conflict.
    Otherwise, fetch and parse the feed, create the Feed record if needed,
    and create a UserSubscription linking the user to the feed.
    """
    # Check if the feed already exists
    result = await db.execute(select(Feed).where(Feed.url == url))
    feed = result.scalar_one_or_none()

    if feed:
        # Check if user is already subscribed
        sub_result = await db.execute(
            select(UserSubscription).where(
                UserSubscription.user_id == user_id,
                UserSubscription.feed_id == feed.id,
            )
        )
        if sub_result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Already subscribed to this feed",
            )
    else:
        # Fetch and parse the feed
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(url, follow_redirects=True)
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Failed to fetch feed: {exc}",
            )

        parsed = feedparser.parse(response.text)

        if parsed.bozo and not parsed.entries:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="URL does not point to a valid RSS/Atom feed",
            )

        # Determine feed type
        feed_version = getattr(parsed, "version", "") or ""
        if "atom" in feed_version.lower():
            feed_type = "atom"
        else:
            feed_type = "rss"

        title = parsed.feed.get("title", url)
        description = parsed.feed.get("subtitle") or parsed.feed.get("description")

        feed = Feed(
            url=url,
            title=title,
            description=description,
            feed_type=feed_type,
        )
        db.add(feed)
        await db.flush()

        # Create papers from the already-fetched content
        await create_papers_from_content(db, feed, response.content)

    # Create subscription
    subscription = UserSubscription(user_id=user_id, feed_id=feed.id)
    db.add(subscription)
    await db.commit()
    await db.refresh(feed)
    return feed


async def list_user_feeds(
    db: AsyncSession, user_id: uuid.UUID
) -> list[tuple[Feed, UserSubscription]]:
    """Return all feeds the user is subscribed to, with subscription data."""
    result = await db.execute(
        select(Feed, UserSubscription)
        .join(UserSubscription, UserSubscription.feed_id == Feed.id)
        .where(UserSubscription.user_id == user_id)
        .order_by(Feed.title)
    )
    return list(result.all())


async def get_feed(
    db: AsyncSession, user_id: uuid.UUID, feed_id: uuid.UUID
) -> tuple[Feed, UserSubscription]:
    """Return a single feed and its subscription, verifying the user is subscribed."""
    sub_result = await db.execute(
        select(UserSubscription).where(
            UserSubscription.user_id == user_id,
            UserSubscription.feed_id == feed_id,
        )
    )
    subscription = sub_result.scalar_one_or_none()
    if not subscription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feed not found or not subscribed",
        )

    result = await db.execute(select(Feed).where(Feed.id == feed_id))
    feed = result.scalar_one_or_none()
    if not feed:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feed not found",
        )
    return feed, subscription


async def update_feed(
    db: AsyncSession,
    user_id: uuid.UUID,
    feed_id: uuid.UUID,
    updates: dict,
) -> tuple[Feed, UserSubscription]:
    """Update a feed's mutable fields, verifying the user is subscribed.

    Feed-level fields: title, url, poll_interval.
    Subscription-level fields: exclude_from_home.
    If url changes, checks for uniqueness against existing feeds.
    """
    # Verify subscription
    sub_result = await db.execute(
        select(UserSubscription).where(
            UserSubscription.user_id == user_id,
            UserSubscription.feed_id == feed_id,
        )
    )
    subscription = sub_result.scalar_one_or_none()
    if not subscription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feed not found or not subscribed",
        )

    # Load the feed
    result = await db.execute(select(Feed).where(Feed.id == feed_id))
    feed = result.scalar_one_or_none()
    if not feed:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feed not found",
        )

    feed_fields = {"title", "url", "poll_interval"}
    subscription_fields = {"exclude_from_home"}

    for field, value in updates.items():
        if value is None:
            continue

        if field in subscription_fields:
            setattr(subscription, field, value)
        elif field in feed_fields:
            # If the URL is changing, check for conflicts
            if field == "url" and value != feed.url:
                existing = await db.execute(select(Feed).where(Feed.url == value))
                if existing.scalar_one_or_none():
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="A feed with this URL already exists",
                    )
            setattr(feed, field, value)

    await db.commit()
    await db.refresh(feed)
    await db.refresh(subscription)
    return feed, subscription


async def unsubscribe(db: AsyncSession, user_id: uuid.UUID, feed_id: uuid.UUID) -> None:
    """Remove a user's subscription to a feed.

    The Feed record itself is not deleted (other users may be subscribed).
    """
    result = await db.execute(
        select(UserSubscription).where(
            UserSubscription.user_id == user_id,
            UserSubscription.feed_id == feed_id,
        )
    )
    subscription = result.scalar_one_or_none()
    if not subscription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subscription not found",
        )

    await db.delete(subscription)
    await db.commit()


async def list_feed_papers(
    db: AsyncSession,
    user_id: uuid.UUID,
    feed_id: uuid.UUID,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    """Return paginated papers for a feed, with the user's read/starred state.

    Returns a tuple of (papers_list, total_count).
    """
    # Verify the user is subscribed to this feed
    sub_result = await db.execute(
        select(UserSubscription).where(
            UserSubscription.user_id == user_id,
            UserSubscription.feed_id == feed_id,
        )
    )
    if not sub_result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feed not found or not subscribed",
        )

    # Count total papers
    count_result = await db.execute(
        select(func.count()).select_from(Paper).where(Paper.feed_id == feed_id)
    )
    total = count_result.scalar_one()

    # Query papers with user state (left join)
    ups = aliased(UserPaperState)
    offset = (page - 1) * page_size

    result = await db.execute(
        select(Paper, ups.is_read, ups.is_starred)
        .outerjoin(
            ups,
            (ups.paper_id == Paper.id) & (ups.user_id == user_id),
        )
        .where(Paper.feed_id == feed_id)
        .order_by(Paper.published_at.desc().nullslast())
        .offset(offset)
        .limit(page_size)
    )

    papers = []
    for row in result.all():
        paper = row[0]
        is_read = row[1] if row[1] is not None else False
        is_starred = row[2] if row[2] is not None else False
        papers.append(
            {
                "id": str(paper.id),
                "title": paper.title,
                "authors": paper.authors,
                "abstract": paper.abstract,
                "doi": paper.doi,
                "url": paper.url,
                "published_at": paper.published_at,
                "is_read": is_read,
                "is_starred": is_starred,
            }
        )

    return papers, total
