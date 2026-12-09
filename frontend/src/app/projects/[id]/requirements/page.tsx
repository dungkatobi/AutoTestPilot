"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowRight,
  FileText,
  FileUp,
  Loader2,
  Sparkles,
  Trash2,
} from "lucide-react";
import { apiClient } from "@/lib/api-client";
import type { AIProviderConfig, Project, Requirement } from "@/lib/types";
import { StatusBadge } from "@/components/StatusBadge";

export default function ProjectRequirementsPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const projectId = params.id;

  const [project, setProject] = useState<Project | null>(null);
  const [requirements, setRequirements] = useState<Requirement[]>([]);
  const [aiConfigs, setAiConfigs] = useState<AIProviderConfig[]>([]);
  const [selectedReq, setSelectedReq] = useState<Requirement | null>(null);

  const [mode, setMode] = useState<"upload" | "text">("upload");
  const [title, setTitle] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [rawContent, setRawContent] = useState("");

  const [selectedAiId, setSelectedAiId] = useState("");
  const [caseCount, setCaseCount] = useState(5);

  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [generatingId, setGeneratingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [proj, reqs, cfgs] = await Promise.all([
        apiClient.getProject(projectId),
        apiClient.listRequirements(projectId),
        apiClient.listAIConfigs(),
      ]);
      setProject(proj);
      setRequirements(reqs);
      setAiConfigs(cfgs);
      if (reqs.length > 0 && !selectedReq) {
        setSelectedReq(reqs[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load requirements");
    } finally {
      setLoading(false);
    }
  }, [projectId, selectedReq]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setUploading(true);
    try {
      let created: Requirement;
      if (mode === "upload") {
        if (!file) throw new Error("Please select a PDF, DOCX, XLSX, or CSV file.");
        created = await apiClient.uploadRequirement(
          projectId,
          title.trim() || file.name,
          file
        );
      } else {
        created = await apiClient.createRequirement({
          project_id: projectId,
          title: title.trim() || "Untitled Requirement",
          source_type: "text",
          raw_content: rawContent,
        });
      }
      setTitle("");
      setFile(null);
      setRawContent("");
      setSelectedReq(created);
      setNotice("Requirement parsed and saved.");
      const reqs = await apiClient.listRequirements(projectId);
      setRequirements(reqs);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save requirement");
    } finally {
      setUploading(false);
    }
  };

  const handleGenerate = async (reqId: string) => {
    setError(null);
    setNotice(null);
    setGeneratingId(reqId);
    try {
      const generated = await apiClient.generateTestCasesFromRequirement(reqId, {
        count: caseCount,
        ai_config_id: selectedAiId || undefined,
      });
      setNotice(`Generated ${generated.length} test cases! Redirecting...`);
      setTimeout(() => {
        router.push(`/projects/${projectId}/test-cases`);
      }, 600);
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI generation failed");
    } finally {
      setGeneratingId(null);
    }
  };

  const handleDelete = async (reqId: string) => {
    try {
      await apiClient.deleteRequirement(reqId);
      const next = requirements.filter((r) => r.id !== reqId);
      setRequirements(next);
      if (selectedReq?.id === reqId) {
        setSelectedReq(next[0] ?? null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete requirement");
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
            Requirements & Document Parser
          </h1>
          <p className="text-sm text-zinc-400 mt-1">
            Upload PDF, DOCX, or Excel specifications, preview extracted text, and generate AI test cases.
          </p>
        </div>

        <Link
          href={`/projects/${projectId}/test-cases`}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-zinc-900 border border-zinc-800 hover:bg-zinc-800 text-xs font-medium text-zinc-200 self-start"
        >
          View Test Cases
          <ArrowRight className="w-3.5 h-3.5" />
        </Link>
      </div>

      {error && (
        <div className="p-3.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">
          {error}
        </div>
      )}

      {notice && (
        <div className="p-3.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-300">
          {notice}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Upload / Create */}
        <div className="lg:col-span-5 space-y-6">
          <form
            onSubmit={handleSubmit}
            className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 space-y-4"
          >
            <div className="flex rounded-lg bg-zinc-950 p-1 border border-zinc-800">
              <button
                type="button"
                onClick={() => setMode("upload")}
                className={`flex-1 py-1.5 text-xs font-medium rounded-md cursor-pointer ${
                  mode === "upload"
                    ? "bg-zinc-800 text-zinc-100"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                Upload File
              </button>
              <button
                type="button"
                onClick={() => setMode("text")}
                className={`flex-1 py-1.5 text-xs font-medium rounded-md cursor-pointer ${
                  mode === "text"
                    ? "bg-zinc-800 text-zinc-100"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                Paste Text
              </button>
            </div>

            <div className="space-y-1.5">
              <label className="block text-xs font-medium text-zinc-300">
                Requirement Title
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., User Authentication & Checkout PRD"
                className="w-full px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-sm text-zinc-100 focus:outline-none focus:border-indigo-500"
              />
            </div>

            {mode === "upload" ? (
              <div className="space-y-1.5">
                <label className="block text-xs font-medium text-zinc-300">
                  Document (.pdf, .docx, .xlsx, .csv)
                </label>
                <label className="flex flex-col items-center justify-center p-6 rounded-xl border border-dashed border-zinc-700 bg-zinc-950/60 hover:border-indigo-500/60 cursor-pointer transition-colors">
                  <FileUp className="w-6 h-6 text-indigo-400 mb-2" />
                  <span className="text-xs text-zinc-300 font-medium">
                    {file ? file.name : "Click to select document"}
                  </span>
                  <span className="text-[11px] text-zinc-500 mt-1">
                    PDF, Word, or Excel spreadsheets
                  </span>
                  <input
                    type="file"
                    accept=".pdf,.docx,.xlsx,.xls,.csv,.txt"
                    onChange={(e) => setFile(e.target.files?.[0] || null)}
                    className="hidden"
                  />
                </label>
              </div>
            ) : (
              <div className="space-y-1.5">
                <label className="block text-xs font-medium text-zinc-300">
                  Requirement Text
                </label>
                <textarea
                  required
                  rows={6}
                  value={rawContent}
                  onChange={(e) => setRawContent(e.target.value)}
                  placeholder="As a user, I should be able to sign in with email and password..."
                  className="w-full px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-sm text-zinc-100 focus:outline-none focus:border-indigo-500"
                />
              </div>
            )}

            <button
              type="submit"
              disabled={uploading}
              className="w-full py-2.5 px-4 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-sm font-medium transition-colors cursor-pointer"
            >
              {uploading ? "Parsing..." : "Save & Extract Text"}
            </button>
          </form>

          {/* List of requirements */}
          <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 overflow-hidden">
            <div className="px-4 py-3 border-b border-zinc-800 flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                Uploaded Requirements ({requirements.length})
              </span>
            </div>

            {loading ? (
              <div className="p-4 text-xs text-zinc-500">Loading...</div>
            ) : requirements.length === 0 ? (
              <div className="p-6 text-center text-xs text-zinc-500">
                No requirements yet.
              </div>
            ) : (
              <div className="divide-y divide-zinc-800/80 max-h-80 overflow-y-auto">
                {requirements.map((req) => (
                  <div
                    key={req.id}
                    onClick={() => setSelectedReq(req)}
                    className={`p-3.5 flex items-center justify-between gap-3 cursor-pointer transition-colors ${
                      selectedReq?.id === req.id
                        ? "bg-indigo-600/10"
                        : "hover:bg-zinc-800/40"
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <FileText className="w-4 h-4 text-sky-400 shrink-0" />
                        <p className="text-sm font-medium text-zinc-200 truncate">
                          {req.title}
                        </p>
                      </div>
                      <div className="flex items-center gap-2 mt-1">
                        <StatusBadge value={req.source_type} />
                        {req.file_name && (
                          <span className="text-[11px] text-zinc-500 truncate">
                            {req.file_name}
                          </span>
                        )}
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDelete(req.id);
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

        {/* Right: Extracted Text Preview & AI Generation */}
        <div className="lg:col-span-7">
          {selectedReq ? (
            <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 space-y-4 h-full flex flex-col">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-zinc-800">
                <div>
                  <h2 className="text-base font-semibold text-zinc-100">
                    {selectedReq.title}
                  </h2>
                  <p className="text-xs text-zinc-500 mt-0.5">
                    Extracted Content Preview ({selectedReq.raw_content.length} chars)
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

                  <input
                    type="number"
                    min={1}
                    max={25}
                    value={caseCount}
                    onChange={(e) => setCaseCount(Number(e.target.value) || 5)}
                    className="w-16 px-2.5 py-1.5 rounded-lg bg-zinc-950 border border-zinc-800 text-xs text-zinc-200"
                    title="Number of test cases"
                  />

                  <button
                    type="button"
                    disabled={generatingId === selectedReq.id}
                    onClick={() => handleGenerate(selectedReq.id)}
                    className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-xs font-medium transition-colors cursor-pointer"
                  >
                    {generatingId === selectedReq.id ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Sparkles className="w-3.5 h-3.5" />
                    )}
                    {generatingId === selectedReq.id
                      ? "Generating..."
                      : "Generate Test Cases"}
                  </button>
                </div>
              </div>

              <pre className="flex-1 p-4 rounded-lg bg-zinc-950 border border-zinc-800 text-xs text-zinc-300 font-mono whitespace-pre-wrap overflow-y-auto max-h-[520px]">
                {selectedReq.raw_content}
              </pre>
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-zinc-800 p-12 text-center text-sm text-zinc-500 h-full flex items-center justify-center">
              Select or upload a requirement to preview its extracted text and generate test cases.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
