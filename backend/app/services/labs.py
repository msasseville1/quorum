import secrets
import uuid
from datetime import datetime, timedelta, timezone

import feedparser
import httpx
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.feed import Feed
from app.models.lab import Lab, LabInvite, LabMembership, LabRecommendation, LabSubscription
from app.models.paper import Paper
from app.models.user import User
from app.services.feeds import create_papers_from_content


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _verify_membership(
    db: AsyncSession, lab_id: uuid.UUID, user_id: uuid.UUID
) -> LabMembership:
    """Return the LabMembership or raise 403."""
    result = await db.execute(
        select(LabMembership).where(
            LabMembership.lab_id == lab_id,
            LabMembership.user_id == user_id,
        )
    )
    membership = result.scalar_one_or_none()
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of this lab",
        )
    return membership


async def _verify_admin(
    db: AsyncSession, lab_id: uuid.UUID, user_id: uuid.UUID
) -> LabMembership:
    """Return the LabMembership with admin role or raise 403."""
    membership = await _verify_membership(db, lab_id, user_id)
    if membership.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return membership


async def _get_member_count(db: AsyncSession, lab_id: uuid.UUID) -> int:
    result = await db.execute(
        select(func.count()).select_from(LabMembership).where(
            LabMembership.lab_id == lab_id
        )
    )
    return result.scalar_one()


# ---------------------------------------------------------------------------
# 1. Create lab
# ---------------------------------------------------------------------------

async def create_lab(
    db: AsyncSession,
    user_id: uuid.UUID,
    name: str,
    description: str | None = None,
) -> dict:
    """Create a new lab and make the creator an admin member."""
    lab = Lab(name=name, description=description, created_by=user_id)
    db.add(lab)
    await db.flush()

    membership = LabMembership(user_id=user_id, lab_id=lab.id, role="admin")
    db.add(membership)
    await db.commit()
    await db.refresh(lab)

    return {
        "id": str(lab.id),
        "name": lab.name,
        "description": lab.description,
        "created_by": str(lab.created_by),
        "created_at": lab.created_at,
        "member_count": 1,
    }


# ---------------------------------------------------------------------------
# 2. List user labs
# ---------------------------------------------------------------------------

async def list_user_labs(db: AsyncSession, user_id: uuid.UUID) -> list[dict]:
    """Return all labs the user is a member of, with member counts."""
    member_count_sq = (
        select(func.count())
        .where(LabMembership.lab_id == Lab.id)
        .correlate(Lab)
        .scalar_subquery()
    )

    result = await db.execute(
        select(Lab, member_count_sq.label("member_count"))
        .join(LabMembership, LabMembership.lab_id == Lab.id)
        .where(LabMembership.user_id == user_id)
        .order_by(Lab.name)
    )

    labs = []
    for row in result.all():
        lab = row[0]
        count = row[1]
        labs.append(
            {
                "id": str(lab.id),
                "name": lab.name,
                "description": lab.description,
                "created_by": str(lab.created_by),
                "created_at": lab.created_at,
                "member_count": count,
            }
        )
    return labs


# ---------------------------------------------------------------------------
# 3. Get single lab
# ---------------------------------------------------------------------------

async def get_lab(
    db: AsyncSession, lab_id: uuid.UUID, user_id: uuid.UUID
) -> dict:
    """Get a lab by ID, verifying the user is a member."""
    await _verify_membership(db, lab_id, user_id)

    result = await db.execute(select(Lab).where(Lab.id == lab_id))
    lab = result.scalar_one_or_none()
    if not lab:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Lab not found"
        )

    count = await _get_member_count(db, lab_id)
    return {
        "id": str(lab.id),
        "name": lab.name,
        "description": lab.description,
        "created_by": str(lab.created_by),
        "created_at": lab.created_at,
        "member_count": count,
    }


# ---------------------------------------------------------------------------
# 3b. Update lab
# ---------------------------------------------------------------------------

