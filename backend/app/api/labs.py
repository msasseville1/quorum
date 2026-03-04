from fastapi import APIRouter, Body, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db import get_db
from app.models.user import User
from app.schemas.feeds import FeedListResponse, FeedResponse
from app.schemas.labs import (
    LabCreate,
    LabFeedAdd,
    LabInviteResponse,
    LabListResponse,
    LabMemberResponse,
    LabRecommendationCreate,
    LabRecommendationResponse,
    LabResponse,
    LabUpdate,
)
from app.services.labs import (
    add_lab_feed,
    create_invite,
    create_lab,
    create_recommendation,
    delete_lab,
    delete_recommendation,
    get_lab,
    get_lab_members,
    list_lab_feeds,
    list_recommendations,
    list_user_labs,
    redeem_invite,
    remove_lab_feed,
    remove_member,
    update_lab,
    update_member_role,
)

router = APIRouter(prefix="/api/labs", tags=["labs"])


# ---------------------------------------------------------------------------
# Lab CRUD
# ---------------------------------------------------------------------------


@router.post("", response_model=LabResponse, status_code=status.HTTP_201_CREATED)
async def create_lab_endpoint(
    body: LabCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new lab."""
    lab = await create_lab(db, current_user.id, body.name, body.description)
    return lab


@router.get("", response_model=LabListResponse)
async def list_labs_endpoint(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all labs the current user belongs to."""
    labs = await list_user_labs(db, current_user.id)
    return LabListResponse(labs=labs)


@router.get("/{lab_id}", response_model=LabResponse)
async def get_lab_endpoint(
    lab_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a lab by ID."""
    lab = await get_lab(db, lab_id, current_user.id)
    return lab


@router.patch("/{lab_id}", response_model=LabResponse)
async def update_lab_endpoint(
    lab_id: str,
    body: LabUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update lab details (admin only)."""
    lab = await update_lab(db, lab_id, current_user.id, body.name, body.description)
    return lab


@router.delete("/{lab_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_lab_endpoint(
    lab_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a lab (admin only)."""
    await delete_lab(db, lab_id, current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Members
# ---------------------------------------------------------------------------


@router.get("/{lab_id}/members", response_model=list[LabMemberResponse])
async def list_members_endpoint(
    lab_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all members of a lab."""
    members = await get_lab_members(db, lab_id, current_user.id)
    return members


@router.post(
    "/{lab_id}/members/invite",
    response_model=LabInviteResponse,
)
async def create_invite_endpoint(
    lab_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create an invite link for a lab (admin only)."""
    invite = await create_invite(db, lab_id, current_user.id)
    return invite


@router.post("/join/{token}", response_model=LabResponse)
async def redeem_invite_endpoint(
    token: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Redeem an invite token to join a lab."""
    lab = await redeem_invite(db, token, current_user.id)
    return lab


@router.delete(
    "/{lab_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_member_endpoint(
    lab_id: str,
    user_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Remove a member from a lab (admin only)."""
    await remove_member(db, lab_id, current_user.id, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch(
    "/{lab_id}/members/{user_id}",
    response_model=LabMemberResponse,
)
async def update_member_role_endpoint(
    lab_id: str,
    user_id: str,
    role: str = Body(..., embed=True),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update a member's role (admin only)."""
    member = await update_member_role(db, lab_id, current_user.id, user_id, role)
    return member


# ---------------------------------------------------------------------------
# Lab Feeds
# ---------------------------------------------------------------------------


@router.get("/{lab_id}/feeds", response_model=FeedListResponse)
async def list_lab_feeds_endpoint(
    lab_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all feeds a lab is subscribed to."""
    feeds = await list_lab_feeds(db, lab_id, current_user.id)
    return FeedListResponse(feeds=feeds)


@router.post(
    "/{lab_id}/feeds",
    response_model=FeedResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_lab_feed_endpoint(
    lab_id: str,
    body: LabFeedAdd,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Add a feed subscription to a lab (admin only)."""
    feed = await add_lab_feed(db, lab_id, current_user.id, url=body.url, feed_id=body.feed_id)
    return feed


@router.delete(
    "/{lab_id}/feeds/{feed_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_lab_feed_endpoint(
    lab_id: str,
    feed_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Remove a feed subscription from a lab (admin only)."""
    await remove_lab_feed(db, lab_id, current_user.id, feed_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Lab Recommendations
# ---------------------------------------------------------------------------


@router.get(
    "/{lab_id}/recommendations",
    response_model=list[LabRecommendationResponse],
)
async def list_recommendations_endpoint(
    lab_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all paper recommendations in a lab."""
    recs = await list_recommendations(db, lab_id, current_user.id)
    return recs


@router.post(
    "/{lab_id}/recommendations",
    response_model=LabRecommendationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_recommendation_endpoint(
    lab_id: str,
    body: LabRecommendationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Recommend a paper to a lab. Any member can recommend."""
    rec = await create_recommendation(
        db, lab_id, current_user.id, body.paper_id, body.doi, body.note
    )
    return rec


@router.delete(
    "/{lab_id}/recommendations/{rec_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_recommendation_endpoint(
    lab_id: str,
    rec_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a recommendation. Only the recommender or an admin can delete."""
    await delete_recommendation(db, lab_id, current_user.id, rec_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
