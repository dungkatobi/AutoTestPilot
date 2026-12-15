"""Unit and router tests for OpenAPI parser, LLM clients/generators, and Playwright runner."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1 import api_specs, automation
from app.core.database import InMemoryRepository, get_db
from app.core.security import DEV_USER_ID
from app.models.schemas import (
    AIProviderConfigInternal,
    APISpecResponse,
    ProjectResponse,
    TestCaseResponse,
)
from app.services.automation.playwright_generator import (
    format_playwright_spec,
    generate_api_spec_template,
    generate_ui_spec_template,
    sanitize_file_name,
)
from app.services.automation.playwright_runner import run_playwright_script
from app.services.llm.gemini_client import GeminiClient
from app.services.llm.generator import (
    generate_playwright_code,
    generate_test_cases_from_api_spec,
    generate_test_cases_from_requirement,
)
from app.services.llm.openai_client import OpenAIClient
from app.services.parsers.openapi_parser import OpenAPIParseError, parse_api_spec


# ---------------------------------------------------------------------------
# OpenAPI / Swagger / Manual Parser Tests
# ---------------------------------------------------------------------------


def test_parse_openapi_3_json():
    spec = json.dumps(
        {
            "openapi": "3.0.3",
            "info": {"title": "Test API", "version": "1.0.0"},
            "servers": [{"url": "https://api.example.com/v1"}],
            "paths": {
                "/users": {
                    "get": {
                        "summary": "List users",
                        "parameters": [{"name": "limit", "in": "query"}],
                        "responses": {"200": {"description": "OK"}},
                    },
                    "post": {
                        "summary": "Create user",
                        "requestBody": {"required": True, "content": {}},
                        "responses": {"201": {"description": "Created"}},
                    },
                }
            },
        }
    )
    endpoints, base_url = parse_api_spec(spec, "openapi_json")
    assert base_url == "https://api.example.com/v1"
    assert len(endpoints) == 2
    assert endpoints[0].method == "GET"
    assert endpoints[0].path == "/users"
    assert endpoints[1].method == "POST"
    assert endpoints[1].request_body is not None


def test_parse_swagger_2_yaml():
    spec = """
swagger: "2.0"
host: api.legacy.local
basePath: /v2
schemes:
  - https
paths:
  /items/{id}:
    parameters:
      - name: id
        in: path
        required: true
    put:
      summary: Update item
      parameters:
        - name: body
          in: body
          required: true
          schema:
            type: object
      responses:
        "200":
          description: Updated
