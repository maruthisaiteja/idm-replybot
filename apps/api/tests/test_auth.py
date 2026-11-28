import uuid

import pytest
from fastapi import HTTPException
from src.core.auth import (
    UserRole,
    create_access_token,
    decode_access_token,
)


def test_jwt_create_and_decode():
    user_id = uuid.uuid4()
    agency_id = uuid.uuid4()

    token = create_access_token(
        user_id=user_id,
        role=UserRole.AGENCY_ADMIN,
        agency_id=agency_id,
    )
    assert isinstance(token, str)

    payload = decode_access_token(token)
    assert payload.sub == str(user_id)
    assert payload.role == UserRole.AGENCY_ADMIN
    assert payload.agency_id == str(agency_id)
    assert payload.tenant_id is None

def test_jwt_client_viewer_with_tenant():
    user_id = uuid.uuid4()
    tenant_id = uuid.uuid4()

    token = create_access_token(
        user_id=user_id,
        role=UserRole.CLIENT_VIEWER,
        tenant_id=tenant_id,
    )
    payload = decode_access_token(token)
    assert payload.sub == str(user_id)
    assert payload.role == UserRole.CLIENT_VIEWER
    assert payload.tenant_id == str(tenant_id)

def test_invalid_jwt():
    with pytest.raises(HTTPException) as exc_info:
        decode_access_token("not-a-valid-token")
    assert exc_info.value.status_code == 401
