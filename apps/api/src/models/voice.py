from typing import TYPE_CHECKING, List, Optional
import uuid
from sqlalchemy import Boolean, Enum as SQLEnum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.core.database import Base
from src.models.base import TenantScopedModelMixin, GUID
from src.models.types import EmojiPolicy, VectorType

if TYPE_CHECKING:
    from src.models.tenant import Tenant
    from src.models.location import Location

class VoiceProfile(Base, TenantScopedModelMixin):
    """
    Brand voice and tone configuration per tenant or specific location.
    """
    __tablename__ = "voice_profiles"

    location_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(),
        ForeignKey("locations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    tone: Mapped[str] = mapped_column(String(255), default="warm, authentic, professional", nullable=False)
    formality_level: Mapped[int] = mapped_column(Integer, default=3, nullable=False)  # 1 (casual) to 5 (formal)
    emoji_policy: Mapped[EmojiPolicy] = mapped_column(
        SQLEnum(EmojiPolicy, native_enum=False, length=50),
        default=EmojiPolicy.MINIMAL,
        nullable=False,
    )
    sign_off_phrase: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    special_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="voice_profiles")
    location: Mapped[Optional["Location"]] = relationship("Location", back_populates="voice_profiles")
    samples: Mapped[List["VoiceSample"]] = relationship(
        "VoiceSample", back_populates="voice_profile", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<VoiceProfile(id={self.id}, name='{self.name}', tenant_id={self.tenant_id})>"

class VoiceSample(Base, TenantScopedModelMixin):
    """
    Exemplary review-and-response pair used for few-shot prompt injection.
    """
    __tablename__ = "voice_samples"

    voice_profile_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("voice_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sample_review_text: Mapped[str] = mapped_column(Text, nullable=False)
    sample_reply_text: Mapped[str] = mapped_column(Text, nullable=False)
    star_rating: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    source: Mapped[Optional[str]] = mapped_column(String(50), default="manual", nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    
    # Vector embedding of the sample review for dynamic RAG few-shot retrieval
    embedding: Mapped[Optional[List[float]]] = mapped_column(VectorType(1536), nullable=True)

    # Relationships
    voice_profile: Mapped["VoiceProfile"] = relationship("VoiceProfile", back_populates="samples")

    def __repr__(self) -> str:
        return f"<VoiceSample(id={self.id}, rating={self.star_rating}, profile_id={self.voice_profile_id})>"
