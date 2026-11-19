import logging
from typing import Any, Dict, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.core.database import get_sync_db
from src.models.tenant import Tenant
from src.services.scheduler_service import get_scheduler_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="", tags=["Tenant Policies"])


class PolicySchema(BaseModel):
    tenant_id: str
    mode: str = "auto_all"
    min_delay_hours: float = 1.0
    max_delay_hours: float = 8.0
    active_hours_start: int = 8
    active_hours_end: int = 21
    daily_reply_cap: int = 50
    burst_limit: int = 5


class PolicyUpdatePayload(BaseModel):
    mode: Optional[str] = Field(None, description="'auto_all', 'auto_positive_only', or 'approve_all'")
    min_delay_hours: Optional[float] = Field(None, ge=0.0)
    max_delay_hours: Optional[float] = Field(None, ge=0.0)
    active_hours_start: Optional[int] = Field(None, ge=0, le=23)
    active_hours_end: Optional[int] = Field(None, ge=1, le=24)
    daily_reply_cap: Optional[int] = Field(None, ge=1)
    burst_limit: Optional[int] = Field(None, ge=1)


def _get_tenant_or_404(tenant_id: uuid.UUID, db: Session) -> Tenant:
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tenant '{tenant_id}' not found",
        )
    return tenant


@router.get("/tenants/{id}/policy", response_model=PolicySchema)
async def get_tenant_policy(
    id: uuid.UUID,
    db: Session = Depends(get_sync_db),
):
    """
    Get publishing and operational policy settings for a specific tenant.
    """
    tenant = _get_tenant_or_404(id, db)
    scheduler = get_scheduler_service()
    policy = scheduler.extract_policy(tenant)
    return PolicySchema(
        tenant_id=str(tenant.id),
        mode=policy["mode"],
        min_delay_hours=policy["min_delay_hours"],
        max_delay_hours=policy["max_delay_hours"],
        active_hours_start=policy["active_hours_start"],
        active_hours_end=policy["active_hours_end"],
        daily_reply_cap=policy["daily_reply_cap"],
        burst_limit=policy["burst_limit"],
    )


@router.put("/tenants/{id}/policy", response_model=PolicySchema)
async def update_tenant_policy(
    id: uuid.UUID,
    payload: PolicyUpdatePayload,
    db: Session = Depends(get_sync_db),
):
    """
    Update publishing policy and operational settings for a tenant.
    """
    tenant = _get_tenant_or_404(id, db)
    current_settings = dict(tenant.settings or {})

    if payload.mode is not None:
        valid_modes = {"auto_all", "auto_positive_only", "approve_all"}
        if payload.mode not in valid_modes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid mode '{payload.mode}'. Must be one of {valid_modes}",
            )
        current_settings["mode"] = payload.mode

    if payload.min_delay_hours is not None:
        current_settings["min_delay_hours"] = payload.min_delay_hours
        current_settings["delay_window_hours_min"] = payload.min_delay_hours

    if payload.max_delay_hours is not None:
        current_settings["max_delay_hours"] = payload.max_delay_hours
        current_settings["delay_window_hours_max"] = payload.max_delay_hours

    min_delay = current_settings.get("min_delay_hours", 1.0)
    max_delay = current_settings.get("max_delay_hours", 8.0)
    if max_delay < min_delay:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="max_delay_hours cannot be less than min_delay_hours",
        )

    if payload.active_hours_start is not None:
        current_settings["active_hours_start"] = payload.active_hours_start

    if payload.active_hours_end is not None:
        current_settings["active_hours_end"] = payload.active_hours_end

    start_h = current_settings.get("active_hours_start", 8)
    end_h = current_settings.get("active_hours_end", 21)
    if end_h <= start_h:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="active_hours_end must be greater than active_hours_start",
        )

    if payload.daily_reply_cap is not None:
        current_settings["daily_reply_cap"] = payload.daily_reply_cap

    if payload.burst_limit is not None:
        current_settings["burst_limit"] = payload.burst_limit
        current_settings["burst_limit_10min"] = payload.burst_limit

    tenant.settings = current_settings
    db.add(tenant)
    db.commit()
    db.refresh(tenant)

    scheduler = get_scheduler_service()
    updated_policy = scheduler.extract_policy(tenant)
    return PolicySchema(
        tenant_id=str(tenant.id),
        mode=updated_policy["mode"],
        min_delay_hours=updated_policy["min_delay_hours"],
        max_delay_hours=updated_policy["max_delay_hours"],
        active_hours_start=updated_policy["active_hours_start"],
        active_hours_end=updated_policy["active_hours_end"],
        daily_reply_cap=updated_policy["daily_reply_cap"],
        burst_limit=updated_policy["burst_limit"],
    )
