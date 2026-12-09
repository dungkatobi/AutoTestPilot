"""Requirements upload, parsing, and AI test case generation endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status

from app.api.v1.ai_configs import resolve_ai_config
from app.core.database import DatabaseRepository, get_db
from app.core.security import CurrentUser, get_current_user
from app.models.schemas import (
    GenerateTestCasesRequest,
    ProjectResponse,
    RequirementCreate,
    RequirementResponse,
    TestCaseResponse,
)
from app.services.llm.base import LLMError
from app.services.parsers.document_parser import DocumentParseError, parse_document

router = APIRouter(prefix="/requirements", tags=["requirements"])


def _verify_project(db: DatabaseRepository, project_id: str, user_id: str) -> dict:
    project = db.get("projects", project_id, filters={"user_id": user_id})
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


@router.get("", response_model=list[RequirementResponse])
def list_requirements(
    project_id: Optional[str] = Query(default=None),
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> list[dict]:
    filters: dict = {"user_id": current_user.id}
    if project_id:
        filters["project_id"] = project_id
    return db.list("requirements", filters=filters)


@router.post("", response_model=RequirementResponse, status_code=status.HTTP_201_CREATED)
def create_requirement(
    payload: RequirementCreate,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    _verify_project(db, payload.project_id, current_user.id)
    data = payload.model_dump()
    data["user_id"] = current_user.id
    return db.create("requirements", data)


@router.post("/upload", response_model=RequirementResponse, status_code=status.HTTP_201_CREATED)
async def upload_requirement_file(
    project_id: str = Form(...),
    title: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    _verify_project(db, project_id, current_user.id)
    filename = file.filename or "requirement.txt"
    content = await file.read()
    try:
        source_type, extracted_text = parse_document(content, filename)
    except DocumentParseError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    data = {
        "project_id": project_id,
        "user_id": current_user.id,
        "title": (title or filename).strip(),
        "source_type": source_type,
        "file_name": filename,
        "raw_content": extracted_text,
    }
    return db.create("requirements", data)


@router.post("/{requirement_id}/generate-test-cases", response_model=list[TestCaseResponse])
async def generate_test_cases_for_requirement(
    requirement_id: str,
    payload: GenerateTestCasesRequest = GenerateTestCasesRequest(),
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> list[dict]:
    req = db.get("requirements", requirement_id, filters={"user_id": current_user.id})
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found")

    project_row = db.get("projects", req["project_id"], filters={"user_id": current_user.id})
    project = ProjectResponse(**project_row) if project_row else None
    ai_config = resolve_ai_config(db, current_user.id, payload.ai_config_id)

    from app.services.llm.generator import generate_test_cases_from_requirement

    try:
        generated_cases = await generate_test_cases_from_requirement(
            requirement_text=req["raw_content"],
            ai_config=ai_config,
            project=project,
            count=payload.count,
        )
    except LLMError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    created_rows: list[dict] = []
    for idx, tc in enumerate(generated_cases, start=1):
        tc_data = tc.model_dump() if hasattr(tc, "model_dump") else dict(tc)
        tc_data["project_id"] = req["project_id"]
        tc_data["requirement_id"] = requirement_id
        tc_data["user_id"] = current_user.id
        if not tc_data.get("case_key"):
            tc_data["case_key"] = f"TC-REQ-{idx:03d}"
        created_rows.append(db.create("test_cases", tc_data))

    return created_rows


@router.delete("/{requirement_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_requirement(
    requirement_id: str,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> None:
    deleted = db.delete("requirements", requirement_id, filters={"user_id": current_user.id})
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requirement not found")
