"""
SQLAlchemy 2.0 ORM Models for ReplyPilot.
All tenant-scoped models inherit TenantScopedModelMixin and enforce data isolation boundaries.
"""

from src.core.auth import UserRole
from src.core.database import Base
from src.models.agency import Agency
from src.models.audit_log import AuditLog
from src.models.banned_phrase import BannedPhrase
from src.models.base import GUID, BaseModelMixin, TenantScopedModelMixin
from src.models.classification import Classification
from src.models.edit_pair import EditPair
from src.models.google_connection import GoogleConnection
from src.models.job import Job
from src.models.knowledge_base import KnowledgeBaseEntry
from src.models.location import Location
from src.models.private_feedback import PrivateFeedback
from src.models.qr_campaign import QRCampaign
from src.models.reply import Reply
from src.models.review import Review
from src.models.tenant import Tenant
from src.models.types import (
    BannedPhraseMatchType,
    EmojiPolicy,
    JobStatus,
    ReplyStatus,
    ReviewStatus,
    Sentiment,
    Urgency,
    VectorType,
)
from src.models.user import User
from src.models.voice import VoiceProfile, VoiceSample

__all__ = [
    "Base",
    "BaseModelMixin",
    "TenantScopedModelMixin",
    "GUID",
    "ReviewStatus",
    "ReplyStatus",
    "UserRole",
    "Sentiment",
    "Urgency",
    "JobStatus",
    "BannedPhraseMatchType",
    "EmojiPolicy",
    "VectorType",
    "Agency",
    "User",
    "Tenant",
    "GoogleConnection",
    "Location",
    "Review",
    "Classification",
    "Reply",
    "VoiceProfile",
    "VoiceSample",
    "EditPair",
    "BannedPhrase",
    "KnowledgeBaseEntry",
    "AuditLog",
    "Job",
    "QRCampaign",
    "PrivateFeedback",
]
