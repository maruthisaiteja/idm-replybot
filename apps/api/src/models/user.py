import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.auth import UserRole
from src.core.database import Base
from src.models.base import GUID, BaseModelMixin

if TYPE_CHECKING:
    from src.models.agency import Agency
    from src.models.tenant import Tenant

class User(Base, BaseModelMixin):
    """
    Agency team member or client viewer account.
    """
    __tablename__ = "users"

    agency_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("agencies.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        SQLEnum(UserRole, native_enum=False, length=50),
        default=UserRole.AGENCY_MEMBER,
        nullable=False,
    )
    # Scoped tenant ID for client_viewer role
    client_tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("tenants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    agency: Mapped[Optional["Agency"]] = relationship("Agency", back_populates="users")
    client_tenant: Mapped[Optional["Tenant"]] = relationship("Tenant", foreign_keys=[client_tenant_id])

    def __repr__(self) -> str:
        return f"<User(id={self.id}, email='{self.email}', role='{self.role}')>"
