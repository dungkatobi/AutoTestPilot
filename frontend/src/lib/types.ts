export type AIProviderType = "gemini" | "openai" | "custom";
export type RequirementSourceType = "text" | "pdf" | "docx" | "xlsx" | "csv";
export type APISpecFormat = "openapi_json" | "openapi_yaml" | "manual";
export type TestCaseType = "ui" | "api" | "e2e" | "functional" | "negative" | "security";
export type TestCasePriority = "critical" | "high" | "medium" | "low";
export type TestCaseStatus = "draft" | "ready" | "passed" | "failed" | "blocked" | "deprecated";
export type AutomationScriptType = "ui" | "api";
export type TestRunStatus = "queued" | "running" | "passed" | "failed" | "error" | "timeout";

export interface Project {
  id: string;
  user_id: string;
  name: string;
  description: string | null;
  base_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProjectCreate {
  name: string;
  description?: string | null;
  base_url?: string | null;
}

export interface ProjectUpdate {
  name?: string;
  description?: string | null;
  base_url?: string | null;
}

export interface AIProviderConfig {
  id: string;
  user_id: string;
  provider: AIProviderType;
  model_name: string;
  base_url: string | null;
  masked_api_key: string;
  is_default: boolean;
  created_at: string;
  updated_at: string;
}

export interface AIProviderConfigCreate {
  provider: AIProviderType;
  model_name: string;
  base_url?: string | null;
  api_key: string;
  is_default?: boolean;
}

export interface AIProviderConfigUpdate {
  provider?: AIProviderType;
  model_name?: string;
  base_url?: string | null;
  api_key?: string;
  is_default?: boolean;
}

export interface Requirement {
  id: string;
  project_id: string;
  user_id: string;
  title: string;
  source_type: RequirementSourceType;
  file_name: string | null;
  raw_content: string;
  created_at: string;
  updated_at: string;
}

export interface RequirementCreate {
  project_id: string;
  title: string;
  source_type?: RequirementSourceType;
  file_name?: string | null;
  raw_content: string;
}

export interface EndpointSpec {
  method: string;
  path: string;
  summary?: string | null;
  description?: string | null;
  parameters?: Record<string, unknown>[];
  request_body?: Record<string, unknown> | null;
  responses?: Record<string, unknown>;
}

export interface APISpec {
  id: string;
  project_id: string;
  user_id: string;
  name: string;
  spec_format: APISpecFormat;
  raw_spec: string;
  parsed_endpoints: EndpointSpec[];
  base_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface APISpecCreate {
  project_id: string;
  name: string;
  spec_format?: APISpecFormat;
  raw_spec: string;
  base_url?: string | null;
}

export interface TestCaseStep {
  step_number?: number | null;
  action: string;
  expected?: string;
  data?: string;
}

export interface TestCase {
  id: string;
  project_id: string;
  user_id: string;
  requirement_id: string | null;
  api_spec_id: string | null;
  case_key: string | null;
  title: string;
  description: string | null;
  test_type: TestCaseType;
  priority: TestCasePriority;
  status: TestCaseStatus;
  preconditions: string | null;
  steps: (TestCaseStep | string)[];
  expected_result: string | null;
  tags: string[];
  created_at: string;
  updated_at: string;
}

export interface TestCaseCreate {
  project_id: string;
  requirement_id?: string | null;
  api_spec_id?: string | null;
  case_key?: string | null;
  title: string;
  description?: string | null;
  test_type?: TestCaseType;
  priority?: TestCasePriority;
  status?: TestCaseStatus;
  preconditions?: string | null;
  steps?: (TestCaseStep | string)[];
  expected_result?: string | null;
  tags?: string[];
}

export interface TestCaseUpdate {
  title?: string;
  description?: string | null;
  test_type?: TestCaseType;
  priority?: TestCasePriority;
  status?: TestCaseStatus;
  preconditions?: string | null;
  steps?: (TestCaseStep | string)[];
  expected_result?: string | null;
  tags?: string[];
}

export interface AutomationScript {
  id: string;
  project_id: string;
  user_id: string;
  test_case_id: string | null;
  api_spec_id: string | null;
  name: string;
  file_name: string;
  framework: string;
  script_type: AutomationScriptType;
  code: string;
  created_at: string;
  updated_at: string;
}

export interface TestRunScreenshot {
  name?: string;
  base64?: string;
  data_url?: string;
  content_type?: string;
}

export interface TestRun {
  id: string;
  project_id: string;
  user_id: string;
  script_id: string;
  status: TestRunStatus;
  duration_ms: number | null;
  stdout: string | null;
  stderr: string | null;
  error_message: string | null;
  screenshots: (TestRunScreenshot | string)[];
  report_json: Record<string, unknown> | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface QAReport {
  total_projects: number;
  total_requirements?: number;
  total_test_cases: number;
  total_scripts?: number;
  total_runs?: number;
  pass_rate: number;
  by_priority: Record<string, number>;
  by_status: Record<string, number>;
  by_type?: Record<string, number>;
  recent_runs: TestRun[];
}
