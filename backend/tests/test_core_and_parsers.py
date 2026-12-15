"""Unit and integration tests for core backend, security, parsers, exporter, and API routes."""

import io
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from docx import Document
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

from app.core.database import reset_in_memory_db
from app.core.security import decrypt_api_key, encrypt_api_key, mask_api_key
from app.main import app
from app.models.schemas import TestCaseCreate
from app.services.llm.base import LLMError
from app.services.exporter.excel_exporter import export_test_cases_to_excel
from app.services.parsers.document_parser import DocumentParseError, parse_document, parse_pdf


@pytest.fixture(autouse=True)
def clean_db():
    reset_in_memory_db()
    yield
    reset_in_memory_db()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


# ---------------------------------------------------------------------------
# Health & Security
# ---------------------------------------------------------------------------


def test_health_endpoint(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"


def test_fernet_encrypt_decrypt_and_mask() -> None:
    secret = "sk-test-1234567890abcdef"
    encrypted = encrypt_api_key(secret)
    assert encrypted != secret
    assert decrypt_api_key(encrypted) == secret
    assert mask_api_key(secret) == "sk-t...cdef"
    assert mask_api_key("short") == "*****"

    with pytest.raises(ValueError):
        decrypt_api_key("not-a-valid-fernet-token")


# ---------------------------------------------------------------------------
# Projects & AI Configs CRUD
# ---------------------------------------------------------------------------


def test_projects_crud(client: TestClient) -> None:
    create_res = client.post(
        "/api/v1/projects",
        json={"name": "E-Commerce App", "description": "Storefront QA", "base_url": "https://shop.example.com"},
    )
    assert create_res.status_code == 201
    project = create_res.json()
    project_id = project["id"]
    assert project["name"] == "E-Commerce App"

    list_res = client.get("/api/v1/projects")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    patch_res = client.patch(f"/api/v1/projects/{project_id}", json={"name": "Storefront v2"})
    assert patch_res.status_code == 200
    assert patch_res.json()["name"] == "Storefront v2"

    del_res = client.delete(f"/api/v1/projects/{project_id}")
    assert del_res.status_code == 204

    get_res = client.get(f"/api/v1/projects/{project_id}")
    assert get_res.status_code == 404


def test_test_case_creation_accepts_structured_and_legacy_steps(client: TestClient) -> None:
    project = client.post(
        "/api/v1/projects",
        json={"name": "Test Case Project"},
    ).json()

    structured = client.post(
        "/api/v1/test-cases",
        json={
            "project_id": project["id"],
            "title": "User can sign in",
            "description": "Verify the sign-in flow.",
            "preconditions": "An active user account exists.",
            "test_type": "ui",
            "priority": "high",
            "status": "ready",
            "tags": ["auth", "smoke"],
            "expected_result": "",
            "steps": [
                {
                    "step_number": 1,
                    "action": "Open the sign-in page",
                    "data": "URL: /login",
                    "expected": "The sign-in form is visible.",
                }
            ],
        },
    )
    assert structured.status_code == 201
    assert structured.json()["steps"] == [
        {
            "step_number": 1,
            "action": "Open the sign-in page",
            "expected": "The sign-in form is visible.",
            "data": "URL: /login",
        }
    ]
    assert structured.json()["preconditions"] == "An active user account exists."
    assert structured.json()["tags"] == ["auth", "smoke"]
    assert structured.json()["expected_result"] == ""

    legacy = client.post(
        "/api/v1/test-cases",
        json={
            "project_id": project["id"],
            "title": "Legacy step format",
            "steps": ["Open the sign-in page"],
        },
    )
    assert legacy.status_code == 201
    assert legacy.json()["steps"] == ["Open the sign-in page"]

    invalid = client.post(
        "/api/v1/test-cases",
        json={
            "project_id": project["id"],
            "title": "Blank step action",
            "steps": [{"action": "   "}],
        },
    )
    assert invalid.status_code == 422


def test_ai_configs_crud_and_default_switching(client: TestClient) -> None:
    res1 = client.post(
        "/api/v1/ai-configs",
        json={
            "provider": "gemini",
            "model_name": "gemini-2.5-flash",
            "api_key": "AIzaSyTestKey12345678",
            "is_default": True,
        },
    )
    assert res1.status_code == 201
    cfg1 = res1.json()
    assert cfg1["api_key_masked"] == "AIza...5678"
    assert "encrypted_api_key" not in cfg1
    assert cfg1["is_default"] is True

    res2 = client.post(
        "/api/v1/ai-configs",
        json={
            "provider": "custom",
            "model_name": "llama-3.3-70b",
            "base_url": "https://api.groq.com/openai/v1",
            "api_key": "gsk_test_999988887777",
            "is_default": True,
        },
    )
    assert res2.status_code == 201
    assert res2.json()["is_default"] is True

    all_cfgs = client.get("/api/v1/ai-configs").json()
    by_id = {c["id"]: c for c in all_cfgs}
    assert by_id[cfg1["id"]]["is_default"] is False
    assert by_id[res2.json()["id"]]["is_default"] is True

    del_res = client.delete(f"/api/v1/ai-configs/{cfg1['id']}")
    assert del_res.status_code == 204


def test_requirement_generation_returns_gateway_error_when_provider_fails(
    client: TestClient,
) -> None:
    project = client.post(
        "/api/v1/projects",
        json={"name": "Demo App"},
    ).json()
    requirement = client.post(
        "/api/v1/requirements",
        json={
            "project_id": project["id"],
            "title": "Login",
            "source_type": "text",
            "raw_content": "Users can log in.",
        },
    ).json()
    client.post(
        "/api/v1/ai-configs",
        json={
            "provider": "gemini",
            "model_name": "gemini-3.5-flash-lite",
            "api_key": "test-key",
            "is_default": True,
        },
    )

    with patch(
        "app.services.llm.generator.generate_test_cases_from_requirement",
        new=AsyncMock(side_effect=LLMError("Gemini model is unavailable.")),
    ):
        response = client.post(
            f"/api/v1/requirements/{requirement['id']}/generate-test-cases",
            json={"count": 1},
        )

    assert response.status_code == 502
    assert response.json()["detail"] == "Gemini model is unavailable."


# ---------------------------------------------------------------------------
# Document Parsers
# ---------------------------------------------------------------------------


def test_parse_docx_and_excel_and_csv() -> None:
    # DOCX
    doc = Document()
    doc.add_paragraph("User Authentication Requirement")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Role"
    table.cell(0, 1).text = "Access"
    table.cell(1, 0).text = "Admin"
    table.cell(1, 1).text = "Full"
    docx_buf = io.BytesIO()
    doc.save(docx_buf)

    source_type, text = parse_document(docx_buf.getvalue(), "auth_spec.docx")
    assert source_type == "docx"
    assert "User Authentication Requirement" in text
    assert "Admin | Full" in text

    # Excel
    wb = Workbook()
    ws = wb.active
    ws.title = "Requirements"
    ws.append(["ID", "Requirement"])
    ws.append(["REQ-1", "Users can reset password via email"])
    xlsx_buf = io.BytesIO()
    wb.save(xlsx_buf)

    source_type, xlsx_text = parse_document(xlsx_buf.getvalue(), "reqs.xlsx")
    assert source_type == "xlsx"
    assert "REQ-1 | Users can reset password via email" in xlsx_text

    # CSV
    csv_bytes = b"id,feature\n1,Checkout flow\n"
    source_type, csv_text = parse_document(csv_bytes, "reqs.csv")
    assert source_type == "csv"
    assert "1 | Checkout flow" in csv_text

    # Unsupported
    with pytest.raises(DocumentParseError):
        parse_document(b"binary", "archive.zip")


def test_parse_pdf_with_mocked_pdfplumber() -> None:
    mock_page = MagicMock()
    mock_page.extract_text.return_value = "PDF Requirement: Support 2FA login."
    mock_pdf = MagicMock()
    mock_pdf.pages = [mock_page]
    mock_pdf.__enter__ = MagicMock(return_value=mock_pdf)
    mock_pdf.__exit__ = MagicMock(return_value=False)

    with patch("app.services.parsers.document_parser.pdfplumber.open", return_value=mock_pdf):
        extracted = parse_pdf(b"%PDF-1.4 fake")
    assert "Support 2FA login." in extracted


# ---------------------------------------------------------------------------
# Requirements, Test Cases, Excel Export, & QA Reports
# ---------------------------------------------------------------------------


def test_requirements_upload_generate_export_and_reports(client: TestClient) -> None:
    proj = client.post("/api/v1/projects", json={"name": "Demo App", "base_url": "https://demo.local"}).json()
    project_id = proj["id"]

    # Add AI config
    client.post(
        "/api/v1/ai-configs",
        json={"provider": "openai", "model_name": "gpt-4o-mini", "api_key": "sk-test-11112222", "is_default": True},
    )

    # Upload requirement file
    upload_res = client.post(
        "/api/v1/requirements/upload",
        data={"project_id": project_id, "title": "Login Spec"},
        files={"file": ("login.txt", b"Users must log in with email and password.", "text/plain")},
    )
    assert upload_res.status_code == 201
    req = upload_res.json()
    assert req["source_type"] == "text"
    assert "email and password" in req["raw_content"]

    # Mock LLM generator
    mocked_cases = [
        TestCaseCreate(
            project_id=project_id,
            title="Valid login succeeds",
            description="Verify user can sign in with valid credentials.",
            test_type="ui",
            priority="high",
            status="ready",
            steps=["Open /login", "Enter valid email and password", "Click Sign In"],
            expected_result="User is redirected to dashboard.",
            tags=["auth", "smoke"],
        ),
        TestCaseCreate(
            project_id=project_id,
            title="Invalid password shows error",
            description="Verify error message on wrong password.",
            test_type="negative",
            priority="critical",
            status="passed",
            steps=["Open /login", "Enter valid email and wrong password", "Click Sign In"],
            expected_result="Error banner is displayed.",
            tags=["auth", "negative"],
        ),
    ]

    with patch(
        "app.services.llm.generator.generate_test_cases_from_requirement",
        new=AsyncMock(return_value=mocked_cases),
    ):
        gen_res = client.post(
            f"/api/v1/requirements/{req['id']}/generate-test-cases",
            json={"count": 2},
        )
    assert gen_res.status_code == 200
    generated = gen_res.json()
    assert len(generated) == 2

    # Filter test cases
    filtered = client.get(f"/api/v1/test-cases?project_id={project_id}&priority=critical").json()
    assert len(filtered) == 1
    assert filtered[0]["title"] == "Invalid password shows error"

    # Update test case
    tc_id = generated[0]["id"]
    upd_res = client.patch(f"/api/v1/test-cases/{tc_id}", json={"status": "passed"})
    assert upd_res.status_code == 200
    assert upd_res.json()["status"] == "passed"

    # Export Excel
    exp_res = client.post("/api/v1/exports/excel", json={"project_id": project_id})
    assert exp_res.status_code == 200
    assert "spreadsheetml.sheet" in exp_res.headers["content-type"]

    wb = load_workbook(io.BytesIO(exp_res.content))
    assert "Test Cases" in wb.sheetnames
    assert "Summary" in wb.sheetnames
    ws = wb["Test Cases"]
    assert ws.max_row == 3  # 1 header + 2 test cases

    # Export logs
    logs = client.get(f"/api/v1/exports/logs?project_id={project_id}").json()
    assert len(logs) == 1
    assert logs[0]["record_count"] == 2

    # QA Report summary
    report = client.get(f"/api/v1/reports/summary?project_id={project_id}").json()
    assert report["total_projects"] == 1
    assert report["total_requirements"] == 1
    assert report["total_test_cases"] == 2
    assert report["status_breakdown"]["passed"] == 2
    assert report["priority_breakdown"]["critical"] == 1
    assert report["priority_breakdown"]["high"] == 1


def test_excel_exporter_direct() -> None:
    xlsx_bytes = export_test_cases_to_excel(
        [
            {
                "id": "12345678-abcd",
                "case_key": "TC-001",
                "title": "Sample Test",
                "test_type": "api",
                "priority": "medium",
                "status": "draft",
                "steps": [
                    {
                        "step_number": 1,
                        "action": "Send GET /health",
                        "data": "Accept: application/json",
                        "expected": "Response status is 200",
                    },
                    "Check 200 OK",
                ],
                "expected_result": "Status is 200",
                "tags": ["health"],
            }
        ],
        project_name="UnitTest",
    )
    wb = load_workbook(io.BytesIO(xlsx_bytes))
    assert wb["Test Cases"]["B2"].value == "Sample Test"
    assert wb["Test Cases"]["G2"].value == (
        "1. Send GET /health\n"
        "   Data: Accept: application/json\n"
        "   Expected: Response status is 200\n"
        "2. Check 200 OK"
    )
    assert wb["Summary"]["B2"].value == 1
