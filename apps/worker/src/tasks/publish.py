import logging
from typing import TYPE_CHECKING, Any

from celery import shared_task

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


@shared_task(name="src.tasks.publish.publish_scheduled_replies")
def publish_scheduled_replies() -> dict[str, Any]:
    """Scan database for replies due for publishing within local active hours."""
    logger.info("Scanning for replies ready to be published...")
    db = SyncSessionLocal()
    try:
        service = get_publishing_service()
        return service.publish_scheduled_replies(db=db)
    finally:
        db.close()


@shared_task(name="src.tasks.publish.dispatch_reply")
def dispatch_reply(tenant_id: str, reply_id: str) -> dict[str, Any]:
    """Publish a single approved/scheduled reply to Google Business Profile."""
    logger.info("Publishing reply %s for tenant %s", reply_id, tenant_id)
    db = SyncSessionLocal()
    try:
        service = get_publishing_service()
        return service.publish_reply(reply_id=reply_id, db=db)
    finally:
        db.close()
