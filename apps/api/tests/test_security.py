import pytest
from src.core.security import (
    hash_password,
    verify_password,
    encrypt_token,
    decrypt_token,
)

def test_password_hashing():
    pw = "SuperSecretPassword123!"
    hashed = hash_password(pw)
    assert hashed != pw
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False

def test_token_encryption_decryption():
    raw_token = "ya29.a0ARrdaM8MockGoogleOAuthRefreshTokenValue123456789"
    encrypted = encrypt_token(raw_token)
    assert encrypted != raw_token
    assert len(encrypted) > 20

    decrypted = decrypt_token(encrypted)
    assert decrypted == raw_token

def test_empty_token_encryption():
    assert encrypt_token("") == ""
    assert decrypt_token("") == ""
