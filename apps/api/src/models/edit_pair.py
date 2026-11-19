from typing import TYPE_CHECKING, Optional
import uuid
from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.core.database import Base
from src.models.base import TenantScopedModelMixin, GUID

if TYPE_CHECKING:
    from src.models.review import Review
    from src.models.reply import Reply
    from src.models.user import User

class EditPair(Base, TenantScopedModelMixin):
    """
    Records human modifications made to AI-generated replies.
    Powers continuous learning and prompt refinement.
    """
    __tablename__ = "edit_pairs"

    review_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("reviews.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reply_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("replies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    editor_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    original_reply_text: Mapped[str] = mapped_column(Text, nullable=False)
    edited_reply_text: Mapped[str] = mapped_column(Text, nullable=False)
    edit_distance: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Relationships
    review: Mapped["Review"] = relationship("Review", back_populates="edit_pairs")
    reply: Mapped["Reply"] = relationship("Reply", back_populates="edit_pairs")
    editor: Mapped["User"] = relationship("User")

    def __repr__(self) -> str:
        return f"<EditPair(id={self.id}, reply_id={self.reply_id}, editor_id={self.editor_user_id})>"
