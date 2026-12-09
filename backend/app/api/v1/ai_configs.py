"""AI Provider Configs (BYOK) CRUD endpoints and resolution helper."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.config import get_settings
from app.core.database import DatabaseRepository, get_db
from app.core.security import (
    CurrentUser,
    decrypt_api_key,
    encrypt_api_key,
    get_current_user,
    mask_api_key,
)
from app.models.schemas import (
    AIProviderConfigCreate,
    AIProviderConfigInternal,
    AIProviderConfigResponse,
    AIProviderConfigUpdate,
)

router = APIRouter(prefix="/ai-configs", tags=["ai-configs"])


def _to_response(row: dict) -> dict:
    encrypted = row.get("encrypted_api_key") or ""
    try:
        plain = decrypt_api_key(encrypted) if encrypted else ""
    except ValueError:
        plain = ""
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "provider": row["provider"],
        "model_name": row["model_name"],
        "base_url": row.get("base_url"),
        "is_default": bool(row.get("is_default", False)),
        "api_key_masked": mask_api_key(plain) if plain else "****",
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _clear_default_for_user(db: DatabaseRepository, user_id: str, exclude_id: Optional[str] = None) -> None:
    existing = db.list("ai_provider_configs", filters={"user_id": user_id})
    for row in existing:
        if row.get("is_default") and row["id"] != exclude_id:
            db.update("ai_provider_configs", row["id"], {"is_default": False}, filters={"user_id": user_id})


def resolve_ai_config(
    db: DatabaseRepository,
    user_id: str,
    ai_config_id: Optional[str] = None,
) -> AIProviderConfigInternal:
    """Resolve decrypted AIProviderConfigInternal for the user, with env fallback."""
    row: Optional[dict] = None
    if ai_config_id:
        row = db.get("ai_provider_configs", ai_config_id, filters={"user_id": user_id})
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI provider config not found")
    else:
        configs = db.list("ai_provider_configs", filters={"user_id": user_id})
        row = next((c for c in configs if c.get("is_default")), configs[0] if configs else None)

    if row:
        try:
            plain_key = decrypt_api_key(row.get("encrypted_api_key") or "")
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Stored API key could not be decrypted. Please re-save your AI provider config.",
            ) from exc
        return AIProviderConfigInternal(
            id=row["id"],
            user_id=row["user_id"],
            provider=row["provider"],
            model_name=row["model_name"],
            base_url=row.get("base_url"),
            is_default=bool(row.get("is_default", False)),
            api_key=plain_key,
        )

    settings = get_settings()
    if settings.GEMINI_API_KEY:
        return AIProviderConfigInternal(
            id="env-gemini",
            user_id=user_id,
            provider="gemini",
            model_name="gemini-3.5-flash-lite",
            is_default=True,
            api_key=settings.GEMINI_API_KEY,
        )
    if settings.OPENAI_API_KEY:
        return AIProviderConfigInternal(
            id="env-openai",
            user_id=user_id,
            provider="openai",
            model_name="gpt-4o-mini",
            is_default=True,
            api_key=settings.OPENAI_API_KEY,
        )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="No AI provider configured. Add an AI provider config in Settings > AI Providers.",
    )


@router.get("", response_model=list[AIProviderConfigResponse])
def list_ai_configs(
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> list[dict]:
    rows = db.list("ai_provider_configs", filters={"user_id": current_user.id})
    return [_to_response(r) for r in rows]


@router.post("", response_model=AIProviderConfigResponse, status_code=status.HTTP_201_CREATED)
def create_ai_config(
    payload: AIProviderConfigCreate,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    if payload.is_default:
        _clear_default_for_user(db, current_user.id)

    data = {
        "user_id": current_user.id,
        "provider": payload.provider,
        "model_name": payload.model_name,
        "base_url": payload.base_url,
        "encrypted_api_key": encrypt_api_key(payload.api_key),
        "is_default": payload.is_default,
    }
    created = db.create("ai_provider_configs", data)
    return _to_response(created)


@router.patch("/{config_id}", response_model=AIProviderConfigResponse)
def update_ai_config(
    config_id: str,
    payload: AIProviderConfigUpdate,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    existing = db.get("ai_provider_configs", config_id, filters={"user_id": current_user.id})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI provider config not found")

    updates = payload.model_dump(exclude_unset=True)
    if "api_key" in updates:
        raw_key = updates.pop("api_key")
        if raw_key:
            updates["encrypted_api_key"] = encrypt_api_key(raw_key)
    if updates.get("is_default"):
        _clear_default_for_user(db, current_user.id, exclude_id=config_id)

    if not updates:
        return _to_response(existing)

    updated = db.update("ai_provider_configs", config_id, updates, filters={"user_id": current_user.id})
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI provider config not found")
    return _to_response(updated)


@router.delete("/{config_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ai_config(
    config_id: str,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> None:
    deleted = db.delete("ai_provider_configs", config_id, filters={"user_id": current_user.id})
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI provider config not found")