async def update_lab(
    db: AsyncSession,
    lab_id: uuid.UUID,
    user_id: uuid.UUID,
    name: str | None = None,
    description: str | None = None,
) -> dict:
    """Update a lab's name and/or description (admin only)."""
    await _verify_admin(db, lab_id, user_id)

    result = await db.execute(select(Lab).where(Lab.id == lab_id))
    lab = result.scalar_one_or_none()
    if not lab:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Lab not found"
        )

    if name is not None:
        lab.name = name
    if description is not None:
        lab.description = description

    await db.commit()
    await db.refresh(lab)

    count = await _get_member_count(db, lab_id)
    return {
        "id": str(lab.id),
        "name": lab.name,
        "description": lab.description,
        "created_by": str(lab.created_by),
        "created_at": lab.created_at,
        "member_count": count,
    }


# ---------------------------------------------------------------------------
# 3c. Delete lab
# ---------------------------------------------------------------------------

async def delete_lab(
    db: AsyncSession,
    lab_id: uuid.UUID,
    user_id: uuid.UUID,
) -> None:
    """Delete a lab and all associated data (admin only).

    CASCADE foreign keys on LabMembership, LabSubscription,
    LabRecommendation, LabInvite, and PdfUpload handle cleanup.
    """
    await _verify_admin(db, lab_id, user_id)

    result = await db.execute(select(Lab).where(Lab.id == lab_id))
    lab = result.scalar_one_or_none()
    if not lab:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Lab not found"
        )

    await db.delete(lab)
    await db.commit()


# ---------------------------------------------------------------------------
# 4. Get lab members
# ---------------------------------------------------------------------------

async def get_lab_members(
    db: AsyncSession, lab_id: uuid.UUID, user_id: uuid.UUID
) -> list[dict]:
    """Return all members of a lab with user info."""
    await _verify_membership(db, lab_id, user_id)

    result = await db.execute(
        select(LabMembership, User)
        .join(User, User.id == LabMembership.user_id)
        .where(LabMembership.lab_id == lab_id)
        .order_by(User.display_name)
    )

    members = []
    for row in result.all():
        membership = row[0]
        user = row[1]
        members.append(
            {
                "user_id": str(user.id),
                "display_name": user.display_name,
                "email": user.email,
                "role": membership.role,
                "joined_at": membership.joined_at,
            }
        )
    return members


# ---------------------------------------------------------------------------
# 5. Create invite
# ---------------------------------------------------------------------------

async def create_invite(
    db: AsyncSession, lab_id: uuid.UUID, user_id: uuid.UUID
) -> dict:
    """Generate an invite link for a lab (admin only)."""
    await _verify_admin(db, lab_id, user_id)

    token = secrets.token_hex(32)
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)

    invite = LabInvite(
        lab_id=lab_id,
        token=token,
        expires_at=expires_at,
        created_by=user_id,
    )
    db.add(invite)
    await db.commit()

    invite_url = f"{settings.frontend_url}/join/{token}"
    return {
        "token": token,
        "invite_url": invite_url,
        "expires_at": expires_at,
    }


# ---------------------------------------------------------------------------
# 6. Redeem invite
# ---------------------------------------------------------------------------

async def redeem_invite(
    db: AsyncSession, token: str, user_id: uuid.UUID
) -> dict:
    """Redeem an invite token and join the lab."""
    result = await db.execute(
        select(LabInvite).where(LabInvite.token == token)
    )
    invite = result.scalar_one_or_none()
    if not invite:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Invite not found"
        )

    if invite.expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invite has expired"
        )

    # Check if already a member
    existing = await db.execute(
        select(LabMembership).where(
            LabMembership.lab_id == invite.lab_id,
            LabMembership.user_id == user_id,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Already a member of this lab",
        )

    membership = LabMembership(
        user_id=user_id, lab_id=invite.lab_id, role="member"
    )
    db.add(membership)
    await db.commit()

    return await get_lab(db, invite.lab_id, user_id)


# ---------------------------------------------------------------------------
# 7. Remove member
# ---------------------------------------------------------------------------

async def remove_member(
    db: AsyncSession,
    lab_id: uuid.UUID,
    admin_user_id: uuid.UUID,
    target_user_id: uuid.UUID,
) -> None:
    """Remove a member from a lab (admin only)."""
    await _verify_admin(db, lab_id, admin_user_id)

    if admin_user_id == target_user_id:
        # Check if this is the only admin
        result = await db.execute(
            select(func.count())
            .select_from(LabMembership)
            .where(LabMembership.lab_id == lab_id, LabMembership.role == "admin")
        )
        admin_count = result.scalar_one()
        if admin_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot remove the only admin",
            )

    target_result = await db.execute(
        select(LabMembership).where(
            LabMembership.lab_id == lab_id,
            LabMembership.user_id == target_user_id,
        )
    )
    target = target_result.scalar_one_or_none()
    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found",
        )

    await db.delete(target)
    await db.commit()


