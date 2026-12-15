"""Formatters and deterministic templates for @playwright/test TypeScript specs."""

import json
import re
from typing import Optional

from app.models.schemas import APISpecResponse, EndpointSpec, TestCaseBase, TestCaseStep


def sanitize_file_name(name: str, default: str = "generated") -> str:
    """Convert an arbitrary title into a clean `<slug>.spec.ts` filename."""
    base = re.sub(r"\.spec\.ts$", "", (name or "").strip(), flags=re.IGNORECASE)
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", base).strip("-").lower()
    if not slug:
        slug = default
    return f"{slug[:80]}.spec.ts"


def _strip_fences(code: str) -> str:
    cleaned = (code or "").strip()
    match = re.match(r"^```(?:[a-zA-Z0-9_-]+)?\s*\n([\s\S]*?)\n```$", cleaned)
    if match:
        return match.group(1).strip()
    cleaned = re.sub(r"^```(?:[a-zA-Z0-9_-]+)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def format_playwright_spec(code: str) -> str:
    """Clean LLM-generated TypeScript code and ensure @playwright/test import exists."""
    cleaned = _strip_fences(code).replace("\r\n", "\n").strip()
    if "@playwright/test" not in cleaned:
        cleaned = f"import {{ test, expect }} from '@playwright/test';\n\n{cleaned}"
    return f"{cleaned}\n"


def _escape_ts_string(value: str) -> str:
    return json.dumps(value or "")


def describe_test_case_step(step: TestCaseStep | str) -> str:
    if isinstance(step, str):
        return step
    details = [step.action]
    if step.data:
        details.append(f"Data: {step.data}")
    if step.expected:
        details.append(f"Expected: {step.expected}")
    return " | ".join(details)


def generate_ui_spec_template(
    test_case: TestCaseBase,
    base_url: Optional[str] = None,
) -> str:
    """Generate a clean @playwright/test TypeScript UI spec from a TestCase."""
    target_url = base_url or "http://localhost:3000"
    title = test_case.title or "UI Test Case"
    steps = test_case.steps or ["Navigate to application home page", "Verify main content is visible"]
    expected = test_case.expected_result or "Page loads without errors"

    step_blocks = []
    for idx, step in enumerate(steps, start=1):
        step_description = describe_test_case_step(step)
        step_title = _escape_ts_string(f"Step {idx}: {step_description}")
        step_blocks.append(
            f"  await test.step({step_title}, async () => {{\n"
            f"    // TODO: Implement selector actions for: {step_description}\n"
            f"    await expect(page.locator('body')).toBeVisible();\n"
            f"  }});"
        )

    steps_code = "\n\n".join(step_blocks)
    return (
        "import { test, expect } from '@playwright/test';\n\n"
        f"test({_escape_ts_string(title)}, async ({{ page }}) => {{\n"
        f"  await page.goto({_escape_ts_string(target_url)});\n\n"
        f"{steps_code}\n\n"
        f"  // Expected: {expected}\n"
        f"  await expect(page).toHaveURL(/.*/);\n"
        "});\n"
    )


def generate_api_spec_template(
    api_spec: APISpecResponse,
    base_url: Optional[str] = None,
    test_cases: Optional[list[TestCaseBase]] = None,
) -> str:
    """Generate a clean @playwright/test TypeScript API spec using the request fixture."""
    target_base = (base_url or api_spec.base_url or "http://localhost:8000").rstrip("/")
    endpoints: list[EndpointSpec] = api_spec.parsed_endpoints or []

    tests_blocks: list[str] = []
    for idx, ep in enumerate(endpoints, start=1):
        method = ep.method.lower()
        if method not in {"get", "post", "put", "patch", "delete", "head"}:
            method = "get"
        path = ep.path if ep.path.startswith("/") else f"/{ep.path}"
        # Replace OpenAPI path params like {id} with sample value 1
        sample_path = re.sub(r"\{[^}]+\}", "1", path)
        test_name = f"{ep.method.upper()} {ep.path} - {ep.summary or f'Endpoint {idx}'}"

        options_line = ""
        if method in {"post", "put", "patch"} and ep.request_body is not None:
            options_line = ", { data: {} }"

        tests_blocks.append(
            f"test({_escape_ts_string(test_name)}, async ({{ request }}) => {{\n"
            f"  const response = await request.{method}({_escape_ts_string(f'{target_base}{sample_path}')}{options_line});\n"
            f"  expect(response.status()).toBeLessThan(500);\n"
            "});"
        )

    if not tests_blocks and test_cases:
        for tc in test_cases:
            tests_blocks.append(
                f"test({_escape_ts_string(tc.title)}, async ({{ request }}) => {{\n"
                f"  const response = await request.get({_escape_ts_string(target_base)});\n"
                f"  expect(response.status()).toBeLessThan(500);\n"
                "});"
            )

    if not tests_blocks:
        tests_blocks.append(
            f"test('API health check', async ({{ request }}) => {{\n"
            f"  const response = await request.get({_escape_ts_string(f'{target_base}/health')});\n"
            f"  expect(response.ok()).toBeTruthy();\n"
            "});"
        )

    body = "\n\n".join(tests_blocks)
    return f"import {{ test, expect }} from '@playwright/test';\n\n{body}\n"
