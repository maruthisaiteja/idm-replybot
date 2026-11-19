from typing import Optional
from sqlalchemy import Boolean, Enum as SQLEnum, String
from sqlalchemy.orm import Mapped, mapped_column
from src.core.database import Base
from src.models.base import TenantScopedModelMixin
from src.models.types import BannedPhraseMatchType

class BannedPhrase(Base, TenantScopedModelMixin):
    """
    Words, phrases, or forbidden promises prohibited in generated replies.
    """
    __tablename__ = "banned_phrases"

    phrase: Mapped[str] = mapped_column(String(255), nullable=False)
    match_type: Mapped[BannedPhraseMatchType] = mapped_column(
        SQLEnum(BannedPhraseMatchType, native_enum=False, length=50),
        default=BannedPhraseMatchType.CONTAINS,
        nullable=False,
    )
    replacement: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    def __repr__(self) -> str:
        return f"<BannedPhrase(id={self.id}, phrase='{self.phrase}', match_type='{self.match_type}')>"