# ---------------------------------------------------------------------------
# 8. Update member role
# ---------------------------------------------------------------------------

async def update_member_role(
    db: AsyncSession,
    lab_id: uuid.UUID,
    admin_user_id: uuid.UUID,
    target_user_id: uuid.UUID,
    new_role: str,
) -> dict:
    """Update a member's role (admin only)."""
    await _verify_admin(db, lab_id, admin_user_id)

    target_result = await db.execute(
        select(LabMembership, User)
        .join(User, User.id == LabMembership.user_id)
        .where(
            LabMembership.lab_id == lab_id,
            LabMembership.user_id == target_user_id,
        )
    )
    row = target_result.one_or_none()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found",
        )

    membership = row[0]
    user = row[1]
    membership.role = new_role
    await db.commit()
    await db.refresh(membership)

    return {
        "user_id": str(user.id),
        "display_name": user.display_name,
        "email": user.email,
        "role": membership.role,
        "joined_at": membership.joined_at,
    }


# ---------------------------------------------------------------------------
# 9. Add lab feed
# ---------------------------------------------------------------------------

async def add_lab_feed(
    db: AsyncSession,
    lab_id: uuid.UUID,
    user_id: uuid.UUID,
    url: str | None = None,
    feed_id: uuid.UUID | None = None,
) -> Feed:
    """Subscribe a lab to an RSS/Atom feed by URL (admin only).

    Reuses existing Feed records if the URL is already known.
    """
    await _verify_admin(db, lab_id, user_id)

    if feed_id:
        # Look up the feed directly by ID
        result = await db.execute(select(Feed).where(Feed.id == feed_id))
        feed = result.scalar_one_or_none()
        if not feed:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Feed not found",
            )
        # Check if lab is already subscribed
        sub_result = await db.execute(
            select(LabSubscription).where(
                LabSubscription.lab_id == lab_id,
                LabSubscription.feed_id == feed.id,
            )
        )
        if sub_result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Lab is already subscribed to this feed",
            )
        # Create lab subscription
        subscription = LabSubscription(
            lab_id=lab_id, feed_id=feed.id, added_by=user_id
        )
        db.add(subscription)
        await db.commit()
        await db.refresh(feed)
        return feed

    if not url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either feed_id or url must be provided",
        )

    # Check if the feed already exists
    result = await db.execute(select(Feed).where(Feed.url == url))
    feed = result.scalar_one_or_none()

    if feed:
        # Check if lab is already subscribed
        sub_result = await db.execute(
            select(LabSubscription).where(
                LabSubscription.lab_id == lab_id,
                LabSubscription.feed_id == feed.id,
            )
        )
        if sub_result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Lab is already subscribed to this feed",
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

    # Create lab subscription
    subscription = LabSubscription(
        lab_id=lab_id, feed_id=feed.id, added_by=user_id
    )
    db.add(subscription)
    await db.commit()
    await db.refresh(feed)
    return feed


# ---------------------------------------------------------------------------
# 10. List lab feeds
# ---------------------------------------------------------------------------

async def list_lab_feeds(
    db: AsyncSession, lab_id: uuid.UUID, user_id: uuid.UUID
) -> list[Feed]:
    """Return all feeds the lab is subscribed to."""
    await _verify_membership(db, lab_id, user_id)

    result = await db.execute(
        select(Feed)
        .join(LabSubscription, LabSubscription.feed_id == Feed.id)
        .where(LabSubscription.lab_id == lab_id)
        .order_by(Feed.title)
    )
    return list(result.scalars().all())


# ---------------------------------------------------------------------------
# 11. Remove lab feed
# ---------------------------------------------------------------------------

