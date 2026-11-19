from typing import TYPE_CHECKING, List, Optional
import uuid
from sqlalchemy import Boolean, Enum as SQLEnum, Float, ForeignKey, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.core.database import Base
from src.models.base import TenantScopedModelMixin, GUID
from src.models.types import Sentiment, Urgency

if TYPE_CHECKING:
    from src.models.tenant import Tenant
    from src.models.review import Review

class Classification(Base, TenantScopedModelMixin):
    """
    AI assessment of review sentiment, urgency, topics, and safety escalation.
    """
    __tablename__ = "classifications"

    review_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("reviews.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    sentiment: Mapped[Sentiment] = mapped_column(
        SQLEnum(Sentiment, native_enum=False, length=50),
        nullable=False,
        index=True,
    )
    urgency: Mapped[Urgency] = mapped_column(
        SQLEnum(Urgency, native_enum=False, length=50),
        nullable=False,
        index=True,
    )
    topics: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    risk_flag: Mapped[str] = mapped_column(String(50), default="none", index=True, nullable=False)
    
    requires_human_review: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    is_escalated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    escalation_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    detected_competitor: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    detected_profanity: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    tenant: Mapped["Tenant"] = relationship("Tenant")
    review: Mapped["Review"] = relationship("Review", back_populates="classification")

    def __repr__(self) -> str:
        return f"<Classification(id={self.id}, review_id={self.review_id}, sentiment='{self.sentiment}', urgency='{self.urgency}')>"
