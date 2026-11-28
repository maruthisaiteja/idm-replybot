import logging
import random
import time
import uuid
from typing import TYPE_CHECKING, Any

from celery import shared_task
from replypilot_google.client_interface import GoogleRateLimitError

if TYPE_CHECKING:
    from src.core.database import SyncSessionLocal
    from src.models.location import Location
    from src.models.types import ReviewStatus
    from src.services.google_service import get_google_client
    from src.services.ingestion_service import IngestionService
else:
    try:
        from src.core.database import SyncSessionLocal
        from src.models.location import Location
        from src.models.types import ReviewStatus
        from src.services.google_service import get_google_client
        from src.services.ingestion_service import IngestionService
    except ImportError:
        from apps.api.src.core.database import SyncSessionLocal
        from apps.api.src.models.location import Location
        from apps.api.src.models.types import ReviewStatus
        from apps.api.src.services.google_service import get_google_client
        from apps.api.src.services.ingestion_service import IngestionService

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    name="replypilot.tasks.ingestion.poll_location_reviews",
    max_retries=5,
    default_retry_delay=30,
)
def poll_location_reviews(
    self,
    location_id: str,
    tenant_id: str | None = None,
    jitter_max_seconds: float = 0.0,
) -> dict[str, Any]:
    """
    Celery task: Periodic review polling for a single location.
    - Applies randomized jitter to avoid thundering herd spikes.
    - On HTTP 429 (GoogleRateLimitError), applies exponential backoff retry.
    """
    if jitter_max_seconds > 0:
        sleep_duration = random.uniform(0.1, jitter_max_seconds)
        logger.info("Applying jitter delay of %.2fs before polling location %s", sleep_duration, location_id)
        time.sleep(sleep_duration)

    logger.info("Initiating review poll for location %s (tenant: %s)", location_id, tenant_id)
    db = SyncSessionLocal()
    try:
        service = IngestionService(get_google_client())
        result = service.backfill_location(location_id=location_id, db=db)
        logger.info("Successfully polled location %s: %s", location_id, result)
        return result
    except GoogleRateLimitError as exc:
        retry_count = self.request.retries
        backoff_countdown = min(30 * (2 ** retry_count), 300)
        logger.warning(
            "HTTP 429 Google rate limit encountered while polling location %s. Retry %d/5 in %ds",
            location_id,
            retry_count + 1,
            backoff_countdown,
        )
        raise self.retry(exc=exc, countdown=backoff_countdown) from exc
    except Exception as exc:
        logger.error("Error polling reviews for location %s: %s", location_id, exc)
        db.rollback()
        raise
    finally:
        db.close()


@shared_task(
    bind=True,
    name="replypilot.tasks.ingestion.backfill_location_reviews",
    max_retries=3,
    default_retry_delay=30,
)
def backfill_location_reviews(
    self,
    location_id: str,
    tenant_id: str | None = None,
) -> dict[str, Any]:
    """
    Celery task: Historical backfill triggered upon location connect.
    Ingests all existing reviews, extracts voice samples from owner replies,
    and marks location sync_status='synced'.
    """
    logger.info("Starting Celery historical backfill for location %s", location_id)
    db = SyncSessionLocal()
    try:
        service = IngestionService(get_google_client())
        result = service.backfill_location(location_id=location_id, db=db)
        logger.info("Historical backfill completed for location %s: %s", location_id, result)
        return result
    except GoogleRateLimitError as exc:
        retry_count = self.request.retries
        backoff_countdown = min(30 * (2 ** retry_count), 300)
        logger.warning(
            "Rate limit during backfill for location %s. Retrying in %ds (attempt %d)",
            location_id,
            backoff_countdown,
            retry_count + 1,
        )
        raise self.retry(exc=exc, countdown=backoff_countdown) from exc
    except Exception as exc:
        logger.exception("Historical backfill failed for location %s: %s", location_id, exc)
        db.rollback()
        raise
    finally:
        db.close()


@shared_task(
    bind=True,
    name="replypilot.tasks.ingestion.process_pubsub_event",
    max_retries=3,
)
def process_pubsub_event(
    self,
    location_id: str,
    review_data: dict[str, Any],
    event_type: str = "NEW_REVIEW",
) -> dict[str, Any]:
    """
    Celery task: Asynchronously process an incoming Google Cloud Pub/Sub
    review notification event.
    """
    logger.info(
        "Processing async Pub/Sub event for location %s (event_type=%s, review_id=%s)",
        location_id,
        event_type,
        review_data.get("reviewId"),
    )
    db = SyncSessionLocal()
    try:
        loc_uuid = uuid.UUID(str(location_id))
        location = db.query(Location).filter(Location.id == loc_uuid).first()
        if not location:
            logger.warning("Location %s not found for Pub/Sub event processing", location_id)
            return {"status": "ignored", "reason": "location_not_found"}

        service = IngestionService(get_google_client())
        review, action = service.ingest_review(
            db=db,
            location=location,
            review_data=review_data,
            event_type=event_type,
        )
        if action in ["created", "updated"] and review.status not in [ReviewStatus.ALREADY_REPLIED, ReviewStatus.HELD]:
            if TYPE_CHECKING:
                from src.services.pipeline_orchestrator import get_pipeline_orchestrator
            else:
                try:
                    from src.services.pipeline_orchestrator import get_pipeline_orchestrator
                except ImportError:
                    from apps.api.src.services.pipeline_orchestrator import (
                        get_pipeline_orchestrator,
                    )
            try:
                orchestrator = get_pipeline_orchestrator()
                orchestrator.orchestrate_review(review, db=db)
            except Exception as exc:
                logger.warning("Pipeline orchestration failed in async task for review %s: %s", review.id, exc)

        db.commit()

        logger.info(
            "Pub/Sub async processing complete for review %s: action=%s, status=%s",
            review.id,
            action,
            review.status.value,
        )
        return {
            "status": "success",
            "action": action,
            "review_id": str(review.id),
            "review_status": review.status.value,
        }
    except Exception as exc:
        logger.exception("Error processing async Pub/Sub event for location %s: %s", location_id, exc)
        db.rollback()
        raise
    finally:
        db.close()
