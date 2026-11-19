from typing import TYPE_CHECKING, Any, Dict, List, Optional
import uuid
from sqlalchemy import Boolean, ForeignKey, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.core.database import Base
from src.models.base import BaseModelMixin, GUID

if TYPE_CHECKING:
    from src.models.agency import Agency
    from src.models.google_connection import GoogleConnection
    from src.models.location import Location
    from src.models.voice import VoiceProfile

class Tenant(Base, BaseModelMixin):
    """
    Client business entity belonging to an Agency.
    Represents the primary tenant isolation boundary.
    """
    __tablename__ = "tenants"

    agency_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("agencies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    industry: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    timezone: Mapped[str] = mapped_column(String(50), default="UTC", nullable=False)
    website: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    
    # Tenant automation rules & thresholds
    settings: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {
            "mode": "auto_all",
            "auto_reply_enabled": True,
            "min_star_auto_reply": 4,
            "human_gating_threshold": 3,
            "min_delay_hours": 1.0,
            "max_delay_hours": 8.0,
            "delay_window_hours_min": 1.0,
            "delay_window_hours_max": 8.0,
            "active_hours_start": 8,
            "active_hours_end": 21,
            "daily_reply_cap": 50,
            "burst_limit": 5,
            "burst_limit_10min": 5,
        },
        nullable=False,
    )

    # Relationships
    agency: Mapped["Agency"] = relationship("Agency", back_populates="tenants")
    google_connections: Mapped[List["GoogleConnection"]] = relationship(
        "GoogleConnection", back_populates="tenant", cascade="all, delete-orphan"
    )
    locations: Mapped[List["Location"]] = relationship(
        "Location", back_populates="tenant", cascade="all, delete-orphan"
    )
    voice_profiles: Mapped[List["VoiceProfile"]] = relationship(
        "VoiceProfile", back_populates="tenant", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Tenant(id={self.id}, name='{self.name}', agency_id={self.agency_id})>"
