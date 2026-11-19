from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from sqlalchemy import DateTime, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.core.database import Base
from src.models.base import TenantScopedModelMixin

if TYPE_CHECKING:
    from src.models.tenant import Tenant
    from src.models.location import Location

class GoogleConnection(Base, TenantScopedModelMixin):
    """
    Encrypted Google OAuth 2.0 credentials and Business Profile account link.
    """
    __tablename__ = "google_connections"

    google_account_id: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    account_email: Mapped[str] = mapped_column(String(255), nullable=False)
    account_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    encrypted_access_token: Mapped[str] = mapped_column(Text, nullable=False)
    encrypted_refresh_token: Mapped[str] = mapped_column(Text, nullable=False)
    token_uri: Mapped[str] = mapped_column(
        String(255),
        default="https://oauth2.googleapis.com/token",
        nullable=False,
    )
    scopes: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="active", nullable=False)
    last_refreshed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="google_connections")
    locations: Mapped[List["Location"]] = relationship(
        "Location", back_populates="google_connection", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<GoogleConnection(id={self.id}, account_id='{self.google_account_id}', tenant_id={self.tenant_id})>"
