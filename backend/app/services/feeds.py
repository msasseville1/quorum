import logging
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
from app.utils.feed_discovery import (
    discover_feed_urls,
    discover_publisher_feeds,
    guess_feed_urls,
    looks_like_html,
    normalise_preprint_url,
)
from app.utils.feed_parser import parse_feed_entries

logger = logging.getLogger(__name__)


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


async def _fetch_url(client: httpx.AsyncClient, url: str) -> httpx.Response:
    """Fetch a URL with appropriate headers for feed discovery."""
    headers = {
        "User-Agent": "Quorum/1.0 (Research Feed Reader; +https://github.com/quorum)",
        "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, text/html, */*",
    }
    response = await client.get(url, follow_redirects=True, headers=headers)
    response.raise_for_status()
    return response


def _try_parse_feed(content: str) -> feedparser.FeedParserDict | None:
    """Try to parse content as RSS/Atom. Returns parsed result or None."""
    parsed = feedparser.parse(content)
    if parsed.bozo and not parsed.entries:
        return None
    return parsed


async def _discover_and_parse_feed(
    client: httpx.AsyncClient, html_content: str, page_url: str
) -> tuple[str, feedparser.FeedParserDict, bytes] | None:
    """Try to discover a feed from an HTML page.

    1. Parse HTML for <link rel="alternate" type="application/rss+xml"> tags
    2. Fall back to guessing common feed URL patterns

    Returns (feed_url, parsed_feed, raw_content) or None.
    """
    # Strategy 1: RSS autodiscovery via <link> tags
    discovered_urls = discover_feed_urls(html_content, page_url)
    for feed_url in discovered_urls:
        try:
            resp = await _fetch_url(client, feed_url)
            parsed = _try_parse_feed(resp.text)
            if parsed:
                logger.info("Autodiscovered feed at %s from %s", feed_url, page_url)
                return feed_url, parsed, resp.content
        except httpx.HTTPError:
            continue

    # Strategy 2: Publisher-specific patterns (Springer, BMC, etc.)
    publisher_urls = discover_publisher_feeds(html_content, page_url)
    for feed_url in publisher_urls:
        try:
            resp = await _fetch_url(client, feed_url)
            parsed = _try_parse_feed(resp.text)
            if parsed:
                logger.info("Publisher-specific feed at %s from %s", feed_url, page_url)
                return feed_url, parsed, resp.content
        except httpx.HTTPError:
            continue

    # Strategy 3: Try common feed URL patterns
    for feed_url in guess_feed_urls(page_url):
        try:
            resp = await _fetch_url(client, feed_url)
            parsed = _try_parse_feed(resp.text)
            if parsed:
                logger.info("Guessed feed at %s from %s", feed_url, page_url)
                return feed_url, parsed, resp.content
        except httpx.HTTPError:
            continue

    return None


async def subscribe(db: AsyncSession, user_id: uuid.UUID, url: str) -> Feed:
    """Subscribe a user to an RSS/Atom feed by URL.

    Supports three input types:
    - Direct feed URL (RSS/Atom) — parsed directly
    - Journal homepage URL — autodiscovers feed via <link> tags
    - Any webpage URL — tries common feed path patterns as fallback

    If the feed already exists in the database, reuse it.
    If the user is already subscribed, raise a 409 conflict.
    """
    # Normalise known preprint server URLs before doing anything else.
    # e.g. arxiv.org/list/cs.AI/recent → rss.arxiv.org/rss/cs.AI
    normalised = normalise_preprint_url(url)
    if normalised:
        logger.info("Normalised preprint URL %s → %s", url, normalised)
        url = normalised

    # Check if the feed already exists (by the user-provided URL)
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
        # Fetch the URL
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await _fetch_url(client, url)

                # Try parsing directly as a feed
                parsed = _try_parse_feed(response.text)
                feed_url = url
                feed_content = response.content

                # If not a feed, try autodiscovery from HTML
                if parsed is None and looks_like_html(response.text):
                    discovery = await _discover_and_parse_feed(
                        client, response.text, str(response.url)
                    )
                    if discovery:
                        feed_url, parsed, feed_content = discovery

                        # Check if discovered feed URL already exists in DB
                        existing = await db.execute(
                            select(Feed).where(Feed.url == feed_url)
                        )
                        existing_feed = existing.scalar_one_or_none()
                        if existing_feed:
                            # Feed exists — just subscribe the user
                            sub_check = await db.execute(
                                select(UserSubscription).where(
                                    UserSubscription.user_id == user_id,
                                    UserSubscription.feed_id == existing_feed.id,
                                )
                            )
                            if sub_check.scalar_one_or_none():
                                raise HTTPException(
                                    status_code=status.HTTP_409_CONFLICT,
                                    detail="Already subscribed to this feed",
                                )
                            subscription = UserSubscription(
                                user_id=user_id, feed_id=existing_feed.id
                            )
                            db.add(subscription)
                            await db.commit()
                            await db.refresh(existing_feed)
                            return existing_feed

        except HTTPException:
            raise
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Failed to fetch feed: {exc}",
            )

        if parsed is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Could not find an RSS/Atom feed at this URL. "
                    "Try pasting the direct feed URL, or the journal's main page."
                ),
            )

        # Determine feed type
        feed_version = getattr(parsed, "version", "") or ""
        if "atom" in feed_version.lower():
            feed_type = "atom"
        else:
            feed_type = "rss"

        title = parsed.feed.get("title", feed_url)
        description = parsed.feed.get("subtitle") or parsed.feed.get("description")

        feed = Feed(
            url=feed_url,
            title=title,
            description=description,
            feed_type=feed_type,
        )
        db.add(feed)
        await db.flush()

        # Create papers from the already-fetched content
        await create_papers_from_content(db, feed, feed_content)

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
