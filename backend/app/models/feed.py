import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Feed(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "feeds"

    url: Mapped[str] = mapped_column(Text, unique=True, index=True)
    title: Mapped[str] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_polled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    poll_interval: Mapped[int] = mapped_column(Integer, default=15)
    feed_type: Mapped[str] = mapped_column(String(10), default="rss")
    error_count: Mapped[int] = mapped_column(Integer, default=0)

    papers = relationship("Paper", back_populates="feed")
    user_subscriptions = relationship("UserSubscription", back_populates="feed")
    lab_subscriptions = relationship("LabSubscription", back_populates="feed")


class UserSubscription(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "user_subscriptions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE")
    )
    feed_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("feeds.id", ondelete="CASCADE")
    )
    exclude_from_home: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )

    user = relationship("User", back_populates="subscriptions")
    feed = relationship("Feed", back_populates="user_subscriptions")