async def remove_lab_feed(
    db: AsyncSession,
    lab_id: uuid.UUID,
    user_id: uuid.UUID,
    feed_id: uuid.UUID,
) -> None:
    """Remove a feed subscription from a lab (admin only)."""
    await _verify_admin(db, lab_id, user_id)

    result = await db.execute(
        select(LabSubscription).where(
            LabSubscription.lab_id == lab_id,
            LabSubscription.feed_id == feed_id,
        )
    )
    subscription = result.scalar_one_or_none()
    if not subscription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lab feed subscription not found",
        )

    await db.delete(subscription)
    await db.commit()


# ---------------------------------------------------------------------------
# 12. List recommendations
# ---------------------------------------------------------------------------

async def list_recommendations(
    db: AsyncSession, lab_id: uuid.UUID, user_id: uuid.UUID
) -> list[dict]:
    """Return all recommendations for a lab with paper and recommender info."""
    await _verify_membership(db, lab_id, user_id)

    result = await db.execute(
        select(LabRecommendation, Paper, User)
        .join(Paper, Paper.id == LabRecommendation.paper_id)
        .join(User, User.id == LabRecommendation.recommended_by)
        .where(LabRecommendation.lab_id == lab_id)
        .order_by(LabRecommendation.created_at.desc())
    )

    recommendations = []
    for row in result.all():
        rec = row[0]
        paper = row[1]
        user = row[2]
        recommendations.append(
            {
                "id": str(rec.id),
                "paper_id": str(paper.id),
                "paper_title": paper.title,
                "recommended_by": str(user.id),
                "recommender_name": user.display_name,
                "note": rec.note,
                "created_at": rec.created_at,
            }
        )
    return recommendations


# ---------------------------------------------------------------------------
# 13. Create recommendation
# ---------------------------------------------------------------------------

async def create_recommendation(
    db: AsyncSession,
    lab_id: uuid.UUID,
    user_id: uuid.UUID,
    paper_id: str | None = None,
    doi: str | None = None,
    note: str | None = None,
) -> dict:
    """Recommend a paper to a lab. Any member can recommend."""
    await _verify_membership(db, lab_id, user_id)

    # Find the paper
    paper = None
    if paper_id:
        result = await db.execute(select(Paper).where(Paper.id == paper_id))
        paper = result.scalar_one_or_none()
    elif doi:
        result = await db.execute(select(Paper).where(Paper.doi == doi))
        paper = result.scalar_one_or_none()

    if not paper:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Paper not found"
        )

    # Check for duplicate
    existing = await db.execute(
        select(LabRecommendation).where(
            LabRecommendation.lab_id == lab_id,
            LabRecommendation.paper_id == paper.id,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This paper has already been recommended in this lab",
        )

    rec = LabRecommendation(
        lab_id=lab_id,
        paper_id=paper.id,
        recommended_by=user_id,
        note=note,
    )
    db.add(rec)
    await db.commit()
    await db.refresh(rec)

    # Fetch recommender name
    user_result = await db.execute(select(User).where(User.id == user_id))
    user = user_result.scalar_one()

    return {
        "id": str(rec.id),
        "paper_id": str(paper.id),
        "paper_title": paper.title,
        "recommended_by": str(user.id),
        "recommender_name": user.display_name,
        "note": rec.note,
        "created_at": rec.created_at,
    }


# ---------------------------------------------------------------------------
# 14. Delete recommendation
# ---------------------------------------------------------------------------

async def delete_recommendation(
    db: AsyncSession,
    lab_id: uuid.UUID,
    user_id: uuid.UUID,
    rec_id: uuid.UUID,
) -> None:
    """Delete a recommendation. Only the recommender or an admin can delete."""
    membership = await _verify_membership(db, lab_id, user_id)

    result = await db.execute(
        select(LabRecommendation).where(
            LabRecommendation.id == rec_id,
            LabRecommendation.lab_id == lab_id,
        )
    )
    rec = result.scalar_one_or_none()
    if not rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recommendation not found",
        )

    if rec.recommended_by != user_id and membership.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the recommender or an admin can delete this recommendation",
        )

    await db.delete(rec)
    await db.commit()
