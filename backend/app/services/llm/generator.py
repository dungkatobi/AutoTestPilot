"""AI generation workflows: requirements -> TestCases, API specs -> TestCases, TestCase/Spec -> Playwright .spec.ts."""

import json
from typing import Any, Optional

from app.models.schemas import (
    AIProviderConfigInternal,
    APISpecResponse,
    EndpointSpec,
    ProjectResponse,
    ScriptType,
    TestCaseCreate,
    TestCaseResponse,
    TestPriority,
    TestStatus,
    TestType,
)
from app.services.automation.playwright_generator import (
    describe_test_case_step,
    format_playwright_spec,
)
from app.services.llm.base import BaseLLMClient, LLMError
from app.services.llm.gemini_client import GeminiClient
from app.services.llm.openai_client import OpenAIClient

VALID_TEST_TYPES: set[str] = {"functional", "ui", "api", "e2e", "negative", "security"}
VALID_PRIORITIES: set[str] = {"low", "medium", "high", "critical"}
VALID_STATUSES: set[str] = {"draft", "ready", "passed", "failed", "blocked", "deprecated"}


def get_llm_client(ai_config: AIProviderConfigInternal) -> BaseLLMClient:
    """Instantiate the appropriate LLM client from a decrypted AIProviderConfigInternal."""
    if ai_config.provider == "gemini":
        return GeminiClient(api_key=ai_config.api_key, model_name=ai_config.model_name)
    if ai_config.provider in {"openai", "custom"}:
        return OpenAIClient(
            api_key=ai_config.api_key,
            model_name=ai_config.model_name,
            base_url=ai_config.base_url,
        )
    raise LLMError(f"Unsupported AI provider: {ai_config.provider}")


def _normalize_test_cases(
    raw_payload: Any,
    project_id: str,
    default_type: TestType = "functional",
    api_spec_id: Optional[str] = None,
) -> list[TestCaseCreate]:
    if isinstance(raw_payload, dict):
        items = raw_payload.get("test_cases") or raw_payload.get("cases") or raw_payload.get("items") or []
    elif isinstance(raw_payload, list):
        items = raw_payload
    else:
        raise LLMError("LLM output did not contain a list of test cases.")

    results: list[TestCaseCreate] = []
    for idx, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or f"Generated Test Case {idx}").strip()[:300]
        raw_type = str(item.get("test_type") or default_type).lower().strip()
        test_type: TestType = raw_type if raw_type in VALID_TEST_TYPES else default_type  # type: ignore[assignment]

        raw_priority = str(item.get("priority") or "medium").lower().strip()
        priority: TestPriority = raw_priority if raw_priority in VALID_PRIORITIES else "medium"  # type: ignore[assignment]

        raw_status = str(item.get("status") or "draft").lower().strip()
        status: TestStatus = raw_status if raw_status in VALID_STATUSES else "draft"  # type: ignore[assignment]

        raw_steps = item.get("steps") or []
        if isinstance(raw_steps, str):
            steps = [s.strip() for s in raw_steps.splitlines() if s.strip()]
        elif isinstance(raw_steps, list):
            steps = [str(s).strip() for s in raw_steps if str(s).strip()]
        else:
            steps = []

        raw_tags = item.get("tags") or []
        tags = [str(t).strip() for t in raw_tags if str(t).strip()] if isinstance(raw_tags, list) else []

        results.append(
            TestCaseCreate(
                project_id=project_id,
                api_spec_id=api_spec_id,
                case_key=item.get("case_key"),
                title=title,
                description=str(item.get("description") or "").strip(),
                test_type=test_type,
                priority=priority,
                status=status,
                preconditions=str(item["preconditions"]).strip() if item.get("preconditions") else None,
                steps=steps,
                expected_result=str(item.get("expected_result") or "").strip(),
                tags=tags,
            )
        )
    return results


async def generate_test_cases_from_requirement(
    requirement_text: str,
    ai_config: AIProviderConfigInternal,
    project: Optional[ProjectResponse] = None,
    count: int = 5,
) -> list[TestCaseCreate]:
    """Generate structured QA test cases from requirement text using the configured LLM."""
    client = get_llm_client(ai_config)
    project_context = (
        f"Project: {project.name} (Base URL: {project.base_url or 'N/A'})"
        if project
        else "Project: General Web Application"
    )

    system_prompt = (
        "You are a Senior QA Engineer. Generate thorough, actionable software test cases "
        "covering positive, negative, and edge scenarios. "
        "Return ONLY valid JSON matching this schema: "
        '{"test_cases": [{"title": string, "description": string, '
        '"test_type": "functional"|"ui"|"api"|"e2e"|"negative"|"security", '
        '"priority": "low"|"medium"|"high"|"critical", '
        '"preconditions": string, "steps": [string], "expected_result": string, "tags": [string]}]}.'
    )
    user_prompt = (
        f"{project_context}\n"
        f"Generate exactly {count} distinct test cases for the following requirement:\n\n"
        f"{requirement_text[:12000]}"
    )

    raw_json = await client.generate_json(system_prompt, user_prompt)
    return _normalize_test_cases(
        raw_json,
        project_id=project.id if project else "",
        default_type="functional",
    )


