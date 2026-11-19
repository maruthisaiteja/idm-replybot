from celery import shared_task
import logging

logger = logging.getLogger(__name__)

@shared_task(name="src.tasks.sync.poll_all_active_locations")
def poll_all_active_locations() -> dict[str, int]:
    """Periodic task: Poll all active locations for reviews across tenants."""
    logger.info("Initiating periodic review poll for active locations...")
    # Polling logic will iterate active locations with random jitter
    return {"status": "success", "locations_polled": 0}

@shared_task(name="src.tasks.sync.sync_single_location")
def sync_single_location(tenant_id: str, location_id: str) -> dict[str, str]:
    """Sync a specific location's reviews on-demand or upon Pub/Sub webhook."""
    logger.info("Syncing reviews for location %s (tenant %s)", location_id, tenant_id)
    return {"status": "success", "location_id": location_id}
