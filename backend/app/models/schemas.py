"""Pydantic v2 domain models and API request/response schemas."""

from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------


class ProjectBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    base_url: Optional[str] = None


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = None
    base_url: Optional[str] = None


class ProjectResponse(ProjectBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# AI Provider Configs (BYOK)
# ---------------------------------------------------------------------------

AIProviderType = Literal["gemini", "openai", "custom"]


class AIProviderConfigBase(BaseModel):
    provider: AIProviderType
    model_name: str = Field(..., min_length=1, max_length=120)
    base_url: Optional[str] = None
    is_default: bool = False


class AIProviderConfigCreate(AIProviderConfigBase):
    api_key: str = Field(..., min_length=1)


class AIProviderConfigUpdate(BaseModel):
    provider: Optional[AIProviderType] = None
    model_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    base_url: Optional[str] = None
    api_key: Optional[str] = Field(default=None, min_length=1)
    is_default: Optional[bool] = None


class AIProviderConfigResponse(AIProviderConfigBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    api_key_masked: str
    created_at: datetime
    updated_at: datetime


class AIProviderConfigInternal(AIProviderConfigBase):
    """Internal representation with decrypted plaintext API key for LLM calls."""

    id: str
    user_id: str
    api_key: str


# ---------------------------------------------------------------------------
# Requirements
# ---------------------------------------------------------------------------

RequirementSourceType = Literal["text", "pdf", "docx", "xlsx", "csv"]


class RequirementCreate(BaseModel):
    project_id: str
    title: str = Field(..., min_length=1, max_length=255)
    source_type: RequirementSourceType = "text"
    file_name: Optional[str] = None
    raw_content: str = Field(..., min_length=1)


class RequirementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    user_id: str
    title: str
    source_type: RequirementSourceType
    file_name: Optional[str] = None
    raw_content: str
    created_at: datetime
    updated_at: Optional[datetime] = None


class GenerateTestCasesRequest(BaseModel):
    ai_config_id: Optional[str] = None
    count: int = Field(default=5, ge=1, le=25)


# ---------------------------------------------------------------------------
# API Specs & Endpoints
# ---------------------------------------------------------------------------

APISpecFormat = Literal["openapi_json", "openapi_yaml", "manual"]


class EndpointSpec(BaseModel):
    method: str
    path: str
    summary: Optional[str] = None
    description: Optional[str] = None
    parameters: list[dict[str, Any]] = Field(default_factory=list)
    request_body: Optional[dict[str, Any]] = None
    responses: dict[str, Any] = Field(default_factory=dict)


class APISpecCreate(BaseModel):
    project_id: str
    name: str = Field(..., min_length=1, max_length=200)
    spec_format: APISpecFormat
    raw_spec: str = Field(..., min_length=1)
    base_url: Optional[str] = None


class APISpecResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    user_id: str
    name: str
    spec_format: APISpecFormat
    raw_spec: str
    parsed_endpoints: list[EndpointSpec] = Field(default_factory=list)
    base_url: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class GenerateAPITestsRequest(BaseModel):
    ai_config_id: Optional[str] = None
    count_per_endpoint: int = Field(default=3, ge=1, le=10)


# ---------------------------------------------------------------------------
# Test Cases
# ---------------------------------------------------------------------------

TestType = Literal["functional", "ui", "api", "e2e", "negative", "security"]
TestPriority = Literal["low", "medium", "high", "critical"]
TestStatus = Literal["draft", "ready", "passed", "failed", "blocked", "deprecated"]


class TestCaseStep(BaseModel):
    step_number: Optional[int] = Field(default=None, ge=1)
    action: str = Field(..., min_length=1, max_length=4000)
    expected: str = ""
    data: str = ""

    @field_validator("action")
    @classmethod
    def action_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Step action must not be blank")
        return value.strip()


class TestCaseBase(BaseModel):
    case_key: Optional[str] = None
    title: str = Field(..., min_length=1, max_length=300)
    description: str = ""
    test_type: TestType = "functional"
    priority: TestPriority = "medium"
    status: TestStatus = "draft"
    preconditions: Optional[str] = None
    steps: list[TestCaseStep | str] = Field(default_factory=list)
    expected_result: str = ""
    tags: list[str] = Field(default_factory=list)


class TestCaseCreate(TestCaseBase):
    project_id: str
    requirement_id: Optional[str] = None
    api_spec_id: Optional[str] = None


class TestCaseUpdate(BaseModel):
    case_key: Optional[str] = None
    title: Optional[str] = Field(default=None, min_length=1, max_length=300)
    description: Optional[str] = None
    test_type: Optional[TestType] = None
    priority: Optional[TestPriority] = None
    status: Optional[TestStatus] = None
    preconditions: Optional[str] = None
    steps: Optional[list[TestCaseStep | str]] = None
    expected_result: Optional[str] = None
    tags: Optional[list[str]] = None


class TestCaseResponse(TestCaseBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    user_id: str
    requirement_id: Optional[str] = None
    api_spec_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Automation Scripts & Test Runs
# ---------------------------------------------------------------------------

ScriptType = Literal["ui", "api"]


class AutomationScriptCreate(BaseModel):
    project_id: str
    test_case_id: Optional[str] = None
    api_spec_id: Optional[str] = None
    name: str = Field(..., min_length=1, max_length=255)
    file_name: Optional[str] = None
    framework: str = "playwright"
    script_type: ScriptType = "ui"
    code: str = Field(..., min_length=1)


class AutomationScriptUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    file_name: Optional[str] = None
    code: Optional[str] = Field(default=None, min_length=1)


class AutomationScriptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    user_id: str
    test_case_id: Optional[str] = None
    api_spec_id: Optional[str] = None
    name: str
    file_name: Optional[str] = None
    framework: str
    script_type: ScriptType = "ui"
    code: str
    created_at: datetime
    updated_at: datetime


class GenerateScriptRequest(BaseModel):
    project_id: Optional[str] = None
    test_case_id: Optional[str] = None
    api_spec_id: Optional[str] = None
    ai_config_id: Optional[str] = None
    base_url: Optional[str] = None


RunStatus = Literal["queued", "running", "passed", "failed", "error", "timeout"]


class TestRunCreate(BaseModel):
    project_id: str
    script_id: str
    status: RunStatus = "queued"
    duration_ms: Optional[int] = None
    stdout: str = ""
    stderr: str = ""
    screenshots: list[str] = Field(default_factory=list)
    report_json: Optional[dict[str, Any]] = None
    error_message: Optional[str] = None


class TestRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    script_id: str
    user_id: str
    status: RunStatus
    duration_ms: Optional[int] = None
    stdout: str = ""
    stderr: str = ""
    screenshots: list[str] = Field(default_factory=list)
    report_json: Optional[dict[str, Any]] = None
    error_message: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None


class RunScriptRequest(BaseModel):
    base_url: Optional[str] = None
    timeout_seconds: Optional[int] = Field(default=60, ge=5, le=300)


# ---------------------------------------------------------------------------
# Exports & QA Reports
# ---------------------------------------------------------------------------


class ExportRequest(BaseModel):
    project_id: str
    test_case_ids: Optional[list[str]] = None
    status: Optional[TestStatus] = None
    priority: Optional[TestPriority] = None


class ExportLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    user_id: str
    export_format: str = "xlsx"
    record_count: int
    file_name: str
    created_at: datetime


class QAReportResponse(BaseModel):
    project_id: Optional[str] = None
    total_projects: int
    total_requirements: int
    total_test_cases: int
    total_automation_scripts: int
    total_test_runs: int
    pass_rate: float
    priority_breakdown: dict[str, int]
    status_breakdown: dict[str, int]
    recent_runs: list[TestRunResponse] = Field(default_factory=list)
