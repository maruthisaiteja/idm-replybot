import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import GUID, TenantScopedModelMixin

if TYPE_CHECKING:
    from src.models.private_feedback import PrivateFeedback


class QRCampaign(TenantScopedModelMixin, Base):
    """
    Represents a dynamic QR campaign for in-store standees and NFC review cards.
    Routes customers to either Google Maps (positive) or Private Feedback (negative).
    """
    __tablename__ = "qr_campaigns"

    location_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    slug: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    target_type: Mapped[str] = mapped_column(
        String(32),
        default="google_review",
        nullable=False,
    )  # 'google_review', 'direct_url', 'whatsapp'
    google_place_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    google_review_url: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    min_public_rating: Mapped[int] = mapped_column(
        Integer,
        default=4,
        nullable=False,
    )  # Ratings >= this go to Google Maps; below go to private feedback
    theme_color: Mapped[str] = mapped_column(
        String(16),
        default="#2563eb",
        nullable=False,
    )
    logo_url: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    call_to_action: Mapped[str] = mapped_column(
        String(255),
        default="Scan to rate your experience & share your feedback",
        nullable=False,
    )
    scans_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    positive_clicks_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    private_feedbacks_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    # Relationships
    feedbacks: Mapped[list["PrivateFeedback"]] = relationship(
        "PrivateFeedback",
        back_populates="campaign",
        cascade="all, delete-orphan",
    )
