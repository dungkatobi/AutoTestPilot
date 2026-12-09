"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  Code2,
  Loader2,
  Play,
  Plus,
  Sparkles,
  Trash2,
  Upload,
  Webhook,
} from "lucide-react";
import { apiClient } from "@/lib/api-client";
import type {
  AIProviderConfig,
  APISpec,
  APISpecFormat,
  Project,
} from "@/lib/types";
import { StatusBadge } from "@/components/StatusBadge";

export default function ProjectAPITestingPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const projectId = params.id;

  const [project, setProject] = useState<Project | null>(null);
  const [specs, setSpecs] = useState<APISpec[]>([]);
  const [aiConfigs, setAiConfigs] = useState<AIProviderConfig[]>([]);
  const [selectedSpec, setSelectedSpec] = useState<APISpec | null>(null);

  const [inputMode, setInputMode] = useState<"spec" | "manual">("spec");
  const [name, setName] = useState("");
  const [specFormat, setSpecFormat] = useState<APISpecFormat>("openapi_json");
  const [rawSpec, setRawSpec] = useState("");
  const [baseUrl, setBaseUrl] = useState("");

  // Manual endpoint builder
  const [manualMethod, setManualMethod] = useState("GET");
  const [manualPath, setManualPath] = useState("/api/v1/users");
  const [manualSummary, setManualSummary] = useState("");

  const [selectedAiId, setSelectedAiId] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [generatingCases, setGeneratingCases] = useState(false);
  const [generatingScript, setGeneratingScript] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [proj, list, cfgs] = await Promise.all([
        apiClient.getProject(projectId),
        apiClient.listAPISpecs(projectId),
        apiClient.listAIConfigs(),
      ]);
      setProject(proj);
      setSpecs(list);
      setAiConfigs(cfgs);
      if (proj.base_url && !baseUrl) setBaseUrl(proj.base_url);
      if (list.length > 0 && !selectedSpec) setSelectedSpec(list[0]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load API specs");
    } finally {
      setLoading(false);
    }
  }, [projectId, baseUrl, selectedSpec]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    setRawSpec(text);
    if (!name) setName(file.name);
    if (file.name.endsWith(".yaml") || file.name.endsWith(".yml")) {
      setSpecFormat("openapi_yaml");
    } else {
      setSpecFormat("openapi_json");
    }
  };

  const handleSaveSpec = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setSaving(true);
    try {
      const payloadRaw =
        inputMode === "manual"
          ? JSON.stringify({
              method: manualMethod,
              path: manualPath,
              summary: manualSummary,
            })
          : rawSpec;

      const created = await apiClient.createAPISpec({
        project_id: projectId,
        name:
          name.trim() ||
          (inputMode === "manual" ? `${manualMethod} ${manualPath}` : "OpenAPI Spec"),
        spec_format: inputMode === "manual" ? "manual" : specFormat,
        raw_spec: payloadRaw,
        base_url: baseUrl.trim() || null,
      });

      setSelectedSpec(created);
      setNotice("API specification parsed and saved.");
      const list = await apiClient.listAPISpecs(projectId);
      setSpecs(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save API spec");
    } finally {
      setSaving(false);
    }
  };

  const handleGenerateCases = async () => {
    if (!selectedSpec) return;
    setGeneratingCases(true);
    setError(null);
    setNotice(null);
    try {
      const generated = await apiClient.generateTestCasesFromAPISpec(
        selectedSpec.id,
        { ai_config_id: selectedAiId || undefined }
      );
      setNotice(`Generated ${generated.length} API test cases!`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate API test cases");
    } finally {
      setGeneratingCases(false);
    }
  };

  const handleGeneratePlaywright = async () => {
    if (!selectedSpec) return;
    setGeneratingScript(true);
    setError(null);
    try {
      await apiClient.generatePlaywrightFromAPISpec(selectedSpec.id, {
        ai_config_id: selectedAiId || undefined,
      });
      router.push(`/projects/${projectId}/automation`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate Playwright script");
    } finally {
      setGeneratingScript(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await apiClient.deleteAPISpec(id);
      const next = specs.filter((s) => s.id !== id);
      setSpecs(next);
      if (selectedSpec?.id === id) setSelectedSpec(next[0] ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete API spec");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="text-xs text-zinc-500 mb-1">
            <Link href="/projects" className="hover:text-zinc-300">
              Projects
            </Link>{" "}
            / <span className="text-zinc-300">{project?.name || "..."}</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-zinc-100">
            API Testing & OpenAPI Parser
          </h1>
          <p className="text-sm text-zinc-400 mt-1">
            Paste or upload OpenAPI JSON/YAML, or define a manual endpoint to generate API test cases & Playwright API scripts.
          </p>
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">
          {error}
        </div>
      )}

      {notice && (
        <div className="p-3.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-300 flex items-center justify-between">
          <span>{notice}</span>
          <Link
            href={`/projects/${projectId}/test-cases`}
            className="underline font-medium"
          >
            View Test Cases →
          </Link>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Input Form + Spec List */}
        <div className="lg:col-span-5 space-y-6">
          <form
            onSubmit={handleSaveSpec}
            className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 space-y-4"
          >
            <div className="flex rounded-lg bg-zinc-950 p-1 border border-zinc-800">
              <button
                type="button"
                onClick={() => setInputMode("spec")}
                className={`flex-1 py-1.5 text-xs font-medium rounded-md cursor-pointer ${
                  inputMode === "spec"
                    ? "bg-zinc-800 text-zinc-100"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                OpenAPI JSON / YAML
              </button>
              <button
                type="button"
                onClick={() => setInputMode("manual")}
                className={`flex-1 py-1.5 text-xs font-medium rounded-md cursor-pointer ${
                  inputMode === "manual"
                    ? "bg-zinc-800 text-zinc-100"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                Manual Endpoint
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Spec Name (e.g. Users API)"
                className="px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-xs text-zinc-100"
              />
              <input
                type="url"
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder="Base URL (https://api.example.com)"
                className="px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-xs text-zinc-100"
              />
            </div>

            {inputMode === "spec" ? (
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <select
                    value={specFormat}
                    onChange={(e) => setSpecFormat(e.target.value as APISpecFormat)}
                    className="px-2.5 py-1.5 rounded-lg bg-zinc-950 border border-zinc-800 text-xs text-zinc-200"
                  >
                    <option value="openapi_json">OpenAPI JSON</option>
                    <option value="openapi_yaml">OpenAPI YAML</option>
                  </select>

                  <label className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-xs text-zinc-200 cursor-pointer">
                    <Upload className="w-3.5 h-3.5" />
                    Upload File
                    <input
                      type="file"
                      accept=".json,.yaml,.yml"
                      onChange={handleFileUpload}
                      className="hidden"
                    />
                  </label>
                </div>

                <textarea
                  required
                  rows={8}
                  value={rawSpec}
                  onChange={(e) => setRawSpec(e.target.value)}
                  placeholder='{"openapi": "3.0.0", "paths": { "/users": { "get": { "summary": "List users" } } }}'
                  className="w-full p-3 rounded-lg bg-zinc-950 border border-zinc-800 text-xs font-mono text-zinc-200 focus:outline-none focus:border-indigo-500"
                />
              </div>
            ) : (
              <div className="space-y-3">
                <div className="flex gap-2">
                  <select
                    value={manualMethod}
                    onChange={(e) => setManualMethod(e.target.value)}
                    className="px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-xs font-semibold text-cyan-300"
                  >
                    <option value="GET">GET</option>
                    <option value="POST">POST</option>
                    <option value="PUT">PUT</option>
                    <option value="PATCH">PATCH</option>
                    <option value="DELETE">DELETE</option>
                  </select>
                  <input
                    type="text"
                    required
                    value={manualPath}
                    onChange={(e) => setManualPath(e.target.value)}
                    placeholder="/api/v1/orders"
                    className="flex-1 px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-xs font-mono text-zinc-100"
                  />
                </div>
                <input
                  type="text"
                  value={manualSummary}
                  onChange={(e) => setManualSummary(e.target.value)}
                  placeholder="Endpoint description / expected behavior"
                  className="w-full px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-xs text-zinc-100"
                />
              </div>
            )}

            <button
              type="submit"
              disabled={saving}
              className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-xs font-medium cursor-pointer"
            >
              <Plus className="w-4 h-4" />
              {saving ? "Parsing..." : "Parse & Save API Spec"}
            </button>
          </form>

          {/* Saved API Specs */}
          <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 overflow-hidden">
            <div className="px-4 py-3 border-b border-zinc-800 text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Saved API Specs ({specs.length})
            </div>
            {loading ? (
              <div className="p-4 text-xs text-zinc-500">Loading...</div>
            ) : specs.length === 0 ? (
              <div className="p-6 text-center text-xs text-zinc-500">
                No API specs added yet.
              </div>
            ) : (
              <div className="divide-y divide-zinc-800/80 max-h-72 overflow-y-auto">
                {specs.map((spec) => (
                  <div
                    key={spec.id}
                    onClick={() => setSelectedSpec(spec)}
                    className={`p-3.5 flex items-center justify-between gap-3 cursor-pointer ${
                      selectedSpec?.id === spec.id
                        ? "bg-indigo-600/10"
                        : "hover:bg-zinc-800/40"
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <Webhook className="w-4 h-4 text-cyan-400 shrink-0" />
                        <span className="text-sm font-medium text-zinc-200 truncate">
                          {spec.name}
                        </span>
                      </div>
                      <div className="flex items-center gap-2 mt-1">
                        <StatusBadge value={spec.spec_format} />
                        <span className="text-[11px] text-zinc-500">
                          {spec.parsed_endpoints?.length ?? 0} endpoints
                        </span>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDelete(spec.id);
                      }}
                      className="p-1.5 rounded text-zinc-500 hover:text-rose-400 hover:bg-zinc-800 cursor-pointer"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Right: Parsed Endpoints & Actions */}
        <div className="lg:col-span-7">
          {selectedSpec ? (
            <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 space-y-5">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-zinc-800">
                <div>
                  <h2 className="text-base font-semibold text-zinc-100">
                    {selectedSpec.name}
                  </h2>
                  <p className="text-xs text-zinc-500 mt-0.5">
                    {selectedSpec.base_url || "No base URL specified"}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={selectedAiId}
                    onChange={(e) => setSelectedAiId(e.target.value)}
                    className="px-2.5 py-1.5 rounded-lg bg-zinc-950 border border-zinc-800 text-xs text-zinc-200"
                  >
                    <option value="">Default AI Provider</option>
                    {aiConfigs.map((cfg) => (
                      <option key={cfg.id} value={cfg.id}>
                        {cfg.provider} ({cfg.model_name})
                      </option>
                    ))}
                  </select>

                  <button
                    type="button"
                    disabled={generatingCases}
                    onClick={handleGenerateCases}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-xs font-medium cursor-pointer"
                  >
                    {generatingCases ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Sparkles className="w-3.5 h-3.5" />
                    )}
                    Generate API Cases
                  </button>

                  <button
                    type="button"
                    disabled={generatingScript}
                    onClick={handleGeneratePlaywright}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-500 disabled:opacity-50 text-white text-xs font-medium cursor-pointer"
                  >
                    {generatingScript ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Play className="w-3.5 h-3.5" />
                    )}
                    Generate Playwright
                  </button>
                </div>
              </div>

              <div className="space-y-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Parsed Endpoints ({selectedSpec.parsed_endpoints?.length ?? 0})
                </h3>
                {!selectedSpec.parsed_endpoints?.length ? (
                  <p className="text-xs text-zinc-500 py-4">
                    No endpoints extracted from spec.
                  </p>
                ) : (
                  <div className="space-y-2 max-h-[460px] overflow-y-auto pr-1">
                    {selectedSpec.parsed_endpoints.map((ep, idx) => (
                      <div
                        key={`${ep.method}-${ep.path}-${idx}`}
                        className="p-3 rounded-lg bg-zinc-950 border border-zinc-800 flex items-start justify-between gap-3"
                      >
                        <div className="space-y-1 min-w-0">
                          <div className="flex items-center gap-2">
                            <span className="px-2 py-0.5 rounded text-[11px] font-bold uppercase bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                              {ep.method}
                            </span>
                            <code className="text-xs font-mono text-zinc-200 truncate">
                              {ep.path}
                            </code>
                          </div>
                          {ep.summary && (
                            <p className="text-xs text-zinc-400">{ep.summary}</p>
                          )}
                        </div>
                        <Code2 className="w-4 h-4 text-zinc-600 shrink-0 mt-0.5" />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-zinc-800 p-12 text-center text-sm text-zinc-500 h-full flex items-center justify-center">
              Select or add an OpenAPI spec / manual endpoint to inspect parsed routes and generate tests.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
