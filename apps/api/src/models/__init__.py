"""
SQLAlchemy 2.0 ORM Models for ReplyPilot.
All tenant-scoped models inherit TenantScopedModelMixin and enforce data isolation boundaries.
"""

from src.core.database import Base
from src.models.base import BaseModelMixin, TenantScopedModelMixin, GUID
from src.models.types import (
    ReviewStatus,
    ReplyStatus,
    Sentiment,
    Urgency,
    JobStatus,
    BannedPhraseMatchType,
    EmojiPolicy,
    VectorType,
)
from src.core.auth import UserRole

from src.models.agency import Agency
from src.models.user import User
from src.models.tenant import Tenant
from src.models.google_connection import GoogleConnection
from src.models.location import Location
from src.models.review import Review
from src.models.classification import Classification
from src.models.reply import Reply
from src.models.voice import VoiceProfile, VoiceSample
from src.models.edit_pair import EditPair
from src.models.banned_phrase import BannedPhrase
from src.models.knowledge_base import KnowledgeBaseEntry
from src.models.audit_log import AuditLog
from src.models.job import Job
from src.models.qr_campaign import QRCampaign
from src.models.private_feedback import PrivateFeedback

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
