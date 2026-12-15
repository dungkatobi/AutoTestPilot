import { getAccessToken } from "./supabase";
import type {
  AIProviderConfig,
  AIProviderConfigCreate,
  AIProviderConfigUpdate,
  APISpec,
  APISpecCreate,
  AutomationScript,
  Project,
  ProjectCreate,
  ProjectUpdate,
  QAReport,
  Requirement,
  RequirementCreate,
  TestCase,
  TestCaseCreate,
  TestCaseUpdate,
  TestRun,
} from "./types";

const API_BASE =
  (typeof process !== "undefined" && process.env.NEXT_PUBLIC_API_URL) ||
  "http://localhost:8000";

const API_V1 = `${API_BASE.replace(/\/$/, "")}/api/v1`;

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

async function authHeaders(extra?: Record<string, string>): Promise<Record<string, string>> {
  const token = await getAccessToken();
  const headers: Record<string, string> = { ...extra };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const isFormData =
    typeof FormData !== "undefined" && options.body instanceof FormData;
  const headers = await authHeaders(
    isFormData
      ? (options.headers as Record<string, string> | undefined)
      : {
          "Content-Type": "application/json",
          ...(options.headers as Record<string, string> | undefined),
        }
  );

  const res = await fetch(`${API_V1}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      detail = data.detail || data.message || detail;
    } catch {
      const text = await res.text().catch(() => "");
      if (text) detail = text;
    }
    throw new ApiError(res.status, detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return (await res.json()) as T;
}

async function downloadBlob(path: string, options: RequestInit = {}): Promise<Blob> {
  const headers = await authHeaders(
    options.body && !(options.body instanceof FormData)
      ? { "Content-Type": "application/json" }
      : undefined
  );
  const res = await fetch(`${API_V1}${path}`, { ...options, headers });
  if (!res.ok) {
    const text = await res.text().catch(() => `HTTP ${res.status}`);
    throw new ApiError(res.status, text);
  }
  return await res.blob();
}

export const apiClient = {
  // Projects
  listProjects: () => request<Project[]>("/projects"),
  getProject: (id: string) => request<Project>(`/projects/${id}`),
  createProject: (data: ProjectCreate) =>
    request<Project>("/projects", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  updateProject: (id: string, data: ProjectUpdate) =>
    request<Project>(`/projects/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
  deleteProject: (id: string) =>
    request<void>(`/projects/${id}`, { method: "DELETE" }),

  // AI Provider Configs (BYOK)
  listAIConfigs: () => request<AIProviderConfig[]>("/ai-configs"),
  createAIConfig: (data: AIProviderConfigCreate) =>
    request<AIProviderConfig>("/ai-configs", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  updateAIConfig: (id: string, data: AIProviderConfigUpdate) =>
    request<AIProviderConfig>(`/ai-configs/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
  deleteAIConfig: (id: string) =>
    request<void>(`/ai-configs/${id}`, { method: "DELETE" }),

  // Requirements
  listRequirements: (projectId: string) =>
    request<Requirement[]>(`/requirements?project_id=${encodeURIComponent(projectId)}`),
  createRequirement: (data: RequirementCreate) =>
    request<Requirement>("/requirements", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  uploadRequirement: (projectId: string, title: string, file: File) => {
    const form = new FormData();
    form.append("project_id", projectId);
    form.append("title", title);
    form.append("file", file);
    return request<Requirement>("/requirements/upload", {
      method: "POST",
      body: form,
    });
  },
  deleteRequirement: (id: string) =>
    request<void>(`/requirements/${id}`, { method: "DELETE" }),
  generateTestCasesFromRequirement: (
    requirementId: string,
    options?: { count?: number; ai_config_id?: string }
  ) =>
    request<TestCase[]>(`/requirements/${requirementId}/generate-test-cases`, {
      method: "POST",
      body: JSON.stringify(options || {}),
    }),

  // Test Cases
  listTestCases: (
    projectId: string,
    filters?: { status?: string; priority?: string; test_type?: string }
  ) => {
    const params = new URLSearchParams({ project_id: projectId });
    if (filters?.status) params.set("status", filters.status);
    if (filters?.priority) params.set("priority", filters.priority);
    if (filters?.test_type) params.set("test_type", filters.test_type);
    return request<TestCase[]>(`/test-cases?${params.toString()}`);
  },
  createTestCase: (data: TestCaseCreate) =>
    request<TestCase>("/test-cases", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  updateTestCase: (id: string, data: TestCaseUpdate) =>
    request<TestCase>(`/test-cases/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
  deleteTestCase: (id: string) =>
    request<void>(`/test-cases/${id}`, { method: "DELETE" }),

  // Exports
  exportTestCasesExcel: (projectId: string, testCaseIds?: string[]) =>
    downloadBlob("/exports/excel", {
      method: "POST",
      body: JSON.stringify({
        project_id: projectId,
        test_case_ids: testCaseIds && testCaseIds.length > 0 ? testCaseIds : undefined,
      }),
    }),

  // Reports
  getQAReport: (projectId?: string) => {
    const query = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
    return request<QAReport>(`/reports/summary${query}`);
  },

  // API Specs
  listAPISpecs: (projectId: string) =>
    request<APISpec[]>(`/api-specs?project_id=${encodeURIComponent(projectId)}`),
  createAPISpec: (data: APISpecCreate) =>
    request<APISpec>("/api-specs", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  deleteAPISpec: (id: string) =>
    request<void>(`/api-specs/${id}`, { method: "DELETE" }),
  generateTestCasesFromAPISpec: (
    specId: string,
    options?: { count?: number; ai_config_id?: string }
  ) =>
    request<TestCase[]>(`/api-specs/${specId}/generate-test-cases`, {
      method: "POST",
      body: JSON.stringify(options || {}),
    }),
  generatePlaywrightFromAPISpec: (
    specId: string,
    options?: { ai_config_id?: string }
  ) =>
    request<AutomationScript>(`/api-specs/${specId}/generate-playwright`, {
      method: "POST",
      body: JSON.stringify(options || {}),
    }),

  // Automation Scripts & Runs
  listAutomationScripts: (projectId: string) =>
    request<AutomationScript[]>(
      `/automation/scripts?project_id=${encodeURIComponent(projectId)}`
    ),
  generateAutomationScript: (payload: {
    project_id: string;
    test_case_id?: string;
    api_spec_id?: string;
    ai_config_id?: string;
  }) =>
    request<AutomationScript>("/automation/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateAutomationScript: (id: string, data: { name?: string; code?: string }) =>
    request<AutomationScript>(`/automation/scripts/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
  deleteAutomationScript: (id: string) =>
    request<void>(`/automation/scripts/${id}`, { method: "DELETE" }),
  downloadAutomationScript: (id: string) =>
    downloadBlob(`/automation/scripts/${id}/download`, { method: "GET" }),
  runAutomationScript: (id: string, baseUrl?: string) =>
    request<TestRun>(`/automation/scripts/${id}/run`, {
      method: "POST",
      body: JSON.stringify(baseUrl ? { base_url: baseUrl } : {}),
    }),
  listTestRuns: (projectId: string, scriptId?: string) => {
    const params = new URLSearchParams({ project_id: projectId });
    if (scriptId) params.set("script_id", scriptId);
    return request<TestRun[]>(`/automation/runs?${params.toString()}`);
  },
};
