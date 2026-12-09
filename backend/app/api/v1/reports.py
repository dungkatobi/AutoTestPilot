"""QA Reports & Dashboard summary endpoints."""

from collections import Counter
from typing import Optional
from fastapi import APIRouter, Depends, Query

from app.core.database import DatabaseRepository, get_db
from app.core.security import CurrentUser, get_current_user
from app.models.schemas import QAReportResponse

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/summary", response_model=QAReportResponse)
def get_qa_summary(
    project_id: Optional[str] = Query(default=None),
    db: DatabaseRepository = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    user_filter = {"user_id": current_user.id}
    scoped_filter = {"user_id": current_user.id}
    if project_id:
        scoped_filter["project_id"] = project_id

    projects = db.list("projects", filters=user_filter)
    requirements = db.list("requirements", filters=scoped_filter)
    test_cases = db.list("test_cases", filters=scoped_filter)
    scripts = db.list("automation_scripts", filters=scoped_filter)
    runs = db.list("test_runs", filters=scoped_filter, order_by="started_at", desc=True)

    priority_counts = Counter(str(tc.get("priority") or "medium") for tc in test_cases)
    status_counts = Counter(str(tc.get("status") or "draft") for tc in test_cases)

    completed_runs = [r for r in runs if r.get("status") in {"passed", "failed", "error", "timeout"}]
    passed_runs = [r for r in completed_runs if r.get("status") == "passed"]
    pass_rate = round((len(passed_runs) / len(completed_runs)) * 100.0, 2) if completed_runs else 0.0

    return {
        "project_id": project_id,
        "total_projects": 1 if project_id and any(p["id"] == project_id for p in projects) else len(projects),
        "total_requirements": len(requirements),
        "total_test_cases": len(test_cases),
        "total_automation_scripts": len(scripts),
        "total_test_runs": len(runs),
        "pass_rate": pass_rate,
        "priority_breakdown": {
            "critical": priority_counts.get("critical", 0),
            "high": priority_counts.get("high", 0),
            "medium": priority_counts.get("medium", 0),
            "low": priority_counts.get("low", 0),
        },
        "status_breakdown": {
            "draft": status_counts.get("draft", 0),
            "ready": status_counts.get("ready", 0),
            "passed": status_counts.get("passed", 0),
            "failed": status_counts.get("failed", 0),
            "blocked": status_counts.get("blocked", 0),
            "deprecated": status_counts.get("deprecated", 0),
        },
        "recent_runs": runs[:10],
    }
