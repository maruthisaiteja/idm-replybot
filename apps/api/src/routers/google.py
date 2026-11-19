import logging
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from src.core.database import get_sync_db
from src.models.tenant import Tenant
from src.services.google_service import GoogleService, get_google_client

logger = logging.getLogger(__name__)

router = APIRouter(prefix="", tags=["Google OAuth & Connection"])


@router.get("/google/connect")
async def connect_google(
    tenant_id: uuid.UUID = Query(..., description="Tenant ID to connect Google Business Profile to"),
    agency_id: Optional[uuid.UUID] = Query(None, description="Optional Agency ID"),
    redirect_uri: Optional[str] = Query(None, description="OAuth redirect URI override"),
    db: Session = Depends(get_sync_db),
):
    """
    Generate Google OAuth 2.0 authorization URL with state parameter
    encoding tenant_id and agency_id.
    """
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tenant '{tenant_id}' not found",
        )

    effective_agency_id = agency_id or tenant.agency_id
    service = GoogleService(get_google_client())
    result = service.generate_connect_url(
        tenant_id=tenant_id,
        agency_id=effective_agency_id,
        redirect_uri=redirect_uri,
    )
    return result


@router.get("/google/callback")
async def google_callback(
    code: str = Query(..., description="OAuth 2.0 authorization code"),
    state: str = Query(..., description="OAuth state parameter encoding tenant and agency context"),
    redirect_uri: Optional[str] = Query(None, description="OAuth redirect URI matching connect call"),
    db: Session = Depends(get_sync_db),
):
    """
    Google OAuth 2.0 callback endpoint:
    - Exchanges code for tokens
    - Encrypts refresh and access tokens using AES-256-GCM
    - Creates or updates GoogleConnection record
    - Discovers accessible GBP accounts and locations
    """
    service = GoogleService(get_google_client())
    try:
        result = service.handle_callback(
            code=code,
            state=state,
            db=db,
            redirect_uri=redirect_uri,
        )
        return result
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err),
        )
    except Exception as exc:
        logger.exception("Google OAuth callback failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Google OAuth connection failed: {str(exc)}",
        )
