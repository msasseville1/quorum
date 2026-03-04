from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class User(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(255))
    oauth_provider: Mapped[str] = mapped_column(String(50))
    oauth_id: Mapped[str] = mapped_column(String(255), unique=True)
    zotero_api_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    zotero_user_id: Mapped[str | None] = mapped_column(String(50), nullable=True)

    subscriptions = relationship("UserSubscription", back_populates="user")
    lab_memberships = relationship("LabMembership", back_populates="user")
    paper_states = relationship("UserPaperState", back_populates="user")
