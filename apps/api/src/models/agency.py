from typing import TYPE_CHECKING, Any, Dict, List
from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.core.database import Base
from src.models.base import BaseModelMixin

if TYPE_CHECKING:
    from src.models.tenant import Tenant
    from src.models.user import User

class Agency(Base, BaseModelMixin):
    """
    Top-level marketing / SEO agency managing multiple client tenants.
    """
    __tablename__ = "agencies"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    settings: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    # Relationships
    users: Mapped[List["User"]] = relationship(
        "User", back_populates="agency", cascade="all, delete-orphan"
    )
    tenants: Mapped[List["Tenant"]] = relationship(
        "Tenant", back_populates="agency", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Agency(id={self.id}, name='{self.name}', slug='{self.slug}')>"
