import logging
from typing import Any, Dict, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from src.core.database import get_sync_db
from src.models.agency import Agency
from src.models.audit_log import AuditLog
from src.models.tenant import Tenant
from src.services.kill_switch_service import get_kill_switch_service
from src.services.publishing_service import get_publishing_service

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
async def set_kill_switch(
    payload: KillSwitchRequest,
    db: Session = Depends(get_sync_db),
):
    """
    Toggle publishing kill switch (persisted in memory and DB settings):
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

    # Persist to DB if records exist
    if payload.global_halt is not None or (payload.scope == "global" and payload.enabled is not None):
        for agency in db.query(Agency).all():
            new_settings = dict(agency.settings or {})
            new_settings["global_kill_switch"] = service.is_global_halted()
            agency.settings = new_settings
            db.add(agency)
        db.add(AuditLog(
            action="global_kill_switch_ACTIVATED" if service.is_global_halted() else "global_kill_switch_DEACTIVATED",
            entity_type="system_policy",
            entity_id="global",
            details={"active": service.is_global_halted()},
        ))

    if payload.tenant_id is not None:
        tenant = db.query(Tenant).filter(Tenant.id == payload.tenant_id).first()
        if tenant:
            new_t_settings = dict(tenant.settings or {})
            new_t_settings["kill_switch_active"] = service.is_tenant_halted(payload.tenant_id)
            tenant.settings = new_t_settings
            db.add(tenant)
            db.add(AuditLog(
                tenant_id=tenant.id,
                action="tenant_kill_switch_ACTIVATED" if service.is_tenant_halted(payload.tenant_id) else "tenant_kill_switch_DEACTIVATED",
                entity_type="tenant_settings",
                entity_id=str(tenant.id),
                details={"active": service.is_tenant_halted(payload.tenant_id)},
            ))

    db.commit()

    return {
        "status": "success",
        "kill_switch": service.get_status(),
    }


@router.get("/admin/automation/status")
async def get_automation_status():
    """Return status and telemetry of the embedded background automation runner."""
    from src.services.automation_runner import get_automation_status_snapshot
    return get_automation_status_snapshot()


@router.post("/admin/automation/run-once")
async def run_automation_cycle_now():
    """Manually trigger one full automation cycle (orchestrate NEW reviews + publish due + poll Google)."""
    from src.services.automation_runner import run_single_automation_cycle
    return await run_single_automation_cycle(poll_google=True)
