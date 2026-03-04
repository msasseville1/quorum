from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db import get_db
from app.models.user import User
from app.schemas.feeds import (
    FeedCreate,
    FeedListResponse,
    FeedResponse,
    PaginatedPapersResponse,
)
from app.services.feeds import (
    list_feed_papers,
    list_user_feeds,
    subscribe,
    unsubscribe,
)

router = APIRouter(prefix="/api/feeds", tags=["feeds"])


@router.get("", response_model=FeedListResponse)
async def get_feeds(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all feeds the current user is subscribed to."""
    feeds = await list_user_feeds(db, current_user.id)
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
