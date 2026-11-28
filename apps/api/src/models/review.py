import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import GUID, TenantScopedModelMixin
from src.models.types import ReviewStatus

if TYPE_CHECKING:
    from src.models.classification import Classification
    from src.models.edit_pair import EditPair
    from src.models.location import Location
    from src.models.reply import Reply
    from src.models.tenant import Tenant

class Review(Base, TenantScopedModelMixin):
    """
    Customer review ingested from Google Business Profile.
    """
    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("location_id", "google_review_id", name="uq_location_google_review_id"),
    )

    location_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("locations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    google_review_id: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    reviewer_name: Mapped[str] = mapped_column(String(255), nullable=False)
    reviewer_display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    reviewer_photo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    star_rating: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_starred_only: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_existing_reply: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    customer_edited_after_publish: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    review_created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    review_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    status: Mapped[ReviewStatus] = mapped_column(
        SQLEnum(ReviewStatus, native_enum=False, length=50),
        default=ReviewStatus.NEW,
        index=True,
        nullable=False,
    )

    # Relationships
    tenant: Mapped["Tenant"] = relationship("Tenant")
    location: Mapped["Location"] = relationship("Location", back_populates="reviews")
    classification: Mapped[Optional["Classification"]] = relationship(
        "Classification", back_populates="review", uselist=False, cascade="all, delete-orphan"
    )
    replies: Mapped[list["Reply"]] = relationship(
        "Reply", back_populates="review", cascade="all, delete-orphan", order_by="Reply.created_at.desc()"
    )
    edit_pairs: Mapped[list["EditPair"]] = relationship(
        "EditPair", back_populates="review", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Review(id={self.id}, stars={self.star_rating}, status='{self.status}', reviewer='{self.reviewer_display_name}')>"
