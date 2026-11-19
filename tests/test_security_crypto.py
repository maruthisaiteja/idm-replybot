"""
Token Encryption, OAuth Security, and Credential Masking Security Test Suite.

Verifies:
1. AES-256-GCM encryption with 12-byte random IVs and integrity authentication tags.
2. Integrity tag verification and tamper detection on ciphertext and nonces.
3. OAuth 2.0 state parameter validation:
   - CSRF defense via cryptographic nonces.
   - Tamper detection via HMAC-SHA256 signatures.
   - Expiration validation (TTL enforcement).
4. Sensitive credential masking in structured logs (never log tokens or full review PII at INFO level).
"""

import base64
import json
import logging
import secrets
import time
import uuid
import pytest

from src.core.security import (
    encrypt_token,
    decrypt_token,
    _get_aes_gcm_key,
)
from src.services.google_service import (
    encode_oauth_state,
    decode_oauth_state,
)
from src.services.notification_service import (
    mask_sensitive_data,
    NotificationDispatcher,
    MockNotificationRecorder,
)


# ==============================================================================
# 1. AES-256-GCM CRYPTOGRAPHIC ENCRYPTION TESTS
# ==============================================================================

def test_aes_256_gcm_roundtrip():
    """Verify clean encryption and decryption roundtrip of sensitive OAuth tokens."""
    sample_tokens = [
        "ya29.a0ARrdaM8MockGoogleOAuthToken123456789ABCDEF",
        "1//04MockRefreshToken_VeryLongSecureString9876543210_XYZ",
        "ghp_PersonalAccessTokenWithSpecialChars!@#$%^&*()_+",
        "short",
        "A" * 1024,  # Large token
    ]
    for raw in sample_tokens:
        encrypted = encrypt_token(raw)
        assert encrypted != raw, "Encrypted token must differ from plaintext"
        assert len(encrypted) > 16, "Encrypted payload must contain IV and auth tag"
        decrypted = decrypt_token(encrypted)
        assert decrypted == raw, "Decrypted token must match original plaintext exactly"


def test_aes_256_gcm_12_byte_random_iv_uniqueness():
    """
    Verify that AES-256-GCM uses a distinct, cryptographically random 12-byte (96-bit)
    initialization vector (nonce) for every single encryption call.
    Crucial: GCM catastrophic failure occurs if IV is ever repeated with the same key.
    """
    raw_token = "ya29.a0ARrdaM8ConsistentTokenValueToEncrypt50Times"
    seen_ivs = set()
    ciphertexts = set()
    iterations = 50

    for _ in range(iterations):
        encrypted_b64 = encrypt_token(raw_token)
        raw_payload = base64.b64decode(encrypted_b64.encode("utf-8"))

        # Payload structure: 12 bytes IV + ciphertext + 16 bytes GCM Auth Tag
        assert len(raw_payload) >= 12 + len(raw_token) + 16
        iv = raw_payload[:12]
        assert len(iv) == 12, "Initialization vector must be exactly 12 bytes"

        seen_ivs.add(iv)
        ciphertexts.add(encrypted_b64)

    # All 50 IVs and ciphertexts must be completely unique
    assert len(seen_ivs) == iterations, "Every encryption must generate a fresh, unique 12-byte IV"
    assert len(ciphertexts) == iterations, "Ciphertexts must all be distinct due to random IVs"


