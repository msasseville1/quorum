import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Lab(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "labs"

    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id")
    )

    memberships = relationship("LabMembership", back_populates="lab")
    feed_subscriptions = relationship("LabSubscription", back_populates="lab")
    recommendations = relationship("LabRecommendation", back_populates="lab")
    pdf_uploads = relationship("PdfUpload", back_populates="lab")


class LabMembership(Base):
    __tablename__ = "lab_memberships"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    lab_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("labs.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(20), default="member")
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    user = relationship("User", back_populates="lab_memberships")
    lab = relationship("Lab", back_populates="memberships")


class LabSubscription(UUIDMixin, Base):
    __tablename__ = "lab_subscriptions"

    lab_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("labs.id", ondelete="CASCADE")
    )
    feed_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("feeds.id", ondelete="CASCADE")
    )
    added_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id")
    )

    lab = relationship("Lab", back_populates="feed_subscriptions")
    feed = relationship("Feed", back_populates="lab_subscriptions")


class LabRecommendation(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "lab_recommendations"

    lab_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("labs.id", ondelete="CASCADE")
    )
    paper_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("papers.id", ondelete="CASCADE")
    )
    recommended_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id")
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    lab = relationship("Lab", back_populates="recommendations")
    paper = relationship("Paper")
    recommender = relationship("User")


class LabInvite(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "lab_invites"

    lab_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("labs.id", ondelete="CASCADE")
    )
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id")
    )

    lab = relationship("Lab")


class PdfUpload(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "pdf_uploads"

    lab_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("labs.id", ondelete="CASCADE")
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id")
    )
    file_path: Mapped[str] = mapped_column(Text)
    paper_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("papers.id"), nullable=True
    )
    original_filename: Mapped[str] = mapped_column(String(500))

    lab = relationship("Lab", back_populates="pdf_uploads")
    uploader = relationship("User")
    paper = relationship("Paper")
