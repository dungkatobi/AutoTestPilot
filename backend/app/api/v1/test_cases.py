"""Test Cases CRUD endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.database import DatabaseRepository, get_db
from app.core.security import CurrentUser, get_current_user
from app.models.schemas import (
    TestCaseCreate,
    TestCaseResponse,
    TestCaseUpdate,
    TestPriority,
    TestStatus,
    TestType,
)

router = APIRouter(prefix="/test-cases", tags=["test-cases"])


@router.get("", response_model=list[TestCaseResponse])
def list_test_cases(
    project_id: Optional[str] = Query(default=None),
    status_filter: Optional[TestStatus] = Query(default=None, alias="status"),
    priority: Optional[TestPriority] = Query(default=None),
    test_type: Optional[TestType] = Query(default=None),
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> list[dict]:
    filters: dict = {"user_id": current_user.id}
    if project_id:
        filters["project_id"] = project_id
    if status_filter:
        filters["status"] = status_filter
    if priority:
        filters["priority"] = priority
    if test_type:
        filters["test_type"] = test_type
    return db.list("test_cases", filters=filters)


@router.post("", response_model=TestCaseResponse, status_code=status.HTTP_201_CREATED)
def create_test_case(
    payload: TestCaseCreate,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    project = db.get("projects", payload.project_id, filters={"user_id": current_user.id})
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    data = payload.model_dump()
    data["user_id"] = current_user.id
    return db.create("test_cases", data)


@router.get("/{test_case_id}", response_model=TestCaseResponse)
def get_test_case(
    test_case_id: str,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    row = db.get("test_cases", test_case_id, filters={"user_id": current_user.id})
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
    return row


@router.patch("/{test_case_id}", response_model=TestCaseResponse)
def update_test_case(
    test_case_id: str,
    payload: TestCaseUpdate,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        row = db.get("test_cases", test_case_id, filters={"user_id": current_user.id})
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
        return row
    row = db.update("test_cases", test_case_id, updates, filters={"user_id": current_user.id})
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
    return row


@router.delete("/{test_case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_test_case(
    test_case_id: str,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> None:
    deleted = db.delete("test_cases", test_case_id, filters={"user_id": current_user.id})
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
