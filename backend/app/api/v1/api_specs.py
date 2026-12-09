"""API Spec upload/parsing, AI API test case generation, and Playwright API script endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.v1.ai_configs import resolve_ai_config
from app.core.database import DatabaseRepository, get_db
from app.core.security import CurrentUser, get_current_user
from app.models.schemas import (
    APISpecCreate,
    APISpecResponse,
    AutomationScriptResponse,
    GenerateAPITestsRequest,
    GenerateScriptRequest,
    ProjectResponse,
    TestCaseResponse,
)
from app.services.automation.playwright_generator import (
    generate_api_spec_template,
    sanitize_file_name,
)
from app.services.llm.base import LLMError
from app.services.llm.generator import (
    generate_playwright_code,
    generate_test_cases_from_api_spec,
)
from app.services.parsers.openapi_parser import OpenAPIParseError, parse_api_spec

router = APIRouter(prefix="/api-specs", tags=["api-specs"])


def _verify_project(db: DatabaseRepository, project_id: str, user_id: str) -> dict:
    project = db.get("projects", project_id, filters={"user_id": user_id})
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


@router.get("", response_model=list[APISpecResponse])
def list_api_specs(
    project_id: Optional[str] = Query(default=None),
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> list[dict]:
    filters: dict = {"user_id": current_user.id}
    if project_id:
        filters["project_id"] = project_id
    return db.list("api_specs", filters=filters)


@router.post("", response_model=APISpecResponse, status_code=status.HTTP_201_CREATED)
def create_api_spec(
    payload: APISpecCreate,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    project = _verify_project(db, payload.project_id, current_user.id)
    try:
        endpoints, extracted_base_url = parse_api_spec(payload.raw_spec, payload.spec_format)
    except OpenAPIParseError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    data = {
        "project_id": payload.project_id,
        "user_id": current_user.id,
        "name": payload.name,
        "spec_format": payload.spec_format,
        "raw_spec": payload.raw_spec,
        "parsed_endpoints": [ep.model_dump() for ep in endpoints],
        "base_url": payload.base_url or extracted_base_url or project.get("base_url"),
    }
    return db.create("api_specs", data)


@router.get("/{spec_id}", response_model=APISpecResponse)
def get_api_spec(
    spec_id: str,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    spec = db.get("api_specs", spec_id, filters={"user_id": current_user.id})
    if not spec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API spec not found")
    return spec


@router.post("/{spec_id}/generate-test-cases", response_model=list[TestCaseResponse])
async def generate_api_test_cases(
    spec_id: str,
    payload: GenerateAPITestsRequest = GenerateAPITestsRequest(),
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> list[dict]:
    spec_row = db.get("api_specs", spec_id, filters={"user_id": current_user.id})
    if not spec_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API spec not found")

    api_spec = APISpecResponse(**spec_row)
    project_row = db.get("projects", api_spec.project_id, filters={"user_id": current_user.id})
    project = ProjectResponse(**project_row) if project_row else None
    ai_config = resolve_ai_config(db, current_user.id, payload.ai_config_id)

    try:
        generated_cases = await generate_test_cases_from_api_spec(
            endpoints=api_spec.parsed_endpoints,
            ai_config=ai_config,
            project=project,
            api_spec=api_spec,
            count_per_endpoint=payload.count_per_endpoint,
        )
    except LLMError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    created_rows: list[dict] = []
    for idx, tc in enumerate(generated_cases, start=1):
        tc_data = tc.model_dump()
        tc_data["project_id"] = api_spec.project_id
        tc_data["api_spec_id"] = spec_id
        tc_data["user_id"] = current_user.id
        if not tc_data.get("case_key"):
            tc_data["case_key"] = f"TC-API-{idx:03d}"
        created_rows.append(db.create("test_cases", tc_data))

    return created_rows


@router.post(
    "/{spec_id}/generate-playwright",
    response_model=AutomationScriptResponse,
    status_code=status.HTTP_201_CREATED,
)
async def generate_playwright_from_api_spec(
    spec_id: str,
    payload: GenerateScriptRequest = GenerateScriptRequest(),
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    spec_row = db.get("api_specs", spec_id, filters={"user_id": current_user.id})
    if not spec_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API spec not found")

    api_spec = APISpecResponse(**spec_row)
    project_row = db.get("projects", api_spec.project_id, filters={"user_id": current_user.id})
    base_url = payload.base_url or api_spec.base_url or (project_row.get("base_url") if project_row else None)

    code: str
    try:
        ai_config = resolve_ai_config(db, current_user.id, payload.ai_config_id)
        code, _ = await generate_playwright_code(
            ai_config=ai_config,
            api_spec=api_spec,
            base_url=base_url,
        )
    except HTTPException as exc:
        if exc.status_code == status.HTTP_400_BAD_REQUEST and not payload.ai_config_id:
            code = generate_api_spec_template(api_spec=api_spec, base_url=base_url)
        else:
            raise
    except LLMError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    script_name = f"{api_spec.name} API Suite"
    script_data = {
        "project_id": api_spec.project_id,
        "user_id": current_user.id,
        "test_case_id": None,
        "api_spec_id": spec_id,
        "name": script_name,
        "file_name": sanitize_file_name(api_spec.name, default="api-suite"),
        "framework": "playwright",
        "script_type": "api",
        "code": code,
    }
    return db.create("automation_scripts", script_data)


@router.delete("/{spec_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_api_spec(
    spec_id: str,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> None:
    deleted = db.delete("api_specs", spec_id, filters={"user_id": current_user.id})
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API spec not found")
