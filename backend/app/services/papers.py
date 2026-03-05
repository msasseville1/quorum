import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.feed import Feed, UserSubscription
from app.models.lab import (
    Lab,
    LabMembership,
    LabRecommendation,
    LabSubscription,
    PdfUpload,
)
from app.models.paper import Paper, UserPaperState
from app.models.user import User


async def get_paper(db: AsyncSession, paper_id: uuid.UUID) -> Paper:
    """Get a single paper by ID, raise 404 if not found."""
    result = await db.execute(select(Paper).where(Paper.id == paper_id))
    paper = result.scalar_one_or_none()
    if not paper:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Paper not found",
        )
    return paper


async def update_state(
    db: AsyncSession,
    user_id: uuid.UUID,
    paper_id: uuid.UUID,
    is_read: bool | None = None,
    is_starred: bool | None = None,
) -> UserPaperState:
    """Upsert UserPaperState (create if doesn't exist, update if does).

    If is_read is set to True, also set read_at to now.
    """
    # Verify the paper exists
    paper_result = await db.execute(select(Paper).where(Paper.id == paper_id))
    if not paper_result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Paper not found",
        )

    # Look up existing state
    result = await db.execute(
        select(UserPaperState).where(
            UserPaperState.user_id == user_id,
            UserPaperState.paper_id == paper_id,
        )
    )
    state = result.scalar_one_or_none()

    if state is None:
        # Create new state
        state = UserPaperState(
            user_id=user_id,
            paper_id=paper_id,
            is_read=is_read if is_read is not None else False,
            is_starred=is_starred if is_starred is not None else False,
        )
        if is_read:
            state.read_at = datetime.now(timezone.utc)
        db.add(state)
    else:
        # Update existing state
        if is_read is not None:
            state.is_read = is_read
            if is_read:
                state.read_at = datetime.now(timezone.utc)
            else:
                state.read_at = None
        if is_starred is not None:
            state.is_starred = is_starred

    await db.commit()
    await db.refresh(state)
    return state


async def _get_user_lab_ids(db: AsyncSession, user_id: uuid.UUID) -> list[uuid.UUID]:
    """Return the list of lab IDs the user belongs to."""
    result = await db.execute(
        select(LabMembership.lab_id).where(LabMembership.user_id == user_id)
    )
    return list(result.scalars().all())


async def _query_rss_items(
    db: AsyncSession,
    user_id: uuid.UUID,
    lab_ids: list[uuid.UUID],
    cursor: datetime | None,
    limit: int,
    exclude_home_hidden: bool = False,
) -> list[dict]:
    """Query RSS papers from user's personal subscriptions AND lab subscriptions."""
    # Get feed IDs from personal subscriptions
    personal_feeds_q = select(UserSubscription.feed_id).where(
        UserSubscription.user_id == user_id
    )

    # Get feed IDs from lab subscriptions
    if lab_ids:
        lab_feeds_q = select(LabSubscription.feed_id).where(
            LabSubscription.lab_id.in_(lab_ids)
        )
        # Union of personal and lab feed IDs
        all_feed_ids_q = personal_feeds_q.union(lab_feeds_q)
    else:
        all_feed_ids_q = personal_feeds_q

    ups = aliased(UserPaperState)

    query = (
        select(Paper, Feed.title.label("feed_title"), ups.is_read, ups.is_starred)
        .join(Feed, Feed.id == Paper.feed_id)
        .outerjoin(
            ups,
            and_(ups.paper_id == Paper.id, ups.user_id == user_id),
        )
        .where(Paper.feed_id.in_(all_feed_ids_q))
        .where(Paper.published_at.is_not(None))
    )

    # Exclude feeds the user has marked as hidden from home
    if exclude_home_hidden:
        hidden_feeds = select(UserSubscription.feed_id).where(
            UserSubscription.user_id == user_id,
            UserSubscription.exclude_from_home == True,  # noqa: E712
        )
        query = query.where(Paper.feed_id.notin_(hidden_feeds))

    if cursor:
        query = query.where(Paper.published_at < cursor)

    query = query.order_by(Paper.published_at.desc()).limit(limit)
    result = await db.execute(query)

    items = []
    for row in result.all():
        paper = row[0]
        feed_title = row[1]
        is_read = row[2] if row[2] is not None else False
        is_starred = row[3] if row[3] is not None else False
        items.append(
            {
                "id": str(paper.id),
                "title": paper.title,
                "authors": paper.authors,
                "abstract": paper.abstract,
                "doi": paper.doi,
                "url": paper.url,
                "published_at": paper.published_at,
                "source_type": "rss",
                "source_name": feed_title,
                "is_read": is_read,
                "is_starred": is_starred,
                "recommended_by": None,
                "recommendation_note": None,
                "pdf_id": None,
                "timestamp": paper.published_at,
            }
        )
    return items


