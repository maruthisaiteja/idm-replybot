import logging
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from replypilot_google.client_interface import GoogleAPIError, GoogleAuthError, GoogleRateLimitError
from sqlalchemy.orm import Session
from src.core.database import get_sync_db
from src.core.tenant import get_current_tenant_id
from src.models.location import Location
from src.models.tenant import Tenant
from src.services.google_service import get_google_client
from src.services.ingestion_service import IngestionService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="", tags=["Location Management"])


class LocationUpdatePayload(BaseModel):
    tenant_id: uuid.UUID | None = None
    is_active: bool | None = None
    sync_status: str | None = None
    name: str | None = None
    store_code: str | None = None
    timezone: str | None = None


def _format_location(loc: Location) -> dict[str, Any]:
    return {
        "id": str(loc.id),
        "tenant_id": str(loc.tenant_id),
        "google_connection_id": str(loc.google_connection_id),
        "google_location_id": loc.google_location_id,
        "name": loc.name,
        "store_code": loc.store_code,
        "address": loc.address,
        "phone_number": loc.phone_number,
        "timezone": loc.timezone,
        "is_active": loc.is_active,
        "sync_status": loc.sync_status,
        "last_synced_at": loc.last_synced_at.isoformat() if loc.last_synced_at else None,
        "review_count": loc.review_count,
        "average_rating": loc.average_rating,
    }


@router.get("/locations")
async def list_locations(
    tenant_id: uuid.UUID | None = Query(None, description="Optional tenant ID to filter locations"),
    db: Session = Depends(get_sync_db),
):
    """
    List discovered locations for the current or specified tenant.
    """
    effective_tenant_id = tenant_id or get_current_tenant_id()
    query = db.query(Location)
    if effective_tenant_id:
        query = query.filter(Location.tenant_id == effective_tenant_id)

    locations = query.order_by(Location.name.asc()).all()
    return [_format_location(loc) for loc in locations]


@router.patch("/locations/{id}")
async def update_location(
    id: uuid.UUID,
    payload: LocationUpdatePayload,
    db: Session = Depends(get_sync_db),
):
    """
    Update location:
    - Map location to another tenant
    - Update `is_active`, `sync_status`, `name`, `store_code`, `timezone`
    """
    location = db.query(Location).filter(Location.id == id).first()
    if not location:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Location with ID '{id}' not found",
        )

    # If re-mapping to a new tenant, verify tenant exists
    if payload.tenant_id is not None:
        target_tenant = db.query(Tenant).filter(Tenant.id == payload.tenant_id).first()
        if not target_tenant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Target tenant with ID '{payload.tenant_id}' not found",
            )
        location.tenant_id = payload.tenant_id

    if payload.is_active is not None:
        location.is_active = payload.is_active

    if payload.sync_status is not None:
        location.sync_status = payload.sync_status

    if payload.name is not None:
        location.name = payload.name

    if payload.store_code is not None:
        location.store_code = payload.store_code

    if payload.timezone is not None:
        location.timezone = payload.timezone

    db.add(location)
    db.commit()
    db.refresh(location)

    logger.info("Updated location %s: %s", location.id, payload.model_dump(exclude_unset=True))
    return _format_location(location)


@router.post("/locations/{id}/sync")
async def sync_location_reviews(
    id: uuid.UUID,
    orchestrate: bool = Query(True, description="Automatically classify and generate/schedule AI replies for unreplied reviews"),
    db: Session = Depends(get_sync_db),
):
    """
    On-demand review sync from Google Business Profile for a location.
    Discovers real account/location IDs if still on fallback and triggers AI reply orchestration.
    """
    service = IngestionService(get_google_client())
    try:
        return service.backfill_location(location_id=id, db=db, orchestrate_unreplied=orchestrate)
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(val_err)) from val_err
    except GoogleAuthError as auth_err:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"message": str(auth_err), "reconnect_required": True},
        ) from auth_err
    except GoogleRateLimitError as rate_err:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"message": str(rate_err), "quota_zero_blocked": True},
        ) from rate_err
    except GoogleAPIError as api_err:
        raise HTTPException(
            status_code=api_err.status_code if api_err.status_code >= 400 else 502,
            detail={"message": str(api_err), "api_error": True},
        ) from api_err
