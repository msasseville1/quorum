from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class User(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(255))
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    oauth_provider: Mapped[str | None] = mapped_column(String(50), nullable=True)
    oauth_id: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    zotero_api_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    zotero_user_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    libkey_library_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    ezproxy_prefix: Mapped[str | None] = mapped_column(Text, nullable=True)
    openurl_base: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_visited_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    subscriptions = relationship("UserSubscription", back_populates="user")
    lab_memberships = relationship("LabMembership", back_populates="user")
    paper_states = relationship("UserPaperState", back_populates="user")
