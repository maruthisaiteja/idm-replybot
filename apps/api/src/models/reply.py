import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym

from src.core.database import Base
from src.models.base import GUID, TenantScopedModelMixin
from src.models.types import ReplyStatus, VectorType

if TYPE_CHECKING:
    from src.models.edit_pair import EditPair
    from src.models.review import Review
    from src.models.tenant import Tenant
    from src.models.user import User

class Reply(Base, TenantScopedModelMixin):
    """
    Generated or manually composed response to a customer review.
    """
    __tablename__ = "replies"

    review_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("reviews.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    reply_text: Mapped[str] = mapped_column(Text, nullable=False)

    status: Mapped[ReplyStatus] = mapped_column(
        SQLEnum(ReplyStatus, native_enum=False, length=50),
        default=ReplyStatus.DRAFT,
        index=True,
        nullable=False,
    )

    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True, nullable=True)
    scheduled_at = synonym("scheduled_for")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    google_reply_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    generation_attempt: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    similarity_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    similarity_check_passed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    critic_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    critic_feedback: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Embedding vector of reply text for novelty comparison
    embedding: Mapped[list[float] | None] = mapped_column(VectorType(1536), nullable=True)

    # Relationships
    tenant: Mapped["Tenant"] = relationship("Tenant")
    review: Mapped["Review"] = relationship("Review", back_populates="replies")
    created_by_user: Mapped[Optional["User"]] = relationship("User")
    edit_pairs: Mapped[list["EditPair"]] = relationship("EditPair", back_populates="reply")

    def __repr__(self) -> str:
        return f"<Reply(id={self.id}, review_id={self.review_id}, status='{self.status}', attempt={self.generation_attempt})>"
