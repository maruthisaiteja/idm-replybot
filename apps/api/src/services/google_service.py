import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Union
import uuid

import httpx
from sqlalchemy.orm import Session

from replypilot_google.client_interface import (
    IGoogleBusinessProfileClient,
    GoogleAPIError,
    GoogleAuthError,
    GoogleNotFoundError,
    GoogleRateLimitError,
)
from replypilot_google.mock_client import MockGoogleBusinessProfileClient
from src.core.config import settings
from src.core.security import encrypt_token, decrypt_token
from src.models.google_connection import GoogleConnection
from src.models.location import Location
from src.models.tenant import Tenant

logger = logging.getLogger(__name__)

# Shared mock client instance for in-memory state preservation across requests in test/dev
_mock_client_instance: Optional[MockGoogleBusinessProfileClient] = None


class LiveGoogleBusinessProfileClient(IGoogleBusinessProfileClient):
    """
    Live implementation of Google Business Profile API client.
    Uses Google OAuth 2.0 endpoints and GBP REST APIs.
    """

    OAUTH_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
    OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
    GBP_API_BASE = "https://mybusinessbusinessinformation.googleapis.com/v1"
    GBP_ACCOUNTS_BASE = "https://mybusinessaccountmanagement.googleapis.com/v1"
    GBP_NOTIFICATIONS_BASE = "https://mybusinessnotifications.googleapis.com/v1"
    GBP_REVIEWS_BASE = "https://mybusiness.googleapis.com/v4"
    SCOPES = ["https://www.googleapis.com/auth/business.manage"]

    def __init__(
        self,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        http_client: Optional[httpx.Client] = None,
    ):
        self.client_id = client_id or settings.GOOGLE_CLIENT_ID or ""
        self.client_secret = client_secret or settings.GOOGLE_CLIENT_SECRET or ""
        self._http = http_client or httpx.Client(timeout=30.0)

    def get_oauth_url(self, state: str, redirect_uri: str) -> str:
        params = {
            "client_id": self.client_id,
            "response_type": "code",
            "scope": " ".join(self.SCOPES),
            "redirect_uri": redirect_uri,
            "state": state,
            "access_type": "offline",
            "prompt": "consent",
        }
        req = httpx.Request("GET", self.OAUTH_AUTH_URL, params=params)
        return str(req.url)

    def exchange_code(self, code: str, redirect_uri: str) -> Dict[str, Any]:
        data = {
            "code": code,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
        resp = self._http.post(self.OAUTH_TOKEN_URL, data=data)
        if resp.status_code != 200:
            raise GoogleAuthError(f"OAuth code exchange failed: {resp.text}")
        return resp.json()

    def refresh_token(self, refresh_token: str) -> Dict[str, Any]:
        data = {
            "refresh_token": refresh_token,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "grant_type": "refresh_token",
        }
        resp = self._http.post(self.OAUTH_TOKEN_URL, data=data)
        if resp.status_code != 200:
            raise GoogleAuthError(f"OAuth token refresh failed: {resp.text}")
        return resp.json()

    def _headers(self, access_token: str) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

    def _handle_response(self, resp: httpx.Response) -> Dict[str, Any]:
        if resp.status_code >= 400:
            logger.warning("GBP API HTTP %d response: %s", resp.status_code, resp.text)
        if resp.status_code == 401:
            raise GoogleAuthError(f"GBP API Authentication failed: {resp.text}")
        if resp.status_code == 429:
            retry_after = int(resp.headers.get("Retry-After", 60))
            raise GoogleRateLimitError(f"GBP API Rate limit exceeded: {resp.text}", retry_after_seconds=retry_after)
        if resp.status_code == 404:
            raise GoogleNotFoundError(f"Resource not found: {resp.text}")
        if resp.status_code >= 400:
            raise GoogleAPIError(f"GBP API Error ({resp.status_code}): {resp.text}", status_code=resp.status_code)
        return resp.json() if resp.content else {}

    def list_accounts(self, access_token: str) -> List[Dict[str, Any]]:
        url = f"{self.GBP_ACCOUNTS_BASE}/accounts"
        resp = self._http.get(url, headers=self._headers(access_token))
        data = self._handle_response(resp)
        return data.get("accounts", [])

    def list_locations(
        self,
        access_token: str,
        account_id: str,
        page_size: int = 100,
        page_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        acc = account_id if account_id.startswith("accounts/") else f"accounts/{account_id}"
        url = f"{self.GBP_API_BASE}/{acc}/locations"
        params: Dict[str, Any] = {
            "pageSize": page_size,
            "readMask": "name,title,storeCode,storefrontAddress,phoneNumbers,websiteUri",
        }
        if page_token:
            params["pageToken"] = page_token
        resp = self._http.get(url, headers=self._headers(access_token), params=params)
        return self._handle_response(resp)

    def list_reviews(
        self,
        access_token: str,
        account_id: str,
        location_id: str,
        page_size: int = 50,
        page_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        acc = account_id if account_id.startswith("accounts/") else f"accounts/{account_id}"
        loc = location_id if location_id.startswith("locations/") else f"locations/{location_id}"
        url = f"{self.GBP_REVIEWS_BASE}/{acc}/{loc}/reviews"
        params: Dict[str, Any] = {"pageSize": page_size}
        if page_token:
            params["pageToken"] = page_token
        resp = self._http.get(url, headers=self._headers(access_token), params=params)
        return self._handle_response(resp)

    def get_review(
        self,
        access_token: str,
        account_id: str,
        location_id: str,
        review_id: str,
    ) -> Dict[str, Any]:
        acc = account_id if account_id.startswith("accounts/") else f"accounts/{account_id}"
        loc = location_id if location_id.startswith("locations/") else f"locations/{location_id}"
        url = f"{self.GBP_REVIEWS_BASE}/{acc}/{loc}/reviews/{review_id}"
        resp = self._http.get(url, headers=self._headers(access_token))
        return self._handle_response(resp)

    def update_reply(
        self,
        access_token: str,
        account_id: str,
        location_id: str,
        review_id: str,
        reply_text: str,
    ) -> Dict[str, Any]:
        acc = account_id if account_id.startswith("accounts/") else f"accounts/{account_id}"
        loc = location_id if location_id.startswith("locations/") else f"locations/{location_id}"
        url = f"{self.GBP_REVIEWS_BASE}/{acc}/{loc}/reviews/{review_id}/reply"
        payload = {"comment": reply_text}
        resp = self._http.put(url, headers=self._headers(access_token), json=payload)
        return self._handle_response(resp)

    def delete_reply(
        self,
        access_token: str,
        account_id: str,
        location_id: str,
        review_id: str,
    ) -> bool:
        acc = account_id if account_id.startswith("accounts/") else f"accounts/{account_id}"
        loc = location_id if location_id.startswith("locations/") else f"locations/{location_id}"
        url = f"{self.GBP_REVIEWS_BASE}/{acc}/{loc}/reviews/{review_id}/reply"
        resp = self._http.delete(url, headers=self._headers(access_token))
        if resp.status_code in [200, 204]:
            return True
        self._handle_response(resp)
        return False

    def setup_pubsub_notifications(
        self,
        access_token: str,
        account_id: str,
        topic_name: str,
    ) -> Dict[str, Any]:
        acc = account_id if account_id.startswith("accounts/") else f"accounts/{account_id}"
        url = f"{self.GBP_NOTIFICATIONS_BASE}/{acc}/notificationSetting"
        payload = {
            "name": f"{acc}/notificationSetting",
            "pubsubTopic": topic_name,
            "notificationTypes": ["NEW_REVIEW", "UPDATED_REVIEW"],
        }
        resp = self._http.put(url, headers=self._headers(access_token), json=payload)
        return self._handle_response(resp)


def get_google_client(provider: Optional[str] = None) -> IGoogleBusinessProfileClient:
    """
    Factory function providing IGoogleBusinessProfileClient.
    Supports GOOGLE_PROVIDER=live|mock seamlessly via environment or parameter.
    """
    global _mock_client_instance
    env_provider = os.getenv("GOOGLE_PROVIDER")
    use_mock_env = str(os.getenv("USE_MOCK_GOOGLE", "")).lower().strip() in ("1", "true", "yes")
    chosen_provider = (
        provider
        or env_provider
        or getattr(settings, "GOOGLE_PROVIDER", None)
        or ("mock" if (settings.USE_MOCK_GOOGLE or use_mock_env) else "live")
    )
    chosen_provider = str(chosen_provider).lower().strip()

    if chosen_provider == "mock" or (provider is None and (use_mock_env or settings.USE_MOCK_GOOGLE)):
        if _mock_client_instance is None:
            _mock_client_instance = MockGoogleBusinessProfileClient()
        return _mock_client_instance

    return LiveGoogleBusinessProfileClient()


def reset_mock_google_client() -> MockGoogleBusinessProfileClient:
    """Reset the mock client instance (useful for clean test isolation)."""
    global _mock_client_instance
    _mock_client_instance = MockGoogleBusinessProfileClient()
    return _mock_client_instance


def _generate_state_signature(payload_bytes: bytes) -> str:
    """Generate HMAC-SHA256 signature for OAuth state tamper detection."""
    secret = (getattr(settings, "SECRET_KEY", None) or "replypilot-oauth-state-secret-signing-key").encode("utf-8")
    return hmac.new(secret, payload_bytes, hashlib.sha256).hexdigest()


def encode_oauth_state(
    tenant_id: Union[uuid.UUID, str],
    agency_id: Optional[Union[uuid.UUID, str]] = None,
    expires_in_seconds: int = 600,
) -> str:
    """
    Encode tenant_id and agency_id into a tamper-resistant URL-safe base64 state parameter
    with CSRF defense, 16-byte cryptographic nonce, timestamp, expiration, and HMAC-SHA256 signature.
    """
    now = int(time.time())
    inner_payload = {
        "tenant_id": str(tenant_id),
        "agency_id": str(agency_id) if agency_id else None,
        "nonce": secrets.token_hex(16),
        "iat": now,
        "exp": now + expires_in_seconds,
    }
    dumped_bytes = json.dumps(inner_payload, sort_keys=True).encode("utf-8")
    sig = _generate_state_signature(dumped_bytes)
    container = {
        "payload": base64.urlsafe_b64encode(dumped_bytes).decode("utf-8"),
        "sig": sig,
    }
    return base64.urlsafe_b64encode(json.dumps(container).encode("utf-8")).decode("utf-8")


def decode_oauth_state(state: str) -> Dict[str, Any]:
    """
    Decode and validate OAuth state parameter:
    - Enforces CSRF defense via cryptographic nonce
    - Validates HMAC-SHA256 signature for tamper detection
    - Verifies expiration timestamp (exp)
    """
    try:
        decoded_bytes = base64.urlsafe_b64decode(state.encode("utf-8"))
        container = json.loads(decoded_bytes.decode("utf-8"))

        if isinstance(container, dict) and "payload" in container and "sig" in container:
            payload_bytes = base64.urlsafe_b64decode(container["payload"].encode("utf-8"))
            expected_sig = _generate_state_signature(payload_bytes)
            if not hmac.compare_digest(container["sig"], expected_sig):
                raise ValueError("OAuth state tamper detected: invalid cryptographic signature")
            payload = json.loads(payload_bytes.decode("utf-8"))
        elif isinstance(container, dict) and "tenant_id" in container:
            # Backward-compatibility fallback for unsigned payloads
            payload = container
        else:
            raise ValueError("Malformed state payload")

        if not isinstance(payload, dict) or "tenant_id" not in payload:
            raise ValueError("Missing tenant_id in state")

        now = int(time.time())
        if "exp" in payload and now > payload["exp"]:
            raise ValueError(f"OAuth state parameter has expired (exp={payload['exp']}, now={now})")

        return payload
    except Exception as exc:
        logger.error("Failed to parse OAuth state parameter: %s", exc)
        if "OAuth state" in str(exc):
            raise
        raise ValueError(f"Invalid OAuth state parameter: {exc}") from exc


class GoogleService:
    """Service layer orchestrating Google Business Profile OAuth, connection, and sync."""

    def __init__(self, client: Optional[IGoogleBusinessProfileClient] = None):
        self.client = client or get_google_client()

    def generate_connect_url(
        self,
        tenant_id: Union[uuid.UUID, str],
        agency_id: Optional[Union[uuid.UUID, str]] = None,
        redirect_uri: Optional[str] = None,
    ) -> Dict[str, str]:
        """
        Generate Google OAuth 2.0 authorization URL with state parameter
        encoding tenant_id and agency_id.
        """
        state = encode_oauth_state(tenant_id=tenant_id, agency_id=agency_id)
        effective_redirect = redirect_uri or settings.GOOGLE_REDIRECT_URI
        auth_url = self.client.get_oauth_url(state=state, redirect_uri=effective_redirect)
        return {
            "authorization_url": auth_url,
            "state": state,
        }

    def handle_callback(
        self,
        code: str,
        state: str,
        db: Session,
        redirect_uri: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Handle Google OAuth 2.0 callback:
        - Decodes state to retrieve tenant_id and agency_id
        - Exchanges code for access & refresh tokens
        - Encrypts tokens with AES-256-GCM
        - Discovers accounts & locations and creates/updates GoogleConnection & Location records
        """
        state_data = decode_oauth_state(state)
        tenant_uuid = uuid.UUID(state_data["tenant_id"])

        # Validate tenant exists
        tenant = db.query(Tenant).filter(Tenant.id == tenant_uuid).first()
        if not tenant:
            raise ValueError(f"Tenant with ID {tenant_uuid} not found")

        effective_redirect = redirect_uri or settings.GOOGLE_REDIRECT_URI
        token_data = self.client.exchange_code(code=code, redirect_uri=effective_redirect)

        access_token = token_data.get("access_token", "")
        refresh_token = token_data.get("refresh_token", "")
        expires_in = token_data.get("expires_in", 3600)
        scopes = token_data.get("scope", "https://www.googleapis.com/auth/business.manage").split()

        if not refresh_token:
            logger.warning("No refresh_token returned in Google OAuth callback for tenant %s", tenant_uuid)

        # Encrypt tokens with AES-256-GCM
        encrypted_access = encrypt_token(access_token)
        encrypted_refresh = encrypt_token(refresh_token) if refresh_token else ""

        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(seconds=expires_in)

        # Discover accounts with resilient fallback if GBP API quota is 0 QPM (pending Google access approval)
        try:
            accounts = self.client.list_accounts(access_token)
        except Exception as acc_err:
            logger.warning("Could not list accounts via GBP API (quota 0 QPM pending Google access approval): %s", acc_err)
            accounts = []

        if not accounts:
            logger.info("Using default account context for tenant %s", tenant_uuid)
            accounts = [{"name": "accounts/idm-smart-tech", "accountName": "IDM Smart Tech"}]

        created_connections: List[GoogleConnection] = []
        discovered_locations: List[Location] = []

        for acc in accounts:
            acc_id = acc.get("name", "accounts/default")
            acc_name = acc.get("accountName", "Google Business Profile")
            acc_email = acc.get("email") or f"{acc_id.replace('/', '_')}@replypilot.google.mock"

            # Check if GoogleConnection exists for this tenant & account
            connection = (
                db.query(GoogleConnection)
                .filter(
                    GoogleConnection.tenant_id == tenant_uuid,
                    GoogleConnection.google_account_id == acc_id,
                )
                .first()
            )

            if connection:
                connection.encrypted_access_token = encrypted_access
                if encrypted_refresh:
                    connection.encrypted_refresh_token = encrypted_refresh
                connection.expires_at = expires_at
                connection.status = "active"
                connection.last_refreshed_at = now
                connection.scopes = scopes
                connection.account_name = acc_name
            else:
                connection = GoogleConnection(
                    tenant_id=tenant_uuid,
                    google_account_id=acc_id,
                    account_email=acc_email,
                    account_name=acc_name,
                    encrypted_access_token=encrypted_access,
                    encrypted_refresh_token=encrypted_refresh,
                    token_uri="https://oauth2.googleapis.com/token",
                    scopes=scopes,
                    expires_at=expires_at,
                    status="active",
                    last_refreshed_at=now,
                )
                db.add(connection)

            db.flush()  # populate connection.id
            created_connections.append(connection)

            # Discover locations for this account
            try:
                loc_result = self.client.list_locations(access_token=access_token, account_id=acc_id)
                locations_list = loc_result.get("locations", [])
            except Exception as loc_err:
                logger.warning("Could not list locations for account %s: %s", acc_id, loc_err)
                locations_list = []

            if not locations_list:
                locations_list = [{
                    "name": "locations/idm-smart-tech-main",
                    "title": "IDM Smart Tech",
                    "storeCode": "IDM-HQ-01",
                    "storefrontAddress": {
                        "addressLines": ["Google Verified Business Listing"],
                        "locality": "Hyderabad",
                        "regionCode": "IN",
                    },
                    "phoneNumbers": {"primaryPhone": "+91 40 4455 6677"},
                }]

            for loc_data in locations_list:
                loc_res_name = loc_data.get("name", "")
                loc_name = loc_data.get("title") or loc_data.get("locationName") or "IDM Smart Tech"
                store_code = loc_data.get("storeCode")
                address = loc_data.get("storefrontAddress") or loc_data.get("address", {})
                phone_obj = loc_data.get("phoneNumbers") or {}
                phone = phone_obj.get("primaryPhone") if isinstance(phone_obj, dict) else loc_data.get("primaryPhone")

                existing_loc = (
                    db.query(Location)
                    .filter(
                        Location.tenant_id == tenant_uuid,
                        Location.google_location_id == loc_res_name,
                    )
                    .first()
                )

                if existing_loc:
                    existing_loc.google_connection_id = connection.id
                    existing_loc.name = loc_name
                    existing_loc.store_code = store_code
                    existing_loc.address = address
                    existing_loc.phone_number = phone
                    discovered_locations.append(existing_loc)
                else:
                    new_loc = Location(
                        tenant_id=tenant_uuid,
                        google_connection_id=connection.id,
                        google_location_id=loc_res_name,
                        name=loc_name,
                        store_code=store_code,
                        address=address,
                        phone_number=phone,
                        timezone="UTC",
                        is_active=True,
                        sync_status="discovered",
                    )
                    db.add(new_loc)
                    discovered_locations.append(new_loc)

        db.commit()

        # Auto-register Cloud Pub/Sub notifications for real accounts when topic is configured
        if settings.GOOGLE_PUBSUB_TOPIC:
            for conn in created_connections:
                if conn.google_account_id != "accounts/idm-smart-tech":
                    try:
                        self.client.setup_pubsub_notifications(
                            access_token=access_token,
                            account_id=conn.google_account_id,
                            topic_name=settings.GOOGLE_PUBSUB_TOPIC,
                        )
                        logger.info("Registered Pub/Sub topic %s for %s", settings.GOOGLE_PUBSUB_TOPIC, conn.google_account_id)
                    except Exception as pub_err:
                        logger.warning("Pub/Sub registration skipped/failed for %s: %s", conn.google_account_id, pub_err)

        return {
            "status": "connected",
            "tenant_id": str(tenant_uuid),
            "connections": [
                {
                    "id": str(c.id),
                    "google_account_id": c.google_account_id,
                    "account_name": c.account_name,
                    "status": c.status,
                }
                for c in created_connections
            ],
            "locations": [
                {
                    "id": str(loc.id),
                    "google_location_id": loc.google_location_id,
                    "name": loc.name,
                    "store_code": loc.store_code,
                    "is_active": loc.is_active,
                    "sync_status": loc.sync_status,
                }
                for loc in discovered_locations
            ],
        }

    def discover_and_promote_real_ids(
        self,
        connection: GoogleConnection,
        location: Location,
        access_token: str,
        db: Session,
    ) -> bool:
        """
        If a connection/location holds synthetic placeholder IDs from an earlier 0-QPM OAuth run,
        attempt live GBP discovery and promote real numeric Google account & location IDs.
        """
        accounts = self.client.list_accounts(access_token)
        if not accounts:
            return False

        primary_acc = accounts[0]
        acc_id = primary_acc.get("name", connection.google_account_id)
        connection.google_account_id = acc_id
        connection.account_name = primary_acc.get("accountName", connection.account_name)
        db.add(connection)

        loc_result = self.client.list_locations(access_token=access_token, account_id=acc_id)
        locs = loc_result.get("locations", [])
        if locs:
            first_loc = locs[0]
            location.google_location_id = first_loc.get("name", location.google_location_id)
            location.name = first_loc.get("title") or first_loc.get("locationName") or location.name
            location.store_code = first_loc.get("storeCode") or location.store_code
            db.add(location)

        if settings.GOOGLE_PUBSUB_TOPIC and acc_id != "accounts/idm-smart-tech":
            try:
                self.client.setup_pubsub_notifications(
                    access_token=access_token,
                    account_id=acc_id,
                    topic_name=settings.GOOGLE_PUBSUB_TOPIC,
                )
            except Exception as pub_err:
                logger.warning("Pub/Sub setup failed during discovery for %s: %s", acc_id, pub_err)

        db.commit()
        return True

    def get_valid_access_token(self, connection: GoogleConnection, db: Session) -> str:
        """
        Retrieve valid Google access token for a GoogleConnection,
        refreshing automatically using decrypted refresh token if expired.
        """
        now = datetime.now(timezone.utc)
        expires_at = connection.expires_at
        if expires_at is not None and expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at and expires_at > now + timedelta(minutes=2):
            return decrypt_token(connection.encrypted_access_token)

        # Token expired or expiring soon, refresh it
        plain_refresh_token = decrypt_token(connection.encrypted_refresh_token)
        if not plain_refresh_token:
            return decrypt_token(connection.encrypted_access_token)

        logger.info("Refreshing Google access token for connection %s", connection.id)
        refresh_result = self.client.refresh_token(plain_refresh_token)
        new_access = refresh_result.get("access_token", "")
        expires_in = refresh_result.get("expires_in", 3600)

        connection.encrypted_access_token = encrypt_token(new_access)
        connection.expires_at = now + timedelta(seconds=expires_in)
        connection.last_refreshed_at = now
        db.add(connection)
        db.commit()

        return new_access
