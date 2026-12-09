"""Database repository abstraction with Supabase and in-memory implementations."""

from abc import ABC, abstractmethod
from copy import deepcopy
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Optional
from uuid import uuid4

from app.core.config import get_settings


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class DatabaseRepository(ABC):
    """Abstract repository interface for CRUD operations across tables."""

    @abstractmethod
    def list(
        self,
        table: str,
        filters: Optional[dict[str, Any]] = None,
        order_by: Optional[str] = "created_at",
        desc: bool = True,
        limit: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        """Return rows matching optional equality filters."""

    @abstractmethod
    def get(
        self,
        table: str,
        record_id: str,
        filters: Optional[dict[str, Any]] = None,
    ) -> Optional[dict[str, Any]]:
        """Return a single row by ID (and optional filters), or None."""

    @abstractmethod
    def create(self, table: str, data: dict[str, Any]) -> dict[str, Any]:
        """Insert a new row and return the persisted record."""

    @abstractmethod
    def update(
        self,
        table: str,
        record_id: str,
        data: dict[str, Any],
        filters: Optional[dict[str, Any]] = None,
    ) -> Optional[dict[str, Any]]:
        """Update an existing row by ID and return it, or None if not found."""

    @abstractmethod
    def delete(
        self,
        table: str,
        record_id: str,
        filters: Optional[dict[str, Any]] = None,
    ) -> bool:
        """Delete a row by ID. Returns True if a row was deleted."""


class InMemoryRepository(DatabaseRepository):
    """Thread-safe-enough in-memory repository for unit tests and local dev without Supabase."""

    def __init__(self) -> None:
        self._tables: dict[str, dict[str, dict[str, Any]]] = {}

    def clear(self) -> None:
        """Remove all records from all tables (useful in pytest fixtures)."""
        self._tables.clear()

    def _table(self, name: str) -> dict[str, dict[str, Any]]:
        return self._tables.setdefault(name, {})

    @staticmethod
    def _matches(row: dict[str, Any], filters: Optional[dict[str, Any]]) -> bool:
        if not filters:
            return True
        return all(row.get(k) == v for k, v in filters.items())

    def list(
        self,
        table: str,
        filters: Optional[dict[str, Any]] = None,
        order_by: Optional[str] = "created_at",
        desc: bool = True,
        limit: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        rows = [
            deepcopy(row)
            for row in self._table(table).values()
            if self._matches(row, filters)
        ]
        if order_by:
            rows.sort(key=lambda r: str(r.get(order_by) or ""), reverse=desc)
        if limit is not None and limit >= 0:
            rows = rows[:limit]
        return rows

    def get(
        self,
        table: str,
        record_id: str,
        filters: Optional[dict[str, Any]] = None,
    ) -> Optional[dict[str, Any]]:
        row = self._table(table).get(record_id)
        if row is None or not self._matches(row, filters):
            return None
        return deepcopy(row)

    def create(self, table: str, data: dict[str, Any]) -> dict[str, Any]:
        payload = deepcopy(data)
        record_id = str(payload.get("id") or uuid4())
        now = _now_iso()
        payload["id"] = record_id
        payload.setdefault("created_at", now)
        if table in {"projects", "ai_provider_configs", "test_cases", "automation_scripts"}:
            payload.setdefault("updated_at", now)
        self._table(table)[record_id] = payload
        return deepcopy(payload)

    def update(
        self,
        table: str,
        record_id: str,
        data: dict[str, Any],
        filters: Optional[dict[str, Any]] = None,
    ) -> Optional[dict[str, Any]]:
        existing = self._table(table).get(record_id)
        if existing is None or not self._matches(existing, filters):
            return None
        updated = deepcopy(existing)
        for key, value in data.items():
            if key != "id":
                updated[key] = deepcopy(value)
        if "updated_at" in updated or table in {
            "projects",
            "ai_provider_configs",
            "test_cases",
            "automation_scripts",
        }:
            updated["updated_at"] = _now_iso()
        self._table(table)[record_id] = updated
        return deepcopy(updated)

    def delete(
        self,
        table: str,
        record_id: str,
        filters: Optional[dict[str, Any]] = None,
    ) -> bool:
        existing = self._table(table).get(record_id)
        if existing is None or not self._matches(existing, filters):
            return False
        del self._table(table)[record_id]
        return True


class SupabaseRepository(DatabaseRepository):
    """Supabase PostgREST repository backed by supabase-py."""

    def __init__(self, url: str, service_role_key: str) -> None:
        from supabase import create_client

        self._client = create_client(url, service_role_key)

    def list(
        self,
        table: str,
        filters: Optional[dict[str, Any]] = None,
        order_by: Optional[str] = "created_at",
        desc: bool = True,
        limit: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        query = self._client.table(table).select("*")
        if filters:
            for key, value in filters.items():
                query = query.eq(key, value)
        if order_by:
            query = query.order(order_by, desc=desc)
        if limit is not None:
            query = query.limit(limit)
        res = query.execute()
        return list(res.data or [])

    def get(
        self,
        table: str,
        record_id: str,
        filters: Optional[dict[str, Any]] = None,
    ) -> Optional[dict[str, Any]]:
        query = self._client.table(table).select("*").eq("id", record_id)
        if filters:
            for key, value in filters.items():
                query = query.eq(key, value)
        res = query.limit(1).execute()
        rows = res.data or []
        return rows[0] if rows else None

    def create(self, table: str, data: dict[str, Any]) -> dict[str, Any]:
        res = self._client.table(table).insert(data).execute()
        rows = res.data or []
        if not rows:
            raise RuntimeError(f"Supabase insert into {table} returned no rows")
        return rows[0]

    def update(
        self,
        table: str,
        record_id: str,
        data: dict[str, Any],
        filters: Optional[dict[str, Any]] = None,
    ) -> Optional[dict[str, Any]]:
        query = self._client.table(table).update(data).eq("id", record_id)
        if filters:
            for key, value in filters.items():
                query = query.eq(key, value)
        res = query.execute()
        rows = res.data or []
        return rows[0] if rows else None

    def delete(
        self,
        table: str,
        record_id: str,
        filters: Optional[dict[str, Any]] = None,
    ) -> bool:
        query = self._client.table(table).delete().eq("id", record_id)
        if filters:
            for key, value in filters.items():
                query = query.eq(key, value)
        res = query.execute()
        return bool(res.data)


_IN_MEMORY_DB = InMemoryRepository()


@lru_cache
def _get_supabase_repo(url: str, key: str) -> SupabaseRepository:
    return SupabaseRepository(url, key)


def get_db() -> DatabaseRepository:
    """FastAPI dependency returning SupabaseRepository if configured, else InMemoryRepository."""
    settings = get_settings()
    if settings.is_supabase_configured:
        return _get_supabase_repo(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_ROLE_KEY)
    return _IN_MEMORY_DB


def reset_in_memory_db() -> None:
    """Clear the singleton in-memory repository (for test isolation)."""
    _IN_MEMORY_DB.clear()
