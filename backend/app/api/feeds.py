from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import Response as RawResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db import get_db
from app.models.feed import Feed, UserSubscription
from app.models.user import User
from app.schemas.feeds import (
    FeedCreate,
    FeedListResponse,
    FeedResponse,
    FeedUpdate,
    PaginatedPapersResponse,
)
from app.services.feeds import (
    get_feed,
    list_feed_papers,
    list_user_feeds,
    subscribe,
    unsubscribe,
    update_feed,
)
from app.services.opml import generate_opml, parse_opml

router = APIRouter(prefix="/api/feeds", tags=["feeds"])


def _build_feed_response(feed: Feed, subscription: UserSubscription) -> FeedResponse:
    """Build a FeedResponse from a Feed and its UserSubscription."""
    response = FeedResponse.model_validate(feed)
    response.exclude_from_home = subscription.exclude_from_home
    return response


@router.get("", response_model=FeedListResponse)
async def get_feeds(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all feeds the current user is subscribed to."""
    feed_pairs = await list_user_feeds(db, current_user.id)
    feeds = [_build_feed_response(feed, sub) for feed, sub in feed_pairs]
    return FeedListResponse(feeds=feeds)


@router.post("", response_model=FeedResponse, status_code=status.HTTP_201_CREATED)
async def create_feed(
    body: FeedCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Subscribe the current user to an RSS/Atom feed by URL."""
    feed = await subscribe(db, current_user.id, body.url)
    return feed


@router.post("/import-opml")
async def import_opml(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Import feeds from an OPML file."""
    content = await file.read()
    try:
        entries = parse_opml(content)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid OPML file")

    imported = 0
    skipped = 0
    failed = 0

    for entry in entries:
        try:
            await subscribe(db, current_user.id, entry["xml_url"])
            imported += 1
        except HTTPException as e:
            if e.status_code == 409:
                skipped += 1
            else:
                failed += 1
        except Exception:
            failed += 1

    return {"imported": imported, "skipped": skipped, "failed": failed, "total": len(entries)}


@router.get("/export-opml")
async def export_opml(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Export user's feed subscriptions as OPML."""
    feed_pairs = await list_user_feeds(db, current_user.id)
    feed_dicts = [
        {"title": feed.title, "url": feed.url, "description": feed.description}
        for feed, _sub in feed_pairs
    ]
    xml = generate_opml(feed_dicts)
    return RawResponse(
        content=xml,
        media_type="application/xml",
        headers={"Content-Disposition": "attachment; filename=scholarfeed-subscriptions.opml"},
    )


@router.get("/{feed_id}", response_model=FeedResponse)
async def get_feed_endpoint(
    feed_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a single feed by ID."""
    feed, subscription = await get_feed(db, current_user.id, feed_id)
    return _build_feed_response(feed, subscription)


@router.patch("/{feed_id}", response_model=FeedResponse)
async def update_feed_endpoint(
    feed_id: str,
    body: FeedUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update feed settings."""
    feed, subscription = await update_feed(
        db, current_user.id, feed_id, body.model_dump(exclude_unset=True)
    )
    return _build_feed_response(feed, subscription)


@router.delete("/{feed_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_feed(
    feed_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Unsubscribe the current user from a feed."""
    await unsubscribe(db, current_user.id, feed_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{feed_id}/papers", response_model=PaginatedPapersResponse)
async def get_feed_papers(
    feed_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List papers in a feed, paginated, with the user's read/starred state."""
    papers, total = await list_feed_papers(db, current_user.id, feed_id, page, page_size)
    return PaginatedPapersResponse(
        papers=papers,
        total=total,
        page=page,
        page_size=page_size,
    )