async def _query_recommendation_items(
    db: AsyncSession,
    user_id: uuid.UUID,
    lab_ids: list[uuid.UUID],
    cursor: datetime | None,
    limit: int,
) -> list[dict]:
    """Query lab recommendations from labs the user belongs to."""
    if not lab_ids:
        return []

    ups = aliased(UserPaperState)
    recommender = aliased(User)

    query = (
        select(
            Paper,
            Lab.name.label("lab_name"),
            recommender.display_name.label("recommender_name"),
            LabRecommendation.note,
            LabRecommendation.created_at.label("rec_created_at"),
            ups.is_read,
            ups.is_starred,
        )
        .join(LabRecommendation, LabRecommendation.paper_id == Paper.id)
        .join(Lab, Lab.id == LabRecommendation.lab_id)
        .join(recommender, recommender.id == LabRecommendation.recommended_by)
        .outerjoin(
            ups,
            and_(ups.paper_id == Paper.id, ups.user_id == user_id),
        )
        .where(LabRecommendation.lab_id.in_(lab_ids))
    )

    if cursor:
        query = query.where(LabRecommendation.created_at < cursor)

    query = query.order_by(LabRecommendation.created_at.desc()).limit(limit)
    result = await db.execute(query)

    items = []
    for row in result.all():
        paper = row[0]
        lab_name = row[1]
        recommender_name = row[2]
        note = row[3]
        rec_created_at = row[4]
        is_read = row[5] if row[5] is not None else False
        is_starred = row[6] if row[6] is not None else False
        items.append(
            {
                "id": str(paper.id),
                "title": paper.title,
                "authors": paper.authors,
                "abstract": paper.abstract,
                "doi": paper.doi,
                "url": paper.url,
                "published_at": paper.published_at,
                "source_type": "recommendation",
                "source_name": f"{lab_name} > Recommendation",
                "is_read": is_read,
                "is_starred": is_starred,
                "recommended_by": recommender_name,
                "recommendation_note": note,
                "pdf_id": None,
                "timestamp": rec_created_at,
            }
        )
    return items


async def _query_pdf_items(
    db: AsyncSession,
    user_id: uuid.UUID,
    lab_ids: list[uuid.UUID],
    cursor: datetime | None,
    limit: int,
) -> list[dict]:
    """Query PDF uploads from labs the user belongs to (only those linked to a paper)."""
    if not lab_ids:
        return []

    ups = aliased(UserPaperState)

    query = (
        select(
            Paper,
            Lab.name.label("lab_name"),
            PdfUpload.id.label("pdf_upload_id"),
            PdfUpload.created_at.label("pdf_created_at"),
            ups.is_read,
            ups.is_starred,
        )
        .join(PdfUpload, PdfUpload.paper_id == Paper.id)
        .join(Lab, Lab.id == PdfUpload.lab_id)
        .outerjoin(
            ups,
            and_(ups.paper_id == Paper.id, ups.user_id == user_id),
        )
        .where(PdfUpload.lab_id.in_(lab_ids))
        .where(PdfUpload.paper_id.is_not(None))
    )

    if cursor:
        query = query.where(PdfUpload.created_at < cursor)

    query = query.order_by(PdfUpload.created_at.desc()).limit(limit)
    result = await db.execute(query)

    items = []
    for row in result.all():
        paper = row[0]
        lab_name = row[1]
        pdf_upload_id = row[2]
        pdf_created_at = row[3]
        is_read = row[4] if row[4] is not None else False
        is_starred = row[5] if row[5] is not None else False
        items.append(
            {
                "id": str(paper.id),
                "title": paper.title,
                "authors": paper.authors,
                "abstract": paper.abstract,
                "doi": paper.doi,
                "url": paper.url,
                "published_at": paper.published_at,
                "source_type": "pdf_upload",
                "source_name": f"{lab_name} > PDF",
                "is_read": is_read,
                "is_starred": is_starred,
                "recommended_by": None,
                "recommendation_note": None,
                "pdf_id": str(pdf_upload_id),
                "timestamp": pdf_created_at,
            }
        )
    return items


