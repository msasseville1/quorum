"""Social proof endpoint -- lab member interactions on papers."""

from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db import get_db
from app.models.lab import LabMembership
from app.models.paper import UserPaperState
from app.models.user import User

router = APIRouter(prefix="/api/social", tags=["social"])


@router.get("/lab-signals")
async def get_lab_signals(
    paper_ids: str,  # comma-separated UUIDs
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return lab member interaction counts for a set of papers.

    Response: { "paper_id": { "read_count": N, "saved_by": ["Name", ...] } }
    read_count only counts is_read=True (dismissed papers are NOT counted).
    saved_by lists lab members who saved the paper to their reading list.
    """
    ids = [pid.strip() for pid in paper_ids.split(",") if pid.strip()]
    if not ids:
        return {}

    # Find all lab co-members (users in same labs as current user)
    my_labs = select(LabMembership.lab_id).where(
        LabMembership.user_id == current_user.id
    )
    co_member_ids = (
        select(LabMembership.user_id)
        .where(
            LabMembership.lab_id.in_(my_labs),
            LabMembership.user_id != current_user.id,
        )
        .distinct()
    )

    # Query read counts (only is_read=True, dismissed papers won't have this)
    read_result = await db.execute(
        select(
            UserPaperState.paper_id,
            func.count(UserPaperState.user_id).label("read_count"),
        )
        .where(
            UserPaperState.paper_id.in_(ids),
            UserPaperState.user_id.in_(co_member_ids),
            UserPaperState.is_read == True,  # noqa: E712
        )
        .group_by(UserPaperState.paper_id)
    )

    # Query saved-by names (replaces starred_by — uses is_in_reading_list)
    saved_result = await db.execute(
        select(UserPaperState.paper_id, User.display_name)
        .join(User, User.id == UserPaperState.user_id)
        .where(
            UserPaperState.paper_id.in_(ids),
            UserPaperState.user_id.in_(co_member_ids),
            UserPaperState.is_in_reading_list == True,  # noqa: E712
        )
    )

    signals: dict = {}
    for row in read_result.all():
        pid = str(row.paper_id)
        signals.setdefault(pid, {"read_count": 0, "saved_by": []})
        signals[pid]["read_count"] = row.read_count

    for row in saved_result.all():
        pid = str(row.paper_id)
        signals.setdefault(pid, {"read_count": 0, "saved_by": []})
        signals[pid]["saved_by"].append(row.display_name)

    return signals
