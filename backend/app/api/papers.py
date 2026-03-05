from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db import get_db
from app.models.user import User
from app.schemas.papers import (
    PaperResponse,
    PaperStateResponse,
    PaperStateUpdate,
    TimelineResponse,
)
from app.services.papers import (
    get_paper,
    get_timeline,
    mark_all_read,
    update_state,
)

router = APIRouter(prefix="/api/papers", tags=["papers"])


@router.get("/timeline", response_model=TimelineResponse)
async def get_paper_timeline(
    cursor: str | None = Query(default=None, description="ISO datetime cursor for pagination"),
    limit: int = Query(default=20, ge=1, le=100),
    source_type: str | None = Query(default=None, description="Filter: rss, recommendation, pdf_upload"),
    is_read: bool | None = Query(default=None, description="Filter by read state"),
    is_starred: bool | None = Query(default=None, description="Filter by starred state"),
    exclude_home_hidden: bool = Query(default=False, description="Exclude feeds marked as hidden from home"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get the unified timeline mixing RSS papers, lab recommendations, and PDF uploads."""
    # Capture the user's previous last_visited_at before updating
    previous_visit = current_user.last_visited_at

    result = await get_timeline(
        db,
        user_id=current_user.id,
        cursor=cursor,
        limit=limit,
        source_type=source_type,
        is_read=is_read,
        is_starred=is_starred,
        exclude_home_hidden=exclude_home_hidden,
    )

    # Update last_visited_at only on first page load (no cursor = fresh visit)
    if cursor is None:
        current_user.last_visited_at = datetime.now(timezone.utc)
        await db.commit()

    # Include previous_visit in response metadata
    result["last_visited_at"] = previous_visit.isoformat() if previous_visit else None

    return TimelineResponse(**result)


@router.get("/{paper_id}", response_model=PaperResponse)
async def get_paper_detail(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a single paper by ID."""
    paper = await get_paper(db, paper_id)
    return paper


@router.patch("/{paper_id}/state", response_model=PaperStateResponse)
async def update_paper_state(
    paper_id: str,
    body: PaperStateUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update the read/starred state of a paper for the current user."""
    state = await update_state(
        db,
        user_id=current_user.id,
        paper_id=paper_id,
        is_read=body.is_read,
        is_starred=body.is_starred,
    )
    return PaperStateResponse(
        paper_id=str(state.paper_id),
        is_read=state.is_read,
        is_starred=state.is_starred,
    )


@router.post("/mark-all-read")
async def mark_all_papers_read(
    source_type: str | None = Query(default=None, description="Filter: rss, recommendation, pdf_upload"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mark all papers as read, optionally scoped to a source type."""
    count = await mark_all_read(
        db,
        user_id=current_user.id,
        source_type=source_type,
    )
    return {"marked_read": count}
