import logging
from typing import TYPE_CHECKING, Any

from celery import shared_task

if TYPE_CHECKING:
    from src.core.database import SyncSessionLocal
    from src.models.location import Location
    from src.services.google_service import get_google_client
    from src.services.ingestion_service import IngestionService
else:
    try:
        from src.core.database import SyncSessionLocal
        from src.models.location import Location
        from src.services.google_service import get_google_client
        from src.services.ingestion_service import IngestionService
    except ImportError:
        from apps.api.src.core.database import SyncSessionLocal
        from apps.api.src.models.location import Location
        from apps.api.src.services.google_service import get_google_client
        from apps.api.src.services.ingestion_service import IngestionService

logger = logging.getLogger(__name__)


@shared_task(name="src.tasks.sync.poll_all_active_locations")
def poll_all_active_locations() -> dict[str, Any]:
    """Periodic task: Poll all active locations for reviews across tenants and orchestrate replies."""
    logger.info("Initiating periodic review poll for active locations...")
    db = SyncSessionLocal()
    polled = 0
    errors = []
    try:
        locations = db.query(Location).filter(Location.is_active.is_(True)).all()
        service = IngestionService(get_google_client())
        for loc in locations:
            try:
                service.backfill_location(location_id=loc.id, db=db, orchestrate_unreplied=True)
                polled += 1
            except Exception as exc:
                logger.warning("Periodic poll failed for location %s: %s", loc.id, exc)
                errors.append({"location_id": str(loc.id), "error": str(exc)})
                db.rollback()
        return {"status": "success", "locations_polled": polled, "errors": errors}
    finally:
        db.close()


@shared_task(name="src.tasks.sync.sync_single_location")
def sync_single_location(tenant_id: str, location_id: str) -> dict[str, Any]:
    """Sync a specific location's reviews on-demand or upon Pub/Sub webhook."""
    logger.info("Syncing reviews for location %s (tenant %s)", location_id, tenant_id)
    db = SyncSessionLocal()
    try:
        service = IngestionService(get_google_client())
        return service.backfill_location(location_id=location_id, db=db, orchestrate_unreplied=True)
    finally:
        db.close()