"""
    endpoints, base_url = parse_api_spec(spec, "openapi_yaml")
    assert base_url == "https://api.legacy.local/v2"
    assert len(endpoints) == 1
    assert endpoints[0].method == "PUT"
    assert endpoints[0].path == "/items/{id}"
    assert len(endpoints[0].parameters) == 1
    assert endpoints[0].parameters[0]["name"] == "id"
    assert endpoints[0].request_body is not None


def test_parse_manual_endpoints_lines_and_invalid():
    manual = "GET /health - Health check\nPOST /api/login - Authenticate user"
    endpoints, base_url = parse_api_spec(manual, "manual")
    assert base_url is None
    assert len(endpoints) == 2
    assert endpoints[0].method == "GET"
    assert endpoints[1].path == "/api/login"
    assert endpoints[1].summary == "Authenticate user"

    with pytest.raises(OpenAPIParseError):
        parse_api_spec("{not valid json", "openapi_json")


# ---------------------------------------------------------------------------
# LLM Clients & Generator Tests (Mocked)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_gemini_client_and_requirement_generation():
    mock_payload = json.dumps(
        {
            "test_cases": [
                {
                    "title": "Valid login redirects to dashboard",
                    "description": "User logs in with valid credentials",
                    "test_type": "e2e",
                    "priority": "high",
                    "preconditions": "User account exists",
                    "steps": ["Open /login", "Enter email and password", "Click Sign In"],
                    "expected_result": "User is redirected to /dashboard",
                    "tags": ["auth", "smoke"],
                }
            ]
        }
    )

    mock_models = MagicMock()
    mock_models.generate_content.return_value = SimpleNamespace(text=mock_payload)
    mock_client_instance = MagicMock(models=mock_models)

    ai_config = AIProviderConfigInternal(
        id="cfg-1",
        user_id=DEV_USER_ID,
        provider="gemini",
        model_name="gemini-2.5-flash",
        api_key="test-gemini-key",
        is_default=True,
    )
    project = ProjectResponse(
        id="proj-1",
        user_id=DEV_USER_ID,
        name="ShopApp",
        base_url="https://shop.example.com",
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )

    with patch("google.genai.Client", return_value=mock_client_instance) as mock_ctor:
        cases = await generate_test_cases_from_requirement(
            requirement_text="Users must be able to log in with email and password.",
            ai_config=ai_config,
            project=project,
            count=1,
        )

    mock_ctor.assert_called_once_with(api_key="test-gemini-key")
    assert len(cases) == 1
    assert cases[0].title == "Valid login redirects to dashboard"
    assert cases[0].test_type == "e2e"
    assert cases[0].priority == "high"
    assert len(cases[0].steps) == 3


@pytest.mark.asyncio
async def test_openai_custom_base_url_and_api_spec_generation():
    mock_json = json.dumps(
        {
            "test_cases": [
                {
                    "title": "GET /users returns 200",
                    "test_type": "api",
                    "priority": "high",
                    "steps": ["Send GET /users"],
                    "expected_result": "Status 200 with JSON array",
                }
            ]
        }
    )
    mock_completion = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=f"```json\n{mock_json}\n```"))]
    )
    mock_async_client = MagicMock()
    mock_async_client.chat.completions.create = AsyncMock(return_value=mock_completion)

    ai_config = AIProviderConfigInternal(
        id="cfg-2",
        user_id=DEV_USER_ID,
        provider="custom",
        model_name="llama-3.3-70b",
        base_url="https://openrouter.ai/api/v1",
        api_key="sk-custom-key",
        is_default=False,
    )
    endpoints, _ = parse_api_spec("GET /users - List users", "manual")

    with patch("openai.AsyncOpenAI", return_value=mock_async_client) as mock_openai:
        cases = await generate_test_cases_from_api_spec(
            endpoints=endpoints,
            ai_config=ai_config,
            count_per_endpoint=1,
        )

    mock_openai.assert_called_once_with(
        api_key="sk-custom-key",
        base_url="https://openrouter.ai/api/v1",
    )
    assert len(cases) == 1
    assert cases[0].test_type == "api"
    assert cases[0].title == "GET /users returns 200"


@pytest.mark.asyncio
async def test_generate_playwright_code_strips_fences():
    fenced_ts = "```typescript\ntest('loads home', async ({ page }) => {\n  await page.goto('/');\n});\n```"
    ai_config = AIProviderConfigInternal(
        id="cfg-1",
        user_id=DEV_USER_ID,
        provider="openai",
        model_name="gpt-4o-mini",
        api_key="sk-test",
    )
    tc = TestCaseResponse(
        id="tc-1",
        project_id="proj-1",
        user_id=DEV_USER_ID,
        title="Home page loads",
        test_type="ui",
        steps=["Open /"],
        expected_result="Page visible",
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )

    with patch.object(OpenAIClient, "generate_text", new=AsyncMock(return_value=fenced_ts)):
        code, script_type = await generate_playwright_code(
            ai_config=ai_config,
            test_case=tc,
            base_url="http://localhost:3000",
        )

    assert script_type == "ui"
    assert code.startswith("import { test, expect } from '@playwright/test';")
    assert "```" not in code
    assert "test('loads home'" in code


# ---------------------------------------------------------------------------
# Playwright Generator & Runner Tests
# ---------------------------------------------------------------------------


def test_playwright_templates_and_formatting():
    assert sanitize_file_name("Login Flow (Happy Path)!") == "login-flow-happy-path.spec.ts"
    formatted = format_playwright_spec("```ts\ntest('x', async () => {});\n```")
    assert "import { test, expect } from '@playwright/test';" in formatted
    assert "```" not in formatted

    tc = TestCaseResponse(
        id="tc-1",
        project_id="proj-1",
        user_id=DEV_USER_ID,
        title="Login test",
        test_type="ui",
        steps=[
            "Go to login",
            {
                "action": "Submit form",
                "data": "User: test@example.com",
                "expected": "Dashboard is shown.",
            },
        ],
        expected_result="Dashboard shown",
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )
    ui_code = generate_ui_spec_template(tc, base_url="http://localhost:3000")
    assert "await page.goto(\"http://localhost:3000\")" in ui_code
    assert "test.step(\"Step 1: Go to login\"" in ui_code
    assert (
        'test.step("Step 2: Submit form | Data: User: test@example.com | Expected: Dashboard is shown."'
        in ui_code
    )

    endpoints, _ = parse_api_spec("GET /api/ping - Ping", "manual")
    spec = APISpecResponse(
        id="spec-1",
        project_id="proj-1",
        user_id=DEV_USER_ID,
        name="Ping API",
        spec_format="manual",
        raw_spec="GET /api/ping - Ping",
        parsed_endpoints=endpoints,
        base_url="http://localhost:8000",
        created_at="2026-01-01T00:00:00Z",
    )
    api_code = generate_api_spec_template(spec)
    assert "request.get(\"http://localhost:8000/api/ping\")" in api_code


@pytest.mark.asyncio
async def test_playwright_runner_pass_and_failure_screenshot():
    report_json = {"stats": {"duration": 345}}
    mock_proc = MagicMock()
    mock_proc.returncode = 0
    mock_proc.communicate = AsyncMock(return_value=(json.dumps(report_json).encode(), b""))

    with (
        patch("shutil.which", return_value="/usr/local/bin/npx"),
        patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=mock_proc)),
    ):
        res = await run_playwright_script("test('ok', async () => {});", file_name="ok.spec.ts")

    assert res.status == "passed"
    assert res.duration_ms == 345
    assert res.report_json == report_json

    # Simulate failure with a PNG screenshot written into temp_dir/test-results/
    async def fake_subproc(*args, **kwargs):
        cwd = Path(kwargs["cwd"])
        shot_dir = cwd / "test-results" / "fail-case"
        shot_dir.mkdir(parents=True, exist_ok=True)
        (shot_dir / "test-failed-1.png").write_bytes(b"\x89PNG\r\n\x1a\nFAKEPNG")

        fail_proc = MagicMock()
        fail_proc.returncode = 1
        fail_proc.communicate = AsyncMock(
            return_value=(json.dumps({"stats": {"duration": 512}}).encode(), b"Assertion failed")
        )
        return fail_proc

    with (
        patch("shutil.which", return_value="/usr/local/bin/npx"),
        patch("asyncio.create_subprocess_exec", side_effect=fake_subproc),
    ):
        fail_res = await run_playwright_script("test('fail', async () => {});", file_name="fail.spec.ts")

    assert fail_res.status == "failed"
    assert fail_res.duration_ms == 512
    assert len(fail_res.screenshots) == 1
    assert fail_res.screenshots[0].startswith("data:image/png;base64,")


@pytest.mark.asyncio
async def test_playwright_runner_timeout():
    mock_proc = MagicMock()
    mock_proc.kill = MagicMock()
    mock_proc.wait = AsyncMock()

    async def slow_communicate():
        await asyncio.sleep(5)
        return (b"", b"")

    mock_proc.communicate = slow_communicate

    with (
        patch("shutil.which", return_value="/usr/local/bin/npx"),
        patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=mock_proc)),
    ):
        res = await run_playwright_script("test('slow', async () => {});", timeout_seconds=0.05)

    assert res.status == "timeout"
    assert "timed out" in (res.error_message or "").lower()
    mock_proc.kill.assert_called_once()


# ---------------------------------------------------------------------------
# FastAPI Router Integration Tests (api_specs & automation)
# ---------------------------------------------------------------------------


def test_api_specs_and_automation_routers_flow():
    repo = InMemoryRepository()
    project = repo.create(
        "projects",
        {
            "user_id": DEV_USER_ID,
            "name": "Demo App",
            "base_url": "http://localhost:8000",
        },
    )

    test_app = FastAPI()
    test_app.include_router(api_specs.router, prefix="/api/v1")
    test_app.include_router(automation.router, prefix="/api/v1")
    test_app.dependency_overrides[get_db] = lambda: repo

    client = TestClient(test_app)

    # 1. Create API spec (manual)
    create_resp = client.post(
        "/api/v1/api-specs",
        json={
            "project_id": project["id"],
            "name": "Health Spec",
            "spec_format": "manual",
            "raw_spec": "GET /health - Check service health",
        },
    )
    assert create_resp.status_code == 201
    spec_data = create_resp.json()
    assert len(spec_data["parsed_endpoints"]) == 1

    # 2. Generate Playwright API script (falls back to deterministic template without AI key)
    gen_resp = client.post(
        f"/api/v1/api-specs/{spec_data['id']}/generate-playwright",
        json={},
    )
    assert gen_resp.status_code == 201
    script_data = gen_resp.json()
    assert script_data["script_type"] == "api"
    assert "@playwright/test" in script_data["code"]

    # 3. Download .spec.ts
    dl_resp = client.get(f"/api/v1/automation/scripts/{script_data['id']}/download")
    assert dl_resp.status_code == 200
    assert "attachment;" in dl_resp.headers["content-disposition"]

    # 4. Run script on server (mocked runner)
    from app.services.automation.playwright_runner import PlaywrightRunResult

    mock_run_result = PlaywrightRunResult(
        status="passed",
        duration_ms=123,
        stdout='{"stats": {"duration": 123}}',
        stderr="",
    )
    with patch(
        "app.api.v1.automation.run_playwright_script",
        new=AsyncMock(return_value=mock_run_result),
    ):
        run_resp = client.post(
            f"/api/v1/automation/scripts/{script_data['id']}/run",
            json={"timeout_seconds": 30},
        )
    assert run_resp.status_code == 200
    run_data = run_resp.json()
    assert run_data["status"] == "passed"
    assert run_data["duration_ms"] == 123

    # 5. List runs
    runs_resp = client.get(f"/api/v1/automation/runs?project_id={project['id']}")
    assert runs_resp.status_code == 200
    assert len(runs_resp.json()) == 1
