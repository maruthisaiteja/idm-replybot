from enum import Enum
import json
from typing import Any, List, Optional
from sqlalchemy import JSON, TypeDecorator
from sqlalchemy.dialects.postgresql import ARRAY, FLOAT

try:
    from pgvector.sqlalchemy import Vector as PGVector
    HAS_PGVECTOR = True
except ImportError:
    HAS_PGVECTOR = False

class ReviewStatus(str, Enum):
    NEW = "new"
    CLASSIFIED = "classified"
    GENERATED = "generated"
    GATED = "gated"
    SCHEDULED = "scheduled"
    PUBLISHED = "published"
    HELD = "held"
    FAILED = "failed"
    ALREADY_REPLIED = "already_replied"
    SKIPPED = "skipped"

class ReplyStatus(str, Enum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    PUBLISHED = "published"
    HELD = "held"
    FAILED = "failed"
    SKIPPED = "skipped"

class Sentiment(str, Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"

class Urgency(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class BannedPhraseMatchType(str, Enum):
    EXACT = "exact"
    CONTAINS = "contains"
    REGEX = "regex"

class EmojiPolicy(str, Enum):
    NEVER = "never"
    MINIMAL = "minimal"
    ENCOURAGED = "encouraged"

class VectorType(TypeDecorator):
    """
    Cross-dialect Vector column type.
    Maps to native pgvector Vector on PostgreSQL,
    and falls back to JSON float list on SQLite / non-Postgres engines.
    """
    impl = JSON
    cache_ok = True

    def __init__(self, dim: int = 1536, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.dim = dim

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql" and HAS_PGVECTOR:
            return dialect.type_descriptor(PGVector(self.dim))
        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value: Optional[List[float]], dialect) -> Any:
        if value is None:
            return None
        if dialect.name == "postgresql" and HAS_PGVECTOR:
            return value
        return value

    def process_result_value(self, value: Any, dialect) -> Optional[List[float]]:
        if value is None:
            return None
        if isinstance(value, list):
            return [float(x) for x in value]
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
                if isinstance(parsed, list):
                    return [float(x) for x in parsed]
            except Exception:
                pass
        return value
