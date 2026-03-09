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
    is_dismissed: bool | None = None,
    is_in_reading_list: bool | None = None,
) -> UserPaperState:
    """Upsert UserPaperState (create if doesn't exist, update if does).

    State transitions:
      - Read: sets is_read=True, read_at=now, clears is_in_reading_list
      - Save to reading list: sets is_in_reading_list=True, added_to_reading_list_at=now
      - Dismiss: sets is_dismissed=True, dismissed_at=now
    """
    # Verify the paper exists
    paper_result = await db.execute(select(Paper).where(Paper.id == paper_id))
    if not paper_result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Paper not found",
        )

    now = datetime.now(timezone.utc)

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
            is_dismissed=is_dismissed if is_dismissed is not None else False,
            is_in_reading_list=is_in_reading_list if is_in_reading_list is not None else False,
        )
        if is_read:
            state.read_at = now
            # Reading clears reading list
            state.is_in_reading_list = False
            state.added_to_reading_list_at = None
        if is_dismissed:
            state.dismissed_at = now
        if is_in_reading_list:
            state.added_to_reading_list_at = now
        db.add(state)
    else:
        # Update existing state
        if is_read is not None:
            state.is_read = is_read
            if is_read:
                state.read_at = now
                # Reading clears reading list (saved → read transition)
                state.is_in_reading_list = False
                state.added_to_reading_list_at = None
            else:
                state.read_at = None
        if is_starred is not None:
            state.is_starred = is_starred
        if is_dismissed is not None:
            state.is_dismissed = is_dismissed
            if is_dismissed:
                state.dismissed_at = now
            else:
                state.dismissed_at = None
        if is_in_reading_list is not None:
            state.is_in_reading_list = is_in_reading_list
            if is_in_reading_list:
                state.added_to_reading_list_at = now
            else:
                state.added_to_reading_list_at = None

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
    lab_only: bool = False,
) -> list[dict]:
    """Query RSS papers from user's personal subscriptions AND lab subscriptions.

    If lab_only is True, only papers from lab subscription feeds are returned
    (personal subscriptions are excluded). Used by LabPage.
    """
    if lab_only:
        # Only lab subscription feeds — no personal feeds
        if not lab_ids:
            return []
        all_feed_ids_q = select(LabSubscription.feed_id).where(
            LabSubscription.lab_id.in_(lab_ids)
        )
    else:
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
        select(
            Paper, Feed.title.label("feed_title"),
            ups.is_read, ups.is_starred, ups.is_dismissed, ups.is_in_reading_list,
        )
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
        is_dismissed = row[4] if row[4] is not None else False
        is_in_reading_list = row[5] if row[5] is not None else False
        raw = paper.raw_metadata or {}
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
                "is_dismissed": is_dismissed,
                "is_in_reading_list": is_in_reading_list,
                "recommended_by": None,
                "recommendation_note": None,
                "pdf_id": None,
                "timestamp": paper.published_at,
                "categories": raw.get("categories"),
                "full_text_url": raw.get("pdf_url"),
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
            ups.is_dismissed,
            ups.is_in_reading_list,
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
        is_dismissed = row[7] if row[7] is not None else False
        is_in_reading_list = row[8] if row[8] is not None else False
        raw = paper.raw_metadata or {}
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
                "is_dismissed": is_dismissed,
                "is_in_reading_list": is_in_reading_list,
                "recommended_by": recommender_name,
                "recommendation_note": note,
                "pdf_id": None,
                "timestamp": rec_created_at,
                "categories": raw.get("categories"),
                "full_text_url": raw.get("pdf_url"),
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
            ups.is_dismissed,
            ups.is_in_reading_list,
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
        is_dismissed = row[6] if row[6] is not None else False
        is_in_reading_list = row[7] if row[7] is not None else False
        raw = paper.raw_metadata or {}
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
                "is_dismissed": is_dismissed,
                "is_in_reading_list": is_in_reading_list,
                "recommended_by": None,
                "recommendation_note": None,
                "pdf_id": str(pdf_upload_id),
                "timestamp": pdf_created_at,
                "categories": raw.get("categories"),
                "full_text_url": raw.get("pdf_url"),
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
    lab_id: str | None = None,
) -> dict:
    """Build a unified timeline from RSS papers, lab recommendations, and PDF uploads.

    Queries each source separately, merges in Python, sorts by timestamp,
    deduplicates by paper ID (keeping the most recent entry), and applies
    cursor-based pagination.

    If lab_id is provided, only papers from that lab's feeds and recommendations
    are returned (used by LabPage for server-side filtering).
    """
    cursor_dt: datetime | None = None
    if cursor:
        cursor_dt = datetime.fromisoformat(cursor)

    lab_ids = await _get_user_lab_ids(db, user_id)

    # If filtering to a specific lab, restrict lab_ids to just that lab
    if lab_id:
        target_lab = uuid.UUID(lab_id)
        if target_lab not in lab_ids:
            # User is not a member of this lab
            return {"items": [], "next_cursor": None, "has_more": False}
        lab_ids = [target_lab]

    # Fetch more than limit from each source so we have enough after dedup
    fetch_limit = limit + 10

    all_items: list[dict] = []

    # Query each source (skip if filtered to a different source_type)
    if source_type is None or source_type == "rss":
        if lab_id:
            # When filtering by lab, only get papers from that lab's feeds
            rss_items = await _query_rss_items(
                db, user_id, lab_ids, cursor_dt, fetch_limit,
                exclude_home_hidden=False,
                lab_only=True,
            )
        else:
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
        if not lab_id:  # PDF uploads are personal, not lab-scoped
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


