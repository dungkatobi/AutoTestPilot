"""Security utilities: Fernet BYOK key encryption and Supabase JWT auth dependency."""

import base64
import hashlib
from functools import lru_cache
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.core.config import get_settings

DEV_USER_ID = "00000000-0000-0000-0000-000000000001"
DEV_USER_EMAIL = "dev@testpilot.ai"

_bearer_scheme = HTTPBearer(auto_error=False)
_EPHEMERAL_DEV_KEY = Fernet.generate_key()


class CurrentUser(BaseModel):
    """Authenticated user context extracted from Supabase JWT or dev fallback."""

    id: str
    email: Optional[str] = None
    role: str = "authenticated"


@lru_cache
def _get_fernet(raw_key: str) -> Fernet:
    """Build a Fernet instance from ENCRYPTION_KEY, deriving a 32-byte key if needed."""
    stripped = raw_key.strip()
    if not stripped:
        return Fernet(_EPHEMERAL_DEV_KEY)
    try:
        return Fernet(stripped.encode("utf-8"))
    except (ValueError, TypeError):
        digest = hashlib.sha256(stripped.encode("utf-8")).digest()
        derived = base64.urlsafe_b64encode(digest)
        return Fernet(derived)


def encrypt_api_key(plain_key: str) -> str:
    """Encrypt a plaintext API key using Fernet symmetric encryption."""
    if not plain_key:
        return ""
    settings = get_settings()
    fernet = _get_fernet(settings.ENCRYPTION_KEY)
    return fernet.encrypt(plain_key.encode("utf-8")).decode("utf-8")


def decrypt_api_key(encrypted_key: str) -> str:
    """Decrypt a Fernet-encrypted API key back to plaintext."""
    if not encrypted_key:
        return ""
    settings = get_settings()
    fernet = _get_fernet(settings.ENCRYPTION_KEY)
    try:
        return fernet.decrypt(encrypted_key.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt API key with current ENCRYPTION_KEY") from exc


def mask_api_key(plain_key: str) -> str:
    """Return a masked representation of an API key for safe API responses."""
    if not plain_key:
        return ""
    if len(plain_key) <= 8:
        return "*" * len(plain_key)
    return f"{plain_key[:4]}...{plain_key[-4:]}"


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> CurrentUser:
    """Validate Supabase JWT Bearer token, with clean dev-mode fallback when unconfigured."""
    settings = get_settings()

    if not settings.is_supabase_configured:
        if credentials and credentials.credentials.startswith("dev-user:"):
            custom_id = credentials.credentials.split(":", 1)[1].strip() or DEV_USER_ID
            return CurrentUser(id=custom_id, email=DEV_USER_EMAIL)
        return CurrentUser(id=DEV_USER_ID, email=DEV_USER_EMAIL)

    if credentials is None or not credentials.credentials:
        if settings.DEV_MODE:
            return CurrentUser(id=DEV_USER_ID, email=DEV_USER_EMAIL)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    try:
        from supabase import create_client

        client = create_client(settings.SUPABASE_URL, settings.SUPABASE_ANON_KEY or settings.SUPABASE_SERVICE_ROLE_KEY)
        user_response = client.auth.get_user(token)
        user = getattr(user_response, "user", None)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return CurrentUser(
            id=str(user.id),
            email=getattr(user, "email", None),
            role=getattr(user, "role", "authenticated") or "authenticated",
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Authentication failed: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
