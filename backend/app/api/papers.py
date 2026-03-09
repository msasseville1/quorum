import logging
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, and_, or_, case, distinct, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db import get_db
from app.models.feed import UserSubscription
from app.models.lab import LabMembership, LabSubscription
from app.models.paper import Paper, UserPaperState
from app.models.user import User
from app.schemas.papers import (
    PaperResponse,
    PaperStateResponse,
    PaperStateUpdate,
    TimelineResponse,
)
from app.services.papers import (
    dismiss_all,
    get_paper,
    get_reading_list,
    get_timeline,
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
    lab_id: str | None = Query(default=None, description="Filter to papers from a specific lab's feeds"),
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
        lab_id=lab_id,
    )

    # Update last_visited_at only on first page load (no cursor = fresh visit)
    if cursor is None:
        current_user.last_visited_at = datetime.now(timezone.utc)
        await db.commit()

    # Include previous_visit in response metadata
    result["last_visited_at"] = previous_visit.isoformat() if previous_visit else None

    return TimelineResponse(**result)


@router.get("/reading-list", response_model=TimelineResponse)
async def get_reading_list_endpoint(
    cursor: str | None = Query(default=None, description="ISO datetime cursor for pagination"),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get the user's reading list — papers saved for later."""
    result = await get_reading_list(
        db,
        user_id=current_user.id,
        cursor=cursor,
        limit=limit,
    )
    return TimelineResponse(**result)


@router.get("/sidebar-counts")
async def get_sidebar_counts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return unread paper counts per feed and per lab for sidebar badges."""
    user_id = current_user.id

    # Get user's subscribed feed IDs
    user_feed_ids = select(UserSubscription.feed_id).where(
        UserSubscription.user_id == user_id
    )

    # Count unread papers per feed (papers with no state, or state where not read/dismissed/saved)
    feed_counts_q = (
        select(
            Paper.feed_id,
            func.count(Paper.id).label("unread"),
        )
        .outerjoin(
            UserPaperState,
            and_(
                UserPaperState.paper_id == Paper.id,
                UserPaperState.user_id == user_id,
            ),
        )
        .where(
            Paper.feed_id.in_(user_feed_ids),
            or_(
                UserPaperState.user_id.is_(None),  # No state row = unread
                and_(
                    UserPaperState.is_read == False,  # noqa: E712
                    UserPaperState.is_dismissed == False,  # noqa: E712
                    UserPaperState.is_in_reading_list == False,  # noqa: E712
                ),
            ),
        )
        .group_by(Paper.feed_id)
    )
    feed_result = await db.execute(feed_counts_q)
    feeds = {str(row.feed_id): row.unread for row in feed_result.all()}

    # Count unread papers per lab (through lab_subscriptions → feeds → papers)
    user_lab_ids = select(LabMembership.lab_id).where(
        LabMembership.user_id == user_id
    )
    lab_counts_q = (
        select(
            LabSubscription.lab_id,
            func.count(distinct(Paper.id)).label("unread"),
        )
        .join(Paper, Paper.feed_id == LabSubscription.feed_id)
        .outerjoin(
            UserPaperState,
            and_(
                UserPaperState.paper_id == Paper.id,
                UserPaperState.user_id == user_id,
            ),
        )
        .where(
            LabSubscription.lab_id.in_(user_lab_ids),
            or_(
                UserPaperState.user_id.is_(None),
                and_(
                    UserPaperState.is_read == False,  # noqa: E712
                    UserPaperState.is_dismissed == False,  # noqa: E712
                    UserPaperState.is_in_reading_list == False,  # noqa: E712
                ),
            ),
        )
        .group_by(LabSubscription.lab_id)
    )
    lab_result = await db.execute(lab_counts_q)
    labs = {str(row.lab_id): row.unread for row in lab_result.all()}

    # Reading list count
    rl_q = (
        select(func.count())
        .select_from(UserPaperState)
        .where(
            UserPaperState.user_id == user_id,
            UserPaperState.is_in_reading_list == True,  # noqa: E712
        )
    )
    rl_result = await db.execute(rl_q)
    reading_list_count = rl_result.scalar() or 0

    return {
        "feeds": feeds,
        "labs": labs,
        "reading_list": reading_list_count,
    }


@router.get("/streak")
async def get_reading_streak(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the user's current reading streak (consecutive days with at least one paper read)."""
    user_id = current_user.id

    # Get distinct dates (UTC) on which the user read papers, ordered descending
    days_q = (
        select(
            func.date(UserPaperState.read_at).label("read_date"),
        )
        .where(
            UserPaperState.user_id == user_id,
            UserPaperState.is_read == True,  # noqa: E712
            UserPaperState.read_at.isnot(None),
        )
        .group_by(text("1"))
        .order_by(text("1 DESC"))
        .limit(90)  # Look back at most 90 days
    )
    result = await db.execute(days_q)
    dates = [row.read_date for row in result.all()]

    if not dates:
        return {"streak": 0}

    # Check if today or yesterday is included (streak must be current)
    today = datetime.now(timezone.utc).date()
    if dates[0] != today and dates[0] != today - timedelta(days=1):
        return {"streak": 0}

    # Count consecutive days from the most recent
    streak = 1
    for i in range(1, len(dates)):
        expected = dates[i - 1] - timedelta(days=1)
        if dates[i] == expected:
            streak += 1
        else:
            break

    return {"streak": streak}


logger = logging.getLogger(__name__)


@router.get("/libkey/{doi:path}")
async def libkey_lookup(
    doi: str,
    current_user: User = Depends(get_current_user),
):
    """Proxy LibKey API to check institutional full-text availability for a DOI.

    Avoids CORS issues by routing through our backend.  Requires the user
    to have configured a ``libkey_library_id`` in their settings.
    """
    library_id = current_user.libkey_library_id
    if not library_id:
        return {"available": False, "reason": "no_library_id"}

    url = f"https://libkey.io/libraries/{library_id}/articles/doi/{doi}"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, follow_redirects=True)
            if resp.status_code != 200:
                return {"available": False, "reason": "not_found"}
            data = resp.json()
    except Exception:
        logger.warning("LibKey lookup failed for DOI %s", doi, exc_info=True)
        return {"available": False, "reason": "error"}

    full_text_url = data.get("fullTextFile") or data.get("bestIntegratorLink")
    content_location = data.get("contentLocation")

    return {
        "available": bool(full_text_url),
        "full_text_url": full_text_url,
        "content_location": content_location,
    }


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
    """Update the read/starred/dismissed/reading-list state of a paper for the current user."""
    state = await update_state(
        db,
        user_id=current_user.id,
        paper_id=paper_id,
        is_read=body.is_read,
        is_starred=body.is_starred,
        is_dismissed=body.is_dismissed,
        is_in_reading_list=body.is_in_reading_list,
    )
    return PaperStateResponse(
        paper_id=str(state.paper_id),
        is_read=state.is_read,
        is_starred=state.is_starred,
        is_dismissed=state.is_dismissed,
        is_in_reading_list=state.is_in_reading_list,
    )


@router.post("/dismiss-all")
async def dismiss_all_papers(
    source_type: str | None = Query(default=None, description="Filter: rss, recommendation, pdf_upload"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Dismiss all unread papers, optionally scoped to a source type.

    Dismissed papers are hidden from the feed but NOT counted as "read"
    in lab social proof.
    """
    count = await dismiss_all(
        db,
        user_id=current_user.id,
        source_type=source_type,
    )
    return {"dismissed": count}
