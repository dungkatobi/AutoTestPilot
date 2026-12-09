"""Automation script generation, download, server execution, and test run endpoints."""

from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.api.v1.ai_configs import resolve_ai_config
from app.core.database import DatabaseRepository, get_db
from app.core.security import CurrentUser, get_current_user
from app.models.schemas import (
    APISpecResponse,
    AutomationScriptResponse,
    AutomationScriptUpdate,
    GenerateScriptRequest,
    RunScriptRequest,
    ScriptType,
    TestCaseResponse,
    TestRunResponse,
)
from app.services.automation.playwright_generator import (
    generate_api_spec_template,
    generate_ui_spec_template,
    sanitize_file_name,
)
from app.services.automation.playwright_runner import run_playwright_script
from app.services.llm.base import LLMError
from app.services.llm.generator import generate_playwright_code

router = APIRouter(prefix="/automation", tags=["automation"])


@router.get("/scripts", response_model=list[AutomationScriptResponse])
def list_scripts(
    project_id: Optional[str] = Query(default=None),
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> list[dict]:
    filters: dict = {"user_id": current_user.id}
    if project_id:
        filters["project_id"] = project_id
    return db.list("automation_scripts", filters=filters)


@router.post(
    "/generate",
    response_model=AutomationScriptResponse,
    status_code=status.HTTP_201_CREATED,
)
async def generate_automation_script(
    payload: GenerateScriptRequest,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    if not payload.test_case_id and not payload.api_spec_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either test_case_id or api_spec_id must be provided.",
        )

    test_case: Optional[TestCaseResponse] = None
    api_spec: Optional[APISpecResponse] = None
    project_id = payload.project_id

    if payload.test_case_id:
        tc_row = db.get("test_cases", payload.test_case_id, filters={"user_id": current_user.id})
        if not tc_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found")
        test_case = TestCaseResponse(**tc_row)
        project_id = project_id or test_case.project_id

    if payload.api_spec_id:
        spec_row = db.get("api_specs", payload.api_spec_id, filters={"user_id": current_user.id})
        if not spec_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API spec not found")
        api_spec = APISpecResponse(**spec_row)
        project_id = project_id or api_spec.project_id

    if not project_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="project_id is required")

    project_row = db.get("projects", project_id, filters={"user_id": current_user.id})
    if not project_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    base_url = (
        payload.base_url
        or (api_spec.base_url if api_spec else None)
        or project_row.get("base_url")
    )

    script_type: ScriptType = (
        "api"
        if (api_spec is not None and test_case is None)
        or (test_case is not None and test_case.test_type == "api")
        else "ui"
    )

    code: str
    try:
        ai_config = resolve_ai_config(db, current_user.id, payload.ai_config_id)
        code, script_type = await generate_playwright_code(
            ai_config=ai_config,
            test_case=test_case,
            api_spec=api_spec,
            base_url=base_url,
        )
    except HTTPException as exc:
        if exc.status_code == status.HTTP_400_BAD_REQUEST and not payload.ai_config_id:
            if api_spec is not None and test_case is None:
                code = generate_api_spec_template(api_spec=api_spec, base_url=base_url)
            elif test_case is not None:
                code = generate_ui_spec_template(test_case=test_case, base_url=base_url)
            else:
                raise
        else:
            raise
    except LLMError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    name = (
        test_case.title
        if test_case is not None
        else (f"{api_spec.name} API Suite" if api_spec else "Playwright Script")
    )
    script_data = {
        "project_id": project_id,
        "user_id": current_user.id,
        "test_case_id": test_case.id if test_case else None,
        "api_spec_id": api_spec.id if api_spec else None,
        "name": name[:255],
        "file_name": sanitize_file_name(name),
        "framework": "playwright",
        "script_type": script_type,
        "code": code,
    }
    return db.create("automation_scripts", script_data)


@router.get("/scripts/{script_id}", response_model=AutomationScriptResponse)
def get_script(
    script_id: str,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    script = db.get("automation_scripts", script_id, filters={"user_id": current_user.id})
    if not script:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation script not found")
    return script


@router.patch("/scripts/{script_id}", response_model=AutomationScriptResponse)
def update_script(
    script_id: str,
    payload: AutomationScriptUpdate,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    updates = payload.model_dump(exclude_unset=True)
    if "file_name" in updates and updates["file_name"]:
        updates["file_name"] = sanitize_file_name(updates["file_name"])
    updated = db.update(
        "automation_scripts",
        script_id,
        updates,
        filters={"user_id": current_user.id},
    )
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation script not found")
    return updated


@router.delete("/scripts/{script_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_script(
    script_id: str,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> None:
    deleted = db.delete("automation_scripts", script_id, filters={"user_id": current_user.id})
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation script not found")


@router.get("/scripts/{script_id}/download")
def download_script(
    script_id: str,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> Response:
    script = db.get("automation_scripts", script_id, filters={"user_id": current_user.id})
    if not script:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation script not found")

    file_name = sanitize_file_name(script.get("file_name") or script.get("name") or "test")
    return Response(
        content=script["code"],
        media_type="text/typescript; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{file_name}"'},
    )


@router.post("/scripts/{script_id}/run", response_model=TestRunResponse)
async def run_script_on_server(
    script_id: str,
    payload: RunScriptRequest = RunScriptRequest(),
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    script = db.get("automation_scripts", script_id, filters={"user_id": current_user.id})
    if not script:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation script not found")

    project = db.get("projects", script["project_id"], filters={"user_id": current_user.id})
    base_url = payload.base_url or (project.get("base_url") if project else None)
    file_name = sanitize_file_name(script.get("file_name") or script.get("name") or "test")

    started_at = datetime.now(timezone.utc).isoformat()
    run_row = db.create(
        "test_runs",
        {
            "project_id": script["project_id"],
            "script_id": script_id,
            "user_id": current_user.id,
            "status": "running",
            "stdout": "",
            "stderr": "",
            "screenshots": [],
            "started_at": started_at,
        },
    )

    result = await run_playwright_script(
        code=script["code"],
        file_name=file_name,
        base_url=base_url,
        timeout_seconds=payload.timeout_seconds or 60,
    )

    completed_at = datetime.now(timezone.utc).isoformat()
    updated_run = db.update(
        "test_runs",
        run_row["id"],
        {
            "status": result.status,
            "duration_ms": result.duration_ms,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "screenshots": result.screenshots,
            "report_json": result.report_json,
            "error_message": result.error_message,
            "completed_at": completed_at,
        },
        filters={"user_id": current_user.id},
    )
    return updated_run or run_row


@router.get("/runs", response_model=list[TestRunResponse])
def list_test_runs(
    project_id: Optional[str] = Query(default=None),
    script_id: Optional[str] = Query(default=None),
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> list[dict]:
    filters: dict = {"user_id": current_user.id}
    if project_id:
        filters["project_id"] = project_id
    if script_id:
        filters["script_id"] = script_id
    return db.list("test_runs", filters=filters)
