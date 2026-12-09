"""Excel export and export logs endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response

from app.core.database import DatabaseRepository, get_db
from app.core.security import CurrentUser, get_current_user
from app.models.schemas import ExportLogResponse, ExportRequest
from app.services.exporter.excel_exporter import export_test_cases_to_excel

router = APIRouter(prefix="/exports", tags=["exports"])


@router.get("/logs", response_model=list[ExportLogResponse])
def list_export_logs(
    project_id: Optional[str] = Query(default=None),
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> list[dict]:
    filters: dict = {"user_id": current_user.id}
    if project_id:
        filters["project_id"] = project_id
    return db.list("export_logs", filters=filters)


@router.post("/excel")
def export_excel(
    payload: ExportRequest,
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> Response:
    project = db.get("projects", payload.project_id, filters={"user_id": current_user.id})
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    filters: dict = {"user_id": current_user.id, "project_id": payload.project_id}
    if payload.status:
        filters["status"] = payload.status
    if payload.priority:
        filters["priority"] = payload.priority

    cases = db.list("test_cases", filters=filters)
    if payload.test_case_ids:
        id_set = set(payload.test_case_ids)
        cases = [c for c in cases if c["id"] in id_set]

    xlsx_bytes = export_test_cases_to_excel(cases, project_name=project["name"])
    safe_name = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in project["name"]).strip("_") or "project"
    file_name = f"{safe_name}_test_cases.xlsx"

    db.create(
        "export_logs",
        {
            "project_id": payload.project_id,
            "user_id": current_user.id,
            "export_format": "xlsx",
            "record_count": len(cases),
            "file_name": file_name,
        },
    )

    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{file_name}"'},
    )
