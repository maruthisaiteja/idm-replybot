from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Union
import uuid
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel
from sqlalchemy.orm import Session
from src.core.config import settings
from src.core.database import get_sync_db
from src.core.tenant import set_current_tenant_id, TenantAccessDeniedError

class UserRole(str, Enum):
    AGENCY_ADMIN = "agency_admin"
    AGENCY_MEMBER = "agency_member"
    CLIENT_VIEWER = "client_viewer"

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

class TokenPayload(BaseModel):
    sub: str  # User ID
    agency_id: Optional[str] = None
    tenant_id: Optional[str] = None  # Populated if client_viewer
    role: UserRole
    exp: int

def create_access_token(
    user_id: Union[uuid.UUID, str],
    role: UserRole,
    agency_id: Optional[Union[uuid.UUID, str]] = None,
    tenant_id: Optional[Union[uuid.UUID, str]] = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Generate signed JWT access token containing identity and role claims."""
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    
    payload: Dict[str, Any] = {
        "sub": str(user_id),
        "role": role.value,
        "agency_id": str(agency_id) if agency_id else None,
        "tenant_id": str(tenant_id) if tenant_id else None,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

def decode_access_token(token: str) -> TokenPayload:
    """Decode and validate JWT access token claims."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return TokenPayload(**payload)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token signature has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except (jwt.InvalidTokenError, Exception) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid authentication token: {str(exc)}",
            headers={"WWW-Authenticate": "Bearer"},
        )

def get_current_token_payload(token: str = Depends(oauth2_scheme)) -> TokenPayload:
    """FastAPI dependency extracting token claims."""
    return decode_access_token(token)

def require_role(*allowed_roles: UserRole):
    """Dependency factory checking user has one of the required roles."""
    def _role_checker(payload: TokenPayload = Depends(get_current_token_payload)) -> TokenPayload:
        if payload.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions: requires one of {[r.value for r in allowed_roles]}",
            )
        return payload
    return _role_checker

def require_agency_admin(payload: TokenPayload = Depends(require_role(UserRole.AGENCY_ADMIN))) -> TokenPayload:
    """Dependency verifying caller is an agency admin."""
    return payload

def require_tenant_access(
    tenant_id: uuid.UUID,
    payload: TokenPayload = Depends(get_current_token_payload),
    db: Session = Depends(get_sync_db),
) -> TokenPayload:
    """
    Ensure caller is authorized for the given tenant:
    - Agency Admin & Member: Must own the tenant through agency_id
    - Client Viewer: Must have matching tenant_id claim
    Also sets the tenant context variable for downstream DB operations.
    """
    requested_tenant_str = str(tenant_id)
    
    if payload.role == UserRole.CLIENT_VIEWER:
        if payload.tenant_id != requested_tenant_str:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to requested tenant",
            )
    else:
        # Check tenant belongs to user's agency
        from src.models.tenant import Tenant
        tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
        if str(tenant.agency_id) != payload.agency_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tenant does not belong to your agency",
            )

    # Set tenant context variable
    set_current_tenant_id(tenant_id)
    return payload
