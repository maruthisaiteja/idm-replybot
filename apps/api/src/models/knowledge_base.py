from typing import TYPE_CHECKING, List, Optional
import uuid
from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.core.database import Base
from src.models.base import TenantScopedModelMixin, GUID
from src.models.types import VectorType

if TYPE_CHECKING:
    from src.models.location import Location

class KnowledgeBaseEntry(Base, TenantScopedModelMixin):
    """
    Grounded business facts, operational hours, policies, and FAQs.
    Prevents AI hallucination during reply drafting.
    """
    __tablename__ = "knowledge_base_entries"

    location_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(),
        ForeignKey("locations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(100), default="general", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Embedding vector for semantic RAG fact retrieval
    embedding: Mapped[Optional[List[float]]] = mapped_column(VectorType(1536), nullable=True)

    # Relationships
    location: Mapped[Optional["Location"]] = relationship("Location", back_populates="knowledge_entries")

    def __repr__(self) -> str:
        return f"<KnowledgeBaseEntry(id={self.id}, title='{self.title}', category='{self.category}')>"