async def generate_test_cases_from_api_spec(
    endpoints: list[EndpointSpec],
    ai_config: AIProviderConfigInternal,
    project: Optional[ProjectResponse] = None,
    api_spec: Optional[APISpecResponse] = None,
    count_per_endpoint: int = 3,
) -> list[TestCaseCreate]:
    """Generate API test cases from parsed OpenAPI/manual endpoints."""
    client = get_llm_client(ai_config)
    endpoints_summary = [ep.model_dump() for ep in endpoints[:25]]
    base_url = (api_spec.base_url if api_spec else None) or (project.base_url if project else None) or "N/A"

    system_prompt = (
        "You are a Senior API QA Engineer. Generate positive, negative, validation, and auth/security "
        "API test cases for each endpoint. Return ONLY valid JSON matching: "
        '{"test_cases": [{"title": string, "description": string, '
        '"test_type": "api"|"negative"|"security", '
        '"priority": "low"|"medium"|"high"|"critical", '
        '"preconditions": string, "steps": [string], "expected_result": string, "tags": [string]}]}.'
    )
    user_prompt = (
        f"Base URL: {base_url}\n"
        f"Generate up to {count_per_endpoint} test cases per endpoint for these endpoints:\n\n"
        f"{json.dumps(endpoints_summary, indent=2)[:12000]}"
    )

    raw_json = await client.generate_json(system_prompt, user_prompt)
    return _normalize_test_cases(
        raw_json,
        project_id=project.id if project else (api_spec.project_id if api_spec else ""),
        default_type="api",
        api_spec_id=api_spec.id if api_spec else None,
    )


async def generate_playwright_code(
    ai_config: AIProviderConfigInternal,
    test_case: Optional[TestCaseResponse] = None,
    api_spec: Optional[APISpecResponse] = None,
    base_url: Optional[str] = None,
) -> tuple[str, ScriptType]:
    """Generate clean @playwright/test TypeScript code from a TestCase or APISpec."""
    client = get_llm_client(ai_config)

    if api_spec is not None and test_case is None:
        script_type: ScriptType = "api"
        target_base = base_url or api_spec.base_url or "http://localhost:8000"
        endpoints_json = json.dumps([ep.model_dump() for ep in api_spec.parsed_endpoints[:20]], indent=2)
        system_prompt = (
            "You are a Principal SDET specializing in Playwright TypeScript. "
            "Write a clean, self-contained `@playwright/test` TypeScript `.spec.ts` file using "
            "`import { test, expect } from '@playwright/test';` and the `{ request }` fixture to test the API endpoints. "
            "Return ONLY raw TypeScript code without markdown fences or explanations."
        )
        user_prompt = (
            f"API Spec Name: {api_spec.name}\n"
            f"Base URL: {target_base}\n"
            f"Endpoints:\n{endpoints_json[:10000]}"
        )
    elif test_case is not None:
        script_type = "api" if test_case.test_type == "api" else "ui"
        target_base = base_url or "http://localhost:3000"
        fixture = "{ request }" if script_type == "api" else "{ page }"
        system_prompt = (
            "You are a Principal SDET specializing in Playwright TypeScript. "
            "Write a clean, runnable `@playwright/test` TypeScript `.spec.ts` file using "
            f"`import {{ test, expect }} from '@playwright/test';` and the `{fixture}` fixture. "
            "Return ONLY raw TypeScript code without markdown fences or explanations."
        )
        user_prompt = (
            f"Base URL: {target_base}\n"
            f"Test Case Title: {test_case.title}\n"
            f"Type: {test_case.test_type}\n"
            f"Preconditions: {test_case.preconditions or 'None'}\n"
            f"Steps:\n" + "\n".join(
                f"- {describe_test_case_step(step)}" for step in test_case.steps
            ) + "\n"
            f"Expected Result: {test_case.expected_result}"
        )
    else:
        raise LLMError("Either test_case or api_spec must be provided to generate Playwright code.")

    raw_code = await client.generate_text(system_prompt, user_prompt)
    return format_playwright_spec(raw_code), script_type
