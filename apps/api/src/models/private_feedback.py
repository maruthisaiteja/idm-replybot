import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import GUID, TenantScopedModelMixin

if TYPE_CHECKING:
    from src.models.qr_campaign import QRCampaign


class PrivateFeedback(TenantScopedModelMixin, Base):
    """
    Stores 1-3 star feedback intercepted by the smart QR gating shield.
    Saved internally for manager resolution; never hits Google Maps.
    """
    __tablename__ = "private_feedbacks"

    campaign_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("qr_campaigns.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    customer_name: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )
    customer_phone: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )
    customer_email: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )
    star_rating: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )  # 1, 2, or 3
    feedback_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(32),
        default="new",
        nullable=False,
    )  # 'new', 'contacted', 'resolved'
    resolution_notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Relationships
    campaign: Mapped["QRCampaign"] = relationship(
        "QRCampaign",
        back_populates="feedbacks",
    )