async def dismiss_all(
    db: AsyncSession,
    user_id: uuid.UUID,
    source_type: str | None = None,
) -> int:
    """Bulk dismiss all visible papers (hide from feed without counting as read).

    Only dismisses papers that are currently unread, not already dismissed,
    and not in the reading list.  Returns the count of papers dismissed.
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
            # Skip papers already read, dismissed, or in reading list
            if state.is_read or state.is_dismissed or state.is_in_reading_list:
                continue
            state.is_dismissed = True
            state.dismissed_at = now
            count += 1
        else:
            state = UserPaperState(
                user_id=user_id,
                paper_id=pid,
                is_read=False,
                is_starred=False,
                is_dismissed=True,
                dismissed_at=now,
            )
            db.add(state)
            count += 1

    await db.commit()
    return count


async def get_reading_list(
    db: AsyncSession,
    user_id: uuid.UUID,
    cursor: str | None = None,
    limit: int = 20,
) -> dict:
    """Get papers saved to user's reading list, ordered by when they were saved."""
    cursor_dt: datetime | None = None
    if cursor:
        cursor_dt = datetime.fromisoformat(cursor)

    query = (
        select(Paper, Feed.title.label("feed_title"), UserPaperState)
        .join(UserPaperState, UserPaperState.paper_id == Paper.id)
        .outerjoin(Feed, Feed.id == Paper.feed_id)
        .where(
            UserPaperState.user_id == user_id,
            UserPaperState.is_in_reading_list == True,  # noqa: E712
        )
    )

    if cursor_dt:
        query = query.where(UserPaperState.added_to_reading_list_at < cursor_dt)

    query = query.order_by(UserPaperState.added_to_reading_list_at.desc()).limit(limit + 1)
    result = await db.execute(query)
    rows = result.all()

    has_more = len(rows) > limit
    rows = rows[:limit]

    items = []
    for row in rows:
        paper = row[0]
        feed_title = row[1]
        state = row[2]
        raw = paper.raw_metadata or {}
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
                "source_name": feed_title or "Unknown",
                "is_read": state.is_read,
                "is_starred": state.is_starred,
                "is_dismissed": False,
                "is_in_reading_list": True,
                "recommended_by": None,
                "recommendation_note": None,
                "pdf_id": None,
                "timestamp": state.added_to_reading_list_at,
                "categories": raw.get("categories"),
                "full_text_url": raw.get("pdf_url"),
            }
        )

    next_cursor: str | None = None
    if has_more and items:
        next_cursor = items[-1]["timestamp"].isoformat()

    return {
        "items": items,
        "next_cursor": next_cursor,
        "has_more": has_more,
    }
