from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional, Union
import uuid

logger = logging.getLogger(__name__)


class MockNotificationRecorder:
    """
    In-memory recorder for dispatched notifications to support assertions in tests.
    """

    def __init__(self) -> None:
        self.notifications: List[Dict[str, Any]] = []

    def record(self, event_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        entry = {
            "id": str(uuid.uuid4()),
            "event_type": event_type,
            "payload": payload,
            "dispatched_at": datetime.now(timezone.utc).isoformat(),
        }
        self.notifications.append(entry)
        return entry

    def get_notifications(
        self, event_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if event_type is None:
            return list(self.notifications)
        return [n for n in self.notifications if n["event_type"] == event_type]

    def clear(self) -> None:
        self.notifications.clear()

    def count(self, event_type: Optional[str] = None) -> int:
        return len(self.get_notifications(event_type))


def mask_sensitive_data(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Mask credentials, tokens, and full review PII in structured logs."""
    masked: Dict[str, Any] = {}
    sensitive_keys = {
        "token", "access_token", "refresh_token", "encrypted_access_token",
        "encrypted_refresh_token", "secret", "password", "api_key", "authorization"
    }
    for k, v in payload.items():
        k_lower = k.lower()
        if any(sk in k_lower for sk in sensitive_keys):
            masked[k] = "[REDACTED_CREDENTIAL]"
        elif k_lower in ("comment", "review_text") and v:
            val_str = str(v)
            if len(val_str) > 25:
                masked[k] = f"{val_str[:25]}... [TRUNCATED_PII]"
            else:
                masked[k] = val_str
        elif isinstance(v, dict):
            masked[k] = mask_sensitive_data(v)
        else:
            masked[k] = v
    return masked


class NotificationDispatcher:
    """
    Central operational notification dispatcher:
    Dispatches alerts via Telegram Bot, Webhooks, and Email.
    Backed by MockNotificationRecorder for test verifications.
    """

    def __init__(
        self, recorder: Optional[MockNotificationRecorder] = None
    ) -> None:
        self.recorder = recorder or MockNotificationRecorder()

    def dispatch(self, event_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Record and dispatch notification across configured channels."""
        logger.info("Dispatching notification [%s]: %s", event_type, mask_sensitive_data(payload))
        entry = self.recorder.record(event_type, payload)
        # In production, dispatch async HTTP to Telegram Bot / Webhooks / Email here
        return entry

    def notify_review_held(
        self,
        review: Any,
        reason: str,
        classification: Optional[Any] = None,
        tenant_id: Optional[Union[str, uuid.UUID]] = None,
    ) -> Dict[str, Any]:
        """Triggered when a review is routed to Hold Queue for manual moderation."""
        tid = tenant_id or getattr(review, "tenant_id", None)
        payload = {
            "tenant_id": str(tid) if tid else None,
            "review_id": str(getattr(review, "id", review)),
            "location_id": str(getattr(review, "location_id", None)),
            "star_rating": getattr(review, "star_rating", None),
            "reviewer_name": getattr(review, "reviewer_display_name", getattr(review, "reviewer_name", None)),
            "reason": reason,
            "risk_flag": getattr(classification, "risk_flag", None),
            "topics": getattr(classification, "topics", []),
        }
        return self.dispatch("review_routed_to_hold", payload)

    def notify_critical_review(
        self,
        review: Any,
        classification: Optional[Any] = None,
        tenant_id: Optional[Union[str, uuid.UUID]] = None,
    ) -> Dict[str, Any]:
        """Triggered when a critical 1-2 star review is received."""
        tid = tenant_id or getattr(review, "tenant_id", None)
        payload = {
            "tenant_id": str(tid) if tid else None,
            "review_id": str(getattr(review, "id", review)),
            "location_id": str(getattr(review, "location_id", None)),
            "star_rating": getattr(review, "star_rating", None),
            "reviewer_name": getattr(review, "reviewer_display_name", getattr(review, "reviewer_name", None)),
            "comment": getattr(review, "comment", None),
            "sentiment": getattr(classification, "sentiment", "negative"),
            "urgency": getattr(classification, "urgency", "critical"),
        }
        return self.dispatch("critical_review_received", payload)

    def notify_token_expired(
        self,
        tenant_id: Union[str, uuid.UUID],
        connection_id: Optional[Union[str, uuid.UUID]] = None,
        reason: str = "Google OAuth token expired or revoked",
    ) -> Dict[str, Any]:
        """Triggered on OAuth token expiry or authentication failure."""
        payload = {
            "tenant_id": str(tenant_id),
            "connection_id": str(connection_id) if connection_id else None,
            "reason": reason,
        }
        return self.dispatch("auth_failure", payload)

    def notify_publish_failure(
        self,
        reply_id: Union[str, uuid.UUID],
        error_message: str,
        tenant_id: Optional[Union[str, uuid.UUID]] = None,
        review_id: Optional[Union[str, uuid.UUID]] = None,
    ) -> Dict[str, Any]:
        """Triggered when an automatic or manual publish fails."""
        payload = {
            "tenant_id": str(tenant_id) if tenant_id else None,
            "reply_id": str(reply_id),
            "review_id": str(review_id) if review_id else None,
            "error": error_message,
        }
        return self.dispatch("publish_failure", payload)

    def notify_quota_error(
        self,
        location_id: Union[str, uuid.UUID],
        error_message: str,
        tenant_id: Optional[Union[str, uuid.UUID]] = None,
        retry_after: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Triggered when GBP quota or rate limit (HTTP 429) is exceeded."""
        payload = {
            "tenant_id": str(tenant_id) if tenant_id else None,
            "location_id": str(location_id),
            "error": error_message,
            "retry_after": retry_after,
        }
        return self.dispatch("quota_error", payload)


# Global singleton instance
notification_service = NotificationDispatcher()


def get_notification_dispatcher() -> NotificationDispatcher:
    return notification_service