def test_aes_256_gcm_integrity_tag_tamper_detection():
    """
    Verify that any tampering with ciphertext, authentication tag, or IV
    is detected by AES-GCM and raises a decryption error.
    """
    raw_token = "ya29.a0ARrdaM8TamperProofTokenValidationTest"
    encrypted_b64 = encrypt_token(raw_token)
    raw_payload = bytearray(base64.b64decode(encrypted_b64.encode("utf-8")))

    # 1. Tamper with the 12-byte IV (flip bit in byte 0)
    tampered_iv_payload = bytearray(raw_payload)
    tampered_iv_payload[0] ^= 0x01
    tampered_b64_iv = base64.b64encode(tampered_iv_payload).decode("utf-8")
    with pytest.raises(ValueError, match="Failed to decrypt OAuth token"):
        decrypt_token(tampered_b64_iv)

    # 2. Tamper with the ciphertext (flip bit in byte 15)
    tampered_ct_payload = bytearray(raw_payload)
    tampered_ct_payload[15] ^= 0x01
    tampered_b64_ct = base64.b64encode(tampered_ct_payload).decode("utf-8")
    with pytest.raises(ValueError, match="Failed to decrypt OAuth token"):
        decrypt_token(tampered_b64_ct)

    # 3. Tamper with the 16-byte GCM authentication tag at the end (flip bit in last byte)
    tampered_tag_payload = bytearray(raw_payload)
    tampered_tag_payload[-1] ^= 0x01
    tampered_b64_tag = base64.b64encode(tampered_tag_payload).decode("utf-8")
    with pytest.raises(ValueError, match="Failed to decrypt OAuth token"):
        decrypt_token(tampered_b64_tag)

    # 4. Truncated payload (< 12 bytes)
    too_short_b64 = base64.b64encode(b"short").decode("utf-8")
    with pytest.raises(ValueError, match="Failed to decrypt OAuth token"):
        decrypt_token(too_short_b64)


def test_aes_256_key_derivation_and_length():
    """Verify that AES-256 key is strictly 32 bytes (256 bits)."""
    key = _get_aes_gcm_key()
    assert isinstance(key, bytes)
    assert len(key) == 32, "AES-256 key must be exactly 32 bytes (256 bits)"


def test_aes_empty_string_handling():
    """Verify empty string edge cases return empty strings safely."""
    assert encrypt_token("") == ""
    assert decrypt_token("") == ""


# ==============================================================================
# 2. OAUTH 2.0 STATE PARAMETER SECURITY TESTS
# ==============================================================================

def test_oauth_state_encoding_contains_nonce_and_expiration():
    """Verify OAuth state parameter embeds tenant context, CSRF nonce, and expiration."""
    tenant_id = uuid.uuid4()
    agency_id = uuid.uuid4()

    state = encode_oauth_state(tenant_id=tenant_id, agency_id=agency_id, expires_in_seconds=300)
    assert isinstance(state, str)
    assert len(state) > 30

    decoded = decode_oauth_state(state)
    assert decoded["tenant_id"] == str(tenant_id)
    assert decoded["agency_id"] == str(agency_id)
    assert "nonce" in decoded
    assert len(decoded["nonce"]) >= 16, "CSRF nonce must be at least 16 hex characters"
    assert "exp" in decoded
    assert "iat" in decoded
    assert decoded["exp"] > decoded["iat"]


def test_oauth_state_csrf_nonce_uniqueness():
    """Verify that every generated state parameter produces a distinct cryptographic nonce."""
    tenant_id = uuid.uuid4()
    seen_nonces = set()
    count = 50

    for _ in range(count):
        st = encode_oauth_state(tenant_id=tenant_id)
        dec = decode_oauth_state(st)
        seen_nonces.add(dec["nonce"])

    assert len(seen_nonces) == count, "Every state parameter must contain a unique CSRF nonce"


def test_oauth_state_tamper_detection_on_tenant_id():
    """
    Verify that tampering with the tenant_id in the state parameter
    is detected by the HMAC-SHA256 signature and rejected.
    """
    legit_tenant = uuid.uuid4()
    attacker_tenant = uuid.uuid4()

    state = encode_oauth_state(tenant_id=legit_tenant)

    # Attacker intercepts state, decodes outer base64 container
    raw_outer = json.loads(base64.urlsafe_b64decode(state.encode("utf-8")).decode("utf-8"))
    payload_bytes = base64.urlsafe_b64decode(raw_outer["payload"].encode("utf-8"))
    payload_dict = json.loads(payload_bytes.decode("utf-8"))

    # Attacker alters tenant_id to hijack OAuth callback
    payload_dict["tenant_id"] = str(attacker_tenant)
    tampered_payload_bytes = json.dumps(payload_dict, sort_keys=True).encode("utf-8")
    raw_outer["payload"] = base64.urlsafe_b64encode(tampered_payload_bytes).decode("utf-8")
    # Attacker does NOT possess SECRET_KEY, so original signature remains
    tampered_state = base64.urlsafe_b64encode(json.dumps(raw_outer).encode("utf-8")).decode("utf-8")

    # decode_oauth_state MUST reject tampered state
    with pytest.raises(ValueError, match="tamper detected"):
        decode_oauth_state(tampered_state)


