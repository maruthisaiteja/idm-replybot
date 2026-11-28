import logging
from typing import TYPE_CHECKING, Any

from celery import shared_task
from replypilot_google.client_interface import GoogleRateLimitError

if TYPE_CHECKING:
    from src.core.database import SyncSessionLocal
    from src.services.publishing_service import get_publishing_service
else:
    try:
        from src.core.database import SyncSessionLocal
        from src.services.publishing_service import get_publishing_service
    except ImportError:
        from apps.api.src.core.database import SyncSessionLocal
        from apps.api.src.services.publishing_service import get_publishing_service

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    name="src.tasks.publishing_tasks.check_and_publish_scheduled_replies",
    max_retries=3,
    default_retry_delay=60,
)
def check_and_publish_scheduled_replies(self) -> dict[str, Any]:
    """
    Periodic Celery task:
    Scans database for replies in status='scheduled' whose scheduled_at <= now().
    Invokes PublishingService.publish_scheduled_replies.
    Retries on rate limit or transient errors with exponential backoff.
    """
    logger.info("Executing periodic Celery task: check_and_publish_scheduled_replies")
    db = SyncSessionLocal()
    try:
        service = get_publishing_service()
        result = service.publish_scheduled_replies(db=db)
        logger.info("Periodic publish task completed: %s", result)
        return result
    except GoogleRateLimitError as exc:
        retry_count = self.request.retries
        backoff_countdown = min(60 * (2 ** retry_count), 600)
        logger.warning(
            "Rate limit during publish task. Retrying in %ds (attempt %d)",
            backoff_countdown,
            retry_count + 1,
        )
        raise self.retry(exc=exc, countdown=backoff_countdown) from exc
    except Exception as exc:
        logger.exception("Publish scheduled replies task failed: %s", exc)
        db.rollback()
        raise
    finally:
        db.close()


@shared_task(
    bind=True,
    name="src.tasks.publishing_tasks.publish_single_reply",
    max_retries=5,
    default_retry_delay=30,
)
def publish_single_reply(
    self,
    reply_id: str,
    force: bool = False,
) -> dict[str, Any]:
    """
    Celery task: Publish a specific reply immediately.
    """
    logger.info("Executing Celery publish_single_reply for reply %s (force=%s)", reply_id, force)
    db = SyncSessionLocal()
    try:
        service = get_publishing_service()
        result = service.publish_reply(reply_id=reply_id, db=db, force=force)
        return result
    except GoogleRateLimitError as exc:
        retry_count = self.request.retries
        backoff = min(30 * (2 ** retry_count), 300)
        logger.warning("Rate limit on single publish. Retrying in %ds", backoff)
        raise self.retry(exc=exc, countdown=backoff) from exc
    except Exception as exc:
        logger.exception("Failed to publish reply %s: %s", reply_id, exc)
        db.rollback()
        raise
    finally:
        db.close()
