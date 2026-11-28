import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import GUID, TenantScopedModelMixin

if TYPE_CHECKING:
    from src.models.google_connection import GoogleConnection
    from src.models.knowledge_base import KnowledgeBaseEntry
    from src.models.review import Review
    from src.models.tenant import Tenant
    from src.models.voice import VoiceProfile

class Location(Base, TenantScopedModelMixin):
    """
    Physical Google Business Profile storefront or service location.
    """
    __tablename__ = "locations"

    google_connection_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("google_connections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    google_location_id: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    store_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    address: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    phone_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    timezone: Mapped[str] = mapped_column(String(50), default="UTC", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sync_status: Mapped[str] = mapped_column(String(50), default="synced", nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    average_rating: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Relationships
    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="locations")
    google_connection: Mapped["GoogleConnection"] = relationship(
        "GoogleConnection", back_populates="locations"
    )
    reviews: Mapped[list["Review"]] = relationship(
        "Review", back_populates="location", cascade="all, delete-orphan"
    )
    knowledge_entries: Mapped[list["KnowledgeBaseEntry"]] = relationship(
        "KnowledgeBaseEntry", back_populates="location"
    )
    voice_profiles: Mapped[list["VoiceProfile"]] = relationship(
        "VoiceProfile", back_populates="location"
    )

    def __repr__(self) -> str:
        return f"<Location(id={self.id}, name='{self.name}', google_location_id='{self.google_location_id}')>"