def test_oauth_state_tamper_detection_on_signature():
    """Verify that tampering with the HMAC signature itself is rejected."""
    tenant_id = uuid.uuid4()
    state = encode_oauth_state(tenant_id=tenant_id)

    raw_outer = json.loads(base64.urlsafe_b64decode(state.encode("utf-8")).decode("utf-8"))
    # Corrupt the signature
    raw_outer["sig"] = raw_outer["sig"][:-2] + "ff"
    tampered_state = base64.urlsafe_b64encode(json.dumps(raw_outer).encode("utf-8")).decode("utf-8")

    with pytest.raises(ValueError, match="tamper detected"):
        decode_oauth_state(tampered_state)


def test_oauth_state_expiration_rejected():
    """Verify that expired OAuth state parameters are rejected."""
    tenant_id = uuid.uuid4()
    # Create an expired state (expired 60 seconds ago)
    expired_state = encode_oauth_state(tenant_id=tenant_id, expires_in_seconds=-60)

    with pytest.raises(ValueError, match="expired"):
        decode_oauth_state(expired_state)


# ==============================================================================
# 3. CREDENTIAL AND PII MASKING IN STRUCTURED LOGS
# ==============================================================================

def test_mask_sensitive_credentials_in_payload():
    """Verify that tokens, secrets, passwords, and API keys are redacted in log payloads."""
    sensitive_payload = {
        "tenant_id": str(uuid.uuid4()),
        "access_token": "ya29.SecretAccessTokenValue123",
        "refresh_token": "1//SecretRefreshToken456",
        "encrypted_access_token": "base64EncryptedCiphertextValue789",
        "api_key": "sk-ant-SecretAnthropicKey000",
        "secret": "MySuperSecretKey",
        "password": "Password123!",
        "safe_field": "public_data",
    }

    masked = mask_sensitive_data(sensitive_payload)

    # Sensitive fields must be redacted
    assert masked["access_token"] == "[REDACTED_CREDENTIAL]"
    assert masked["refresh_token"] == "[REDACTED_CREDENTIAL]"
    assert masked["encrypted_access_token"] == "[REDACTED_CREDENTIAL]"
    assert masked["api_key"] == "[REDACTED_CREDENTIAL]"
    assert masked["secret"] == "[REDACTED_CREDENTIAL]"
    assert masked["password"] == "[REDACTED_CREDENTIAL]"

    # Non-sensitive fields preserved
    assert masked["safe_field"] == "public_data"


def test_mask_review_pii_comment_truncation():
    """Verify that long customer review text containing PII is truncated for INFO logging."""
    long_review_with_pii = (
        "My name is John Doe, phone 555-0199, SSN 000-12-3456. "
        "I visited the clinic on Tuesday and was treated horribly by the staff. "
        "Here are private medical details that should not be in public server logs."
    )
    payload = {
        "review_id": str(uuid.uuid4()),
        "comment": long_review_with_pii,
    }

    masked = mask_sensitive_data(payload)
    assert "[TRUNCATED_PII]" in masked["comment"]
    assert "SSN" not in masked["comment"]
    assert "private medical details" not in masked["comment"]


def test_logger_dispatches_without_raw_token_or_full_pii(caplog):
    """
    Verify that NotificationDispatcher logs notifications at INFO level
    without exposing raw OAuth tokens or full review PII.
    """
    caplog.set_level(logging.INFO)
    dispatcher = NotificationDispatcher(MockNotificationRecorder())

    raw_token = "ya29.UltraSecretAccessTokenNeverToAppearInLogs"
    full_pii_comment = "Alice Smith phone 555-8888 private sensitive medical complaint text goes here."

    payload = {
        "tenant_id": str(uuid.uuid4()),
        "access_token": raw_token,
        "comment": full_pii_comment,
    }

    dispatcher.dispatch("critical_event", payload)

    captured_logs = caplog.text
    # Raw secrets must NOT appear in log text
    assert raw_token not in captured_logs, "Raw OAuth token must NEVER be logged"
    assert "[REDACTED_CREDENTIAL]" in captured_logs
    assert full_pii_comment not in captured_logs, "Full review PII must NEVER be logged"
    assert "[TRUNCATED_PII]" in captured_logs
