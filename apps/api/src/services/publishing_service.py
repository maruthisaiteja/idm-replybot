from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional, Union
import uuid

from sqlalchemy.orm import Session

from replypilot_google.client_interface import (
    IGoogleBusinessProfileClient,
    GoogleAPIError,
    GoogleAuthError,
    GoogleNotFoundError,
    GoogleRateLimitError,
)
from src.models.google_connection import GoogleConnection
from src.models.location import Location
from src.models.reply import Reply
from src.models.review import Review
from src.models.types import ReplyStatus, ReviewStatus
from src.services.google_service import GoogleService, get_google_client
from src.services.kill_switch_service import KillSwitchService, get_kill_switch_service
from src.services.notification_service import NotificationDispatcher, get_notification_dispatcher
from src.services.review_status_machine import ReviewStatusMachine

logger = logging.getLogger(__name__)


class PublishingService:
    """
    Publishing Service responsible for:
    - Publishing scheduled / approved replies to Google Business Profile via updateReply API.
    - Idempotency: handles 'already replied' or duplicate replies safely.
    - Rate limit & 5xx retry handling.
    - Enforcing kill switches (global and tenant-scoped).
    - Deleting review replies on Google Business Profile.
    - Status transitions and audit logging.
    """

    def __init__(
        self,
        client: Optional[IGoogleBusinessProfileClient] = None,
        google_service: Optional[GoogleService] = None,
        kill_switch: Optional[KillSwitchService] = None,
        notification_dispatcher: Optional[NotificationDispatcher] = None,
    ) -> None:
        self.client = client or get_google_client()
        self.google_service = google_service or GoogleService(self.client)
        self.kill_switch = kill_switch or get_kill_switch_service()
        self.notifications = notification_dispatcher or get_notification_dispatcher()

    def _extract_location_id_suffix(self, google_location_id: str) -> str:
        """Extract clean location ID suffix from full resource path."""
        if "locations/" in google_location_id:
            return google_location_id.split("locations/")[-1]
        return google_location_id

    def publish_reply(
        self,
        reply_id: Union[str, uuid.UUID],
        db: Session,
        force: bool = False,
    ) -> Dict[str, Any]:
        """
        Publish a single reply to Google Business Profile.
        Guarantees:
        - Checks global & tenant kill-switch prior to dispatch.
        - Idempotency: already existing replies on Google treated as success.
        - Handles 429 quota errors and 5xx API errors with appropriate notifications.
        - Updates Reply and Review status to PUBLISHED upon completion.
        """
        reply_uuid = uuid.UUID(str(reply_id))
        reply = db.query(Reply).filter(Reply.id == reply_uuid).first()
        if not reply:
            raise ValueError(f"Reply with ID {reply_id} not found")

        # 1. Kill-Switch Check
        if self.kill_switch.is_global_halted():
            logger.warning("Global kill switch active. Halting publish for reply %s", reply_id)
            return {
                "status": "halted",
                "reason": "global_kill_switch",
                "reply_id": str(reply.id),
            }

        if self.kill_switch.is_tenant_halted(reply.tenant_id):
            logger.warning(
                "Tenant kill switch active for tenant %s. Halting publish for reply %s",
                reply.tenant_id,
                reply_id,
            )
            return {
                "status": "halted",
                "reason": "tenant_kill_switch",
                "tenant_id": str(reply.tenant_id),
                "reply_id": str(reply.id),
            }

        # 2. Status verification
        if not force and reply.status not in [ReplyStatus.SCHEDULED, ReplyStatus.DRAFT, ReplyStatus.HELD]:
            logger.info("Reply %s already in status %s. Skipping publish.", reply.id, reply.status)
            return {
                "status": "skipped",
                "reason": f"current_status_{reply.status.value}",
                "reply_id": str(reply.id),
            }

        review = db.query(Review).filter(Review.id == reply.review_id).first()
        if not review:
            raise ValueError(f"Parent Review for reply {reply_id} not found")

        location = db.query(Location).filter(Location.id == review.location_id).first()
        if not location:
            raise ValueError(f"Location for review {review.id} not found")

        connection = (
            db.query(GoogleConnection)
            .filter(GoogleConnection.id == location.google_connection_id)
            .first()
        )
        if not connection:
            raise ValueError(f"GoogleConnection for location {location.id} not found")

        # 3. Retrieve valid access token
        try:
            access_token = self.google_service.get_valid_access_token(connection, db)
        except GoogleAuthError as exc:
            logger.error("Authentication error while publishing reply %s: %s", reply.id, exc)
            self.notifications.notify_token_expired(
                tenant_id=reply.tenant_id,
                connection_id=connection.id,
                reason=str(exc),
            )
            reply.status = ReplyStatus.FAILED
            db.commit()
            raise

        # 4. Call Google Business Profile update_reply API
        acc_id = connection.google_account_id
        loc_id = self._extract_location_id_suffix(location.google_location_id)
        rev_id = review.google_review_id

        try:
            result = self.client.update_reply(
                access_token=access_token,
                account_id=acc_id,
                location_id=loc_id,
                review_id=rev_id,
                reply_text=reply.reply_text,
            )
            logger.info("Successfully updated reply on GBP: %s", result)
        except GoogleRateLimitError as exc:
            logger.warning("HTTP 429 Google rate limit when publishing reply %s: %s", reply.id, exc)
            self.notifications.notify_quota_error(
                location_id=location.id,
                error_message=str(exc),
                tenant_id=reply.tenant_id,
                retry_after=getattr(exc, "retry_after_seconds", 60),
            )
            raise
        except GoogleAPIError as exc:
            # Idempotency check: "reply already exists" or duplicate reply on Google
            err_msg = str(exc).lower()
            if "already exists" in err_msg or "already_replied" in err_msg or "already replied" in err_msg:
                logger.info("GBP indicates reply already exists for review %s. Treating as published.", rev_id)
                result = {"comment": reply.reply_text, "status": "already_exists"}
            else:
                logger.error("Google API error publishing reply %s: %s", reply.id, exc)
                self.notifications.notify_publish_failure(
                    reply_id=reply.id,
                    error_message=str(exc),
                    tenant_id=reply.tenant_id,
                    review_id=review.id,
                )
                reply.status = ReplyStatus.FAILED
                db.commit()
                raise
        except Exception as exc:
            logger.exception("Unexpected error publishing reply %s: %s", reply.id, exc)
            self.notifications.notify_publish_failure(
                reply_id=reply.id,
                error_message=str(exc),
                tenant_id=reply.tenant_id,
                review_id=review.id,
            )
            reply.status = ReplyStatus.FAILED
            db.commit()
            raise

        # 5. Success status transitions
        now = datetime.now(timezone.utc)
        reply.status = ReplyStatus.PUBLISHED
        reply.published_at = now
        reply.google_reply_id = rev_id  # GBP uses review_id as reply key

        ReviewStatusMachine.transition(
            review=review,
            target_status=ReviewStatus.PUBLISHED,
            reason="Reply published to Google Business Profile",
            db=db,
        )

        db.commit()

        logger.info(
            "Reply %s published successfully for review %s at %s",
            reply.id,
            review.id,
            now.isoformat(),
        )

        return {
            "status": "published",
            "reply_id": str(reply.id),
            "review_id": str(review.id),
            "published_at": now.isoformat(),
        }

    def delete_reply(
        self,
        reply_id: Union[str, uuid.UUID],
        db: Session,
    ) -> Dict[str, Any]:
        """
        Delete a published reply on Google Business Profile and update status.
        """
        reply_uuid = uuid.UUID(str(reply_id))
        reply = db.query(Reply).filter(Reply.id == reply_uuid).first()
        if not reply:
            raise ValueError(f"Reply with ID {reply_id} not found")

        review = db.query(Review).filter(Review.id == reply.review_id).first()
        if not review:
            raise ValueError(f"Parent Review for reply {reply_id} not found")

        location = db.query(Location).filter(Location.id == review.location_id).first()
        if not location:
            raise ValueError(f"Location for review {review.id} not found")

        connection = (
            db.query(GoogleConnection)
            .filter(GoogleConnection.id == location.google_connection_id)
            .first()
        )
        if not connection:
            raise ValueError(f"GoogleConnection for location {location.id} not found")

        access_token = self.google_service.get_valid_access_token(connection, db)
        acc_id = connection.google_account_id
        loc_id = self._extract_location_id_suffix(location.google_location_id)
        rev_id = review.google_review_id

        deleted = self.client.delete_reply(
            access_token=access_token,
            account_id=acc_id,
            location_id=loc_id,
            review_id=rev_id,
        )

        reply.status = ReplyStatus.DRAFT
        reply.published_at = None

        ReviewStatusMachine.transition(
            review=review,
            target_status=ReviewStatus.HELD,
            reason="Reply deleted on Google Business Profile; review reset to HELD",
            db=db,
        )
        db.commit()

        logger.info("Deleted GBP reply %s for review %s", reply.id, review.id)
        return {
            "status": "deleted",
            "reply_id": str(reply.id),
            "review_id": str(review.id),
            "deleted_on_google": deleted,
        }

    def publish_scheduled_replies(
        self,
        db: Session,
        cutoff_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Periodic worker scan:
        Finds all replies with status="scheduled" and scheduled_at <= cutoff_time (default now).
        Publishes each eligible reply while checking kill switches and handling errors defensively.
        """
        if self.kill_switch.is_global_halted():
            logger.warning("Periodic publish scan: Global kill switch is ACTIVE. Aborting all publishing.")
            return {
                "status": "halted",
                "reason": "global_kill_switch",
                "published_count": 0,
                "failed_count": 0,
                "skipped_count": 0,
            }

        cutoff = cutoff_time or datetime.now(timezone.utc)
        if cutoff.tzinfo is None:
            cutoff = cutoff.replace(tzinfo=timezone.utc)

        due_replies = (
            db.query(Reply)
            .filter(
                Reply.status == ReplyStatus.SCHEDULED,
                Reply.scheduled_for <= cutoff,
            )
            .order_by(Reply.scheduled_for.asc())
            .all()
        )

        logger.info("Found %d scheduled replies due for publishing (cutoff: %s)", len(due_replies), cutoff)

        published_count = 0
        failed_count = 0
        skipped_count = 0

        for reply in due_replies:
            # Check tenant-specific kill switch
            if self.kill_switch.is_tenant_halted(reply.tenant_id):
                logger.warning(
                    "Skipping reply %s because Tenant %s kill switch is ACTIVE",
                    reply.id,
                    reply.tenant_id,
                )
                skipped_count += 1
                continue

            try:
                result = self.publish_reply(reply_id=reply.id, db=db)
                if result.get("status") == "published":
                    published_count += 1
                elif result.get("status") == "halted":
                    skipped_count += 1
                else:
                    skipped_count += 1
            except Exception as exc:
                failed_count += 1
                logger.error("Failed to publish scheduled reply %s: %s", reply.id, exc)

        return {
            "status": "success",
            "total_due": len(due_replies),
            "published_count": published_count,
            "failed_count": failed_count,
            "skipped_count": skipped_count,
        }


# Global singleton instance
publishing_service = PublishingService()


def get_publishing_service() -> PublishingService:
    return publishing_service
