import logging
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from src.core.config import settings
from src.core.database import get_sync_db
from src.models.google_connection import GoogleConnection
from src.models.location import Location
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
            dashboard_settings_url = f"{settings.WEB_BASE_URL.rstrip('/')}/settings?connected=true"
            acc_id = result["connections"][0]["google_account_id"] if result.get("connections") else "connected"
            loc_count = len(result.get("locations", []))
            fallback_note = (
                "<p style='color:#fbbf24;font-size:13px;'>Note: Google Business Profile API quota on this Cloud Project is currently 0 QPM. Saved placeholder profile until Google approves Basic API Access.</p>"
                if acc_id == "accounts/idm-smart-tech"
                else f"<p style='color:#34d399;font-size:13px;'>Discovered {loc_count} verified Google location(s) under {acc_id}.</p>"
            )
            html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Google Business Connected - ReplyPilot</title>
    <meta http-equiv="refresh" content="3;url={dashboard_settings_url}">
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background: #0b0f19;
            color: #f1f5f9;
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
            margin: 0;
        }}
        .card {{
            background: #111827;
            border: 1px solid #1f2937;
            border-radius: 16px;
            padding: 40px;
            max-width: 520px;
            text-align: center;
            box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.5);
        }}
        .icon {{
            font-size: 48px;
            margin-bottom: 16px;
        }}
        h1 {{ font-size: 22px; margin-bottom: 8px; color: #38bdf8; }}
        p {{ color: #94a3b8; font-size: 14px; line-height: 1.5; margin-bottom: 18px; }}
        .btn {{
            display: inline-block;
            background: linear-gradient(135deg, #2563eb, #4f46e5);
            color: white;
            padding: 12px 24px;
            border-radius: 8px;
            text-decoration: none;
            font-weight: 600;
            font-size: 14px;
        }}
    </style>
</head>
<body>
    <div class="card">
        <div class="icon">✅</div>
        <h1>Google Business Connected!</h1>
        <p>OAuth tokens have been encrypted with AES-256-GCM and stored securely.</p>
        {fallback_note}
        <a href="{dashboard_settings_url}" class="btn">Open ReplyPilot Dashboard →</a>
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


@router.get("/google/status")
async def google_connection_status(
    tenant_id: Optional[uuid.UUID] = Query(None, description="Tenant ID to inspect Google status"),
    probe_api: bool = Query(False, description="Attempt live Google token refresh & accounts probe"),
    db: Session = Depends(get_sync_db),
):
    """
    Report live Google Business Profile connection status, OAuth token health,
    discovered locations, Pub/Sub webhook URL, and OAuth redirect URL.
    """
    query = db.query(GoogleConnection)
    if tenant_id:
        query = query.filter(GoogleConnection.tenant_id == tenant_id)
    connections = query.order_by(GoogleConnection.created_at.desc()).all()

    loc_query = db.query(Location)
    if tenant_id:
        loc_query = loc_query.filter(Location.tenant_id == tenant_id)
    locations = loc_query.all()

    base_app = settings.APP_BASE_URL.rstrip("/")
    result_connections = []
    client = get_google_client()
    gs = GoogleService(client)

    for conn in connections:
        token_valid: Optional[bool] = None
        quota_ready: Optional[bool] = None
        probe_error: Optional[str] = None
        if probe_api:
            try:
                tok = gs.get_valid_access_token(conn, db)
                token_valid = True
                try:
                    accs = client.list_accounts(tok)
                    quota_ready = True
                    # Opportunistically promote real IDs if previously fallback
                    if accs and conn.google_account_id == "accounts/idm-smart-tech" and locations:
                        gs.discover_and_promote_real_ids(conn, locations[0], tok, db)
                except Exception as q_exc:
                    quota_ready = False
                    probe_error = str(q_exc)
            except Exception as t_exc:
                token_valid = False
                probe_error = str(t_exc)

        result_connections.append({
            "id": str(conn.id),
            "tenant_id": str(conn.tenant_id),
            "google_account_id": conn.google_account_id,
            "account_name": conn.account_name,
            "account_email": conn.account_email,
            "status": conn.status,
            "expires_at": conn.expires_at.isoformat() if conn.expires_at else None,
            "last_refreshed_at": conn.last_refreshed_at.isoformat() if conn.last_refreshed_at else None,
            "is_fallback_account": conn.google_account_id == "accounts/idm-smart-tech",
            "token_valid": token_valid,
            "quota_ready": quota_ready,
            "probe_error": probe_error,
        })

    return {
        "connected": len(connections) > 0,
        "provider_mode": settings.GOOGLE_PROVIDER,
        "pubsub_topic": settings.GOOGLE_PUBSUB_TOPIC,
        "oauth_redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "pubsub_push_endpoint": f"{base_app}/api/v1/google/pubsub?orchestrate=true",
        "connections": result_connections,
        "locations": [
            {
                "id": str(loc.id),
                "name": loc.name,
                "google_location_id": loc.google_location_id,
                "is_fallback_location": "idm-smart-tech-main" in (loc.google_location_id or ""),
                "is_active": loc.is_active,
                "sync_status": loc.sync_status,
                "last_synced_at": loc.last_synced_at.isoformat() if loc.last_synced_at else None,
                "review_count": loc.review_count,
            }
            for loc in locations
        ],
    }


@router.post("/google/pubsub/register")
async def register_pubsub_notifications(
    tenant_id: uuid.UUID = Query(..., description="Tenant ID to register Pub/Sub topic for"),
    db: Session = Depends(get_sync_db),
):
    """Register GOOGLE_PUBSUB_TOPIC for real-time review push notifications on the connected GBP account."""
    if not settings.GOOGLE_PUBSUB_TOPIC:
        raise HTTPException(status_code=400, detail="GOOGLE_PUBSUB_TOPIC is not configured in environment")

    conn = db.query(GoogleConnection).filter(GoogleConnection.tenant_id == tenant_id).first()
    if not conn:
        raise HTTPException(status_code=404, detail="No GoogleConnection found for this tenant")

    client = get_google_client()
    gs = GoogleService(client)
    access_token = gs.get_valid_access_token(conn, db)

    if conn.google_account_id == "accounts/idm-smart-tech":
        loc = db.query(Location).filter(Location.tenant_id == tenant_id).first()
        if loc:
            gs.discover_and_promote_real_ids(conn, loc, access_token, db)
            db.refresh(conn)

    res = client.setup_pubsub_notifications(
        access_token=access_token,
        account_id=conn.google_account_id,
        topic_name=settings.GOOGLE_PUBSUB_TOPIC,
    )
    return {"status": "registered", "account_id": conn.google_account_id, "result": res}
