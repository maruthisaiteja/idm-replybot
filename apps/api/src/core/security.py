import base64
import os
from typing import Optional
import bcrypt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from src.core.config import settings

def hash_password(password: str) -> str:
    """Hash plain text password using bcrypt with salt."""
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except Exception:
        return False

def _get_aes_gcm_key() -> bytes:
    """Retrieve and decode 32-byte AES-256-GCM encryption key."""
    raw_key = settings.TOKEN_ENCRYPTION_KEY
    try:
        decoded = base64.b64decode(raw_key)
        if len(decoded) == 32:
            return decoded
    except Exception:
        pass
    # Fallback / deterministic derivation for key length safety
    key_bytes = raw_key.encode("utf-8")
    return (key_bytes + b"0" * 32)[:32]

def encrypt_token(plain_token: str) -> str:
    """
    Encrypt sensitive OAuth tokens using AES-256-GCM.
    Prepends a 12-byte cryptographic nonce to the ciphertext.
    Returns base64-encoded string.
    """
    if not plain_token:
        return ""
    key = _get_aes_gcm_key()
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)  # 96-bit nonce standard for GCM
    ciphertext = aesgcm.encrypt(nonce, plain_token.encode("utf-8"), None)
    payload = nonce + ciphertext
    return base64.b64encode(payload).decode("utf-8")

def decrypt_token(encrypted_token: str) -> str:
    """
    Decrypt AES-256-GCM encrypted token.
    Extracts 12-byte nonce and decrypts ciphertext.
    """
    if not encrypted_token:
        return ""
    try:
        key = _get_aes_gcm_key()
        aesgcm = AESGCM(key)
        payload = base64.b64decode(encrypted_token.encode("utf-8"))
        if len(payload) < 12:
            raise ValueError("Invalid encrypted payload length")
        nonce = payload[:12]
        ciphertext = payload[12:]
        decrypted = aesgcm.decrypt(nonce, ciphertext, None)
        return decrypted.decode("utf-8")
    except Exception as exc:
        raise ValueError(f"Failed to decrypt OAuth token: {str(exc)}") from exc
