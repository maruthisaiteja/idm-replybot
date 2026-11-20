import logging
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from src.core.database import get_sync_db
from src.models.tenant import Tenant
from src.services.google_service import GoogleService, get_google_client

logger = logging.getLogger(__name__)

router = APIRouter(prefix="", tags=["Google OAuth & Connection"])


@router.get("/google/connect")
async def connect_google(
    request: Request,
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
    accept_header = request.headers.get("accept", "")
    if "text/html" in accept_header:
        return RedirectResponse(url=result["authorization_url"], status_code=status.HTTP_307_TEMPORARY_REDIRECT)
    return result


@router.get("/google/callback")
async def google_callback(
    request: Request,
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

        accept_header = request.headers.get("accept", "")
        if "text/html" in accept_header:
            html_content = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Google Business Connected - ReplyPilot</title>
    <meta http-equiv="refresh" content="3;url=http://localhost:3000/settings?connected=true">
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background: #0b0f19;
            color: #f1f5f9;
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
            margin: 0;
        }
        .card {
            background: #111827;
            border: 1px solid #1f2937;
            border-radius: 16px;
            padding: 40px;
            max-width: 480px;
            text-align: center;
            box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.5);
        }
        .icon {
            font-size: 48px;
            margin-bottom: 16px;
        }
        h1 { font-size: 22px; margin-bottom: 8px; color: #38bdf8; }
        p { color: #94a3b8; font-size: 14px; line-height: 1.5; margin-bottom: 24px; }
        .btn {
            display: inline-block;
            background: linear-gradient(135deg, #2563eb, #4f46e5);
            color: white;
            padding: 12px 24px;
            border-radius: 8px;
            text-decoration: none;
            font-weight: 600;
            font-size: 14px;
        }
    </style>
</head>
<body>
    <div class="card">
        <div class="icon">✅</div>
        <h1>Google Business Connected!</h1>
        <p><strong>IDM Smart Tech</strong> has been successfully authenticated. OAuth tokens have been encrypted with AES-256-GCM and stored securely.</p>
        <a href="http://localhost:3000/settings?connected=true" class="btn">Open ReplyPilot Dashboard →</a>
    </div>
</body>
</html>"""
            return HTMLResponse(content=html_content, status_code=status.HTTP_200_OK)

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
