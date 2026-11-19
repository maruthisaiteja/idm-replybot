import logging
from typing import Any, Dict, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from src.core.database import get_sync_db
from src.services.kill_switch_service import get_kill_switch_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="", tags=["Operational Admin"])


class KillSwitchRequest(BaseModel):
    global_halt: Optional[bool] = None
    tenant_id: Optional[uuid.UUID] = None
    tenant_halt: Optional[bool] = None
    scope: Optional[str] = None  # "global" or "tenant"
    enabled: Optional[bool] = None  # alternative toggle name


@router.get("/admin/kill-switch")
async def get_kill_switch_status():
    """
    Get current system-wide global and per-tenant kill switch status.
    """
    service = get_kill_switch_service()
    return service.get_status()


@router.post("/admin/kill-switch")
async def set_kill_switch(payload: KillSwitchRequest):
    """
    Toggle publishing kill switch:
    - Global kill switch halts all publishing across all tenants immediately.
    - Per-tenant kill switch halts publishing for that tenant immediately.
    """
    service = get_kill_switch_service()

    # Case 1: scope-based format
    if payload.scope == "global" and payload.enabled is not None:
        service.set_global_halt(payload.enabled)
    elif payload.scope == "tenant" and payload.tenant_id and payload.enabled is not None:
        service.set_tenant_halt(payload.tenant_id, payload.enabled)

    # Case 2: direct field-based format
    if payload.global_halt is not None:
        service.set_global_halt(payload.global_halt)

    if payload.tenant_id and payload.tenant_halt is not None:
        service.set_tenant_halt(payload.tenant_id, payload.tenant_halt)
    elif payload.tenant_id and payload.enabled is not None and payload.scope != "global":
        service.set_tenant_halt(payload.tenant_id, payload.enabled)

    return {
        "status": "success",
        "kill_switch": service.get_status(),
    }