async def get_timeline(
    db: AsyncSession,
    user_id: uuid.UUID,
    cursor: str | None = None,
    limit: int = 20,
    source_type: str | None = None,
    is_read: bool | None = None,
    is_starred: bool | None = None,
    exclude_home_hidden: bool = False,
) -> dict:
    """Build a unified timeline from RSS papers, lab recommendations, and PDF uploads.

    Queries each source separately, merges in Python, sorts by timestamp,
    deduplicates by paper ID (keeping the most recent entry), and applies
    cursor-based pagination.
    """
    cursor_dt: datetime | None = None
    if cursor:
        cursor_dt = datetime.fromisoformat(cursor)

    lab_ids = await _get_user_lab_ids(db, user_id)

    # Fetch more than limit from each source so we have enough after dedup
    fetch_limit = limit + 10

    all_items: list[dict] = []

    # Query each source (skip if filtered to a different source_type)
    if source_type is None or source_type == "rss":
        rss_items = await _query_rss_items(
            db, user_id, lab_ids, cursor_dt, fetch_limit,
            exclude_home_hidden=exclude_home_hidden,
        )
        all_items.extend(rss_items)

    if source_type is None or source_type == "recommendation":
        rec_items = await _query_recommendation_items(
            db, user_id, lab_ids, cursor_dt, fetch_limit
        )
        all_items.extend(rec_items)

    if source_type is None or source_type == "pdf_upload":
        pdf_items = await _query_pdf_items(
            db, user_id, lab_ids, cursor_dt, fetch_limit
        )
        all_items.extend(pdf_items)

    # Apply read/starred filters
    if is_read is not None:
        all_items = [item for item in all_items if item["is_read"] == is_read]
    if is_starred is not None:
        all_items = [item for item in all_items if item["is_starred"] == is_starred]

    # Sort by timestamp descending
    all_items.sort(key=lambda x: x["timestamp"], reverse=True)

    # Deduplicate by paper ID, keeping the most recent entry (first after sorting)
    seen_paper_ids: set[str] = set()
    deduped: list[dict] = []
    for item in all_items:
        if item["id"] not in seen_paper_ids:
            seen_paper_ids.add(item["id"])
            deduped.append(item)

    # Take limit + 1 to determine has_more
    has_more = len(deduped) > limit
    result_items = deduped[:limit]

    # Build next cursor from the last item's timestamp
    next_cursor: str | None = None
    if has_more and result_items:
        next_cursor = result_items[-1]["timestamp"].isoformat()

    return {
        "items": result_items,
        "next_cursor": next_cursor,
        "has_more": has_more,
    }


async def mark_all_read(
    db: AsyncSession,
    user_id: uuid.UUID,
    source_type: str | None = None,
) -> int:
    """Bulk create/update UserPaperState to mark matching papers as read.

    Returns the count of papers marked as read.
    """
    lab_ids = await _get_user_lab_ids(db, user_id)

    # Collect paper IDs from matching sources
    paper_ids: set[uuid.UUID] = set()

    if source_type is None or source_type == "rss":
        # Personal subscriptions
        personal_feeds_q = select(UserSubscription.feed_id).where(
            UserSubscription.user_id == user_id
        )
        if lab_ids:
            lab_feeds_q = select(LabSubscription.feed_id).where(
                LabSubscription.lab_id.in_(lab_ids)
            )
            all_feed_ids_q = personal_feeds_q.union(lab_feeds_q)
        else:
            all_feed_ids_q = personal_feeds_q

        result = await db.execute(
            select(Paper.id).where(Paper.feed_id.in_(all_feed_ids_q))
        )
        paper_ids.update(result.scalars().all())

    if source_type is None or source_type == "recommendation":
        if lab_ids:
            result = await db.execute(
                select(LabRecommendation.paper_id).where(
                    LabRecommendation.lab_id.in_(lab_ids)
                )
            )
            paper_ids.update(result.scalars().all())

    if source_type is None or source_type == "pdf_upload":
        if lab_ids:
            result = await db.execute(
                select(PdfUpload.paper_id)
                .where(PdfUpload.lab_id.in_(lab_ids))
                .where(PdfUpload.paper_id.is_not(None))
            )
            paper_ids.update(result.scalars().all())

    if not paper_ids:
        return 0

    now = datetime.now(timezone.utc)
    count = 0

    # Fetch existing states for this user + these papers
    existing_result = await db.execute(
        select(UserPaperState).where(
            UserPaperState.user_id == user_id,
            UserPaperState.paper_id.in_(paper_ids),
        )
    )
    existing_states = {s.paper_id: s for s in existing_result.scalars().all()}

    for pid in paper_ids:
        if pid in existing_states:
            state = existing_states[pid]
            if not state.is_read:
                state.is_read = True
                state.read_at = now
                count += 1
        else:
            state = UserPaperState(
                user_id=user_id,
                paper_id=pid,
                is_read=True,
                is_starred=False,
                read_at=now,
            )
            db.add(state)
            count += 1

    await db.commit()
    return count
