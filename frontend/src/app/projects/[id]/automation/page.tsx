"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  Clock,
  Code2,
  Download,
  Image as ImageIcon,
  Loader2,
  Play,
  Save,
  Terminal,
  Trash2,
} from "lucide-react";
import { apiClient } from "@/lib/api-client";
import type { AutomationScript, Project, TestRun } from "@/lib/types";
import { StatusBadge } from "@/components/StatusBadge";

export default function ProjectAutomationPage() {
  const params = useParams<{ id: string }>();
  const projectId = params.id;

  const [project, setProject] = useState<Project | null>(null);
  const [scripts, setScripts] = useState<AutomationScript[]>([]);
  const [selectedScript, setSelectedScript] = useState<AutomationScript | null>(null);
  const [editedCode, setEditedCode] = useState("");
  const [runs, setRuns] = useState<TestRun[]>([]);
  const [activeRun, setActiveRun] = useState<TestRun | null>(null);

  const [loading, setLoading] = useState(true);
  const [savingCode, setSavingCode] = useState(false);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [proj, scriptList, runList] = await Promise.all([
        apiClient.getProject(projectId),
        apiClient.listAutomationScripts(projectId),
        apiClient.listTestRuns(projectId),
      ]);
      setProject(proj);
      setScripts(scriptList);
      setRuns(runList);

      if (scriptList.length > 0 && !selectedScript) {
        setSelectedScript(scriptList[0]);
        setEditedCode(scriptList[0].code);
        const matchingRun = runList.find((r) => r.script_id === scriptList[0].id);
        setActiveRun(matchingRun || runList[0] || null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load automation data");
    } finally {
      setLoading(false);
    }
  }, [projectId, selectedScript]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const selectScript = (script: AutomationScript) => {
    setSelectedScript(script);
    setEditedCode(script.code);
    setNotice(null);
    const latestRun = runs.find((r) => r.script_id === script.id) || null;
    setActiveRun(latestRun);
  };

  const handleSaveCode = async () => {
    if (!selectedScript) return;
    setSavingCode(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await apiClient.updateAutomationScript(selectedScript.id, {
        code: editedCode,
      });
      setSelectedScript(updated);
      setScripts((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
      setNotice("Script saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save script");
    } finally {
      setSavingCode(false);
    }
  };

  const handleDownload = async () => {
    if (!selectedScript) return;
    setError(null);
    try {
      const blob = await apiClient.downloadAutomationScript(selectedScript.id);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = selectedScript.file_name || "test.spec.ts";
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Download failed");
    }
  };

  const handleRunOnServer = async () => {
    if (!selectedScript) return;
    setRunning(true);
    setError(null);
    setNotice(null);
    try {
      // Save edits first if code changed
      if (editedCode !== selectedScript.code) {
        await apiClient.updateAutomationScript(selectedScript.id, {
          code: editedCode,
        });
      }
      const run = await apiClient.runAutomationScript(
        selectedScript.id,
        project?.base_url || undefined
      );
      setActiveRun(run);
      setRuns((prev) => [run, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to execute Playwright script");
    } finally {
      setRunning(false);
    }
  };

  const handleDeleteScript = async (id: string) => {
    try {
      await apiClient.deleteAutomationScript(id);
      const next = scripts.filter((s) => s.id !== id);
      setScripts(next);
      if (selectedScript?.id === id) {
        setSelectedScript(next[0] ?? null);
        setEditedCode(next[0]?.code ?? "");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete script");
    }
  };

  const renderScreenshotSrc = (item: string | { base64?: string; data_url?: string }) => {
    if (typeof item === "string") {
      return item.startsWith("data:") ? item : `data:image/png;base64,${item}`;
    }
    if (item.data_url) return item.data_url;
    if (item.base64) {
      return item.base64.startsWith("data:")
        ? item.base64
        : `data:image/png;base64,${item.base64}`;
    }
    return "";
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
            Playwright Automation & Runner
          </h1>
          <p className="text-sm text-zinc-400 mt-1">
            Inspect or edit <code className="text-zinc-300">@playwright/test</code> TypeScript scripts, download <code className="text-zinc-300">.spec.ts</code>, or execute directly on the server.
          </p>
        </div>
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
        {/* Left: Scripts List */}
        <div className="lg:col-span-4 space-y-4">
          <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 overflow-hidden">
            <div className="px-4 py-3 border-b border-zinc-800 text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Playwright Scripts ({scripts.length})
            </div>

            {loading ? (
              <div className="p-4 text-xs text-zinc-500">Loading scripts...</div>
            ) : scripts.length === 0 ? (
              <div className="p-6 text-center text-xs text-zinc-500">
                No scripts generated yet. Go to Test Cases or API Testing to generate a Playwright script.
              </div>
            ) : (
              <div className="divide-y divide-zinc-800/80 max-h-[540px] overflow-y-auto">
                {scripts.map((sc) => (
                  <div
                    key={sc.id}
                    onClick={() => selectScript(sc)}
                    className={`p-3.5 flex items-center justify-between gap-2 cursor-pointer ${
                      selectedScript?.id === sc.id
                        ? "bg-indigo-600/10"
                        : "hover:bg-zinc-800/40"
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <Code2 className="w-4 h-4 text-violet-400 shrink-0" />
                        <p className="text-sm font-medium text-zinc-200 truncate">
                          {sc.name}
                        </p>
                      </div>
                      <div className="flex items-center gap-2 mt-1">
                        <StatusBadge value={sc.script_type} />
                        <span className="text-[11px] font-mono text-zinc-500 truncate">
                          {sc.file_name}
                        </span>
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDeleteScript(sc.id);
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

        {/* Right: Code Editor + Runner Output */}
        <div className="lg:col-span-8 space-y-6">
          {selectedScript ? (
            <>
              <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 overflow-hidden">
                <div className="px-4 py-3 border-b border-zinc-800 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <span className="text-sm font-semibold text-zinc-100">
                      {selectedScript.file_name}
                    </span>
                    <span className="ml-2 text-xs text-zinc-500">
                      ({selectedScript.framework})
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={handleSaveCode}
                      disabled={savingCode}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-xs font-medium text-zinc-200 cursor-pointer"
                    >
                      <Save className="w-3.5 h-3.5" />
                      {savingCode ? "Saving..." : "Save"}
                    </button>

                    <button
                      type="button"
                      onClick={handleDownload}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-xs font-medium text-zinc-200 cursor-pointer"
                    >
                      <Download className="w-3.5 h-3.5" />
                      Download .spec.ts
                    </button>

                    <button
                      type="button"
                      onClick={handleRunOnServer}
                      disabled={running}
                      className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-xs font-semibold cursor-pointer"
                    >
                      {running ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      ) : (
                        <Play className="w-3.5 h-3.5" />
                      )}
                      {running ? "Running Playwright..." : "Run on Server"}
                    </button>
                  </div>
                </div>

                <textarea
                  value={editedCode}
                  onChange={(e) => setEditedCode(e.target.value)}
                  spellCheck={false}
                  rows={16}
                  className="w-full p-4 bg-zinc-950 text-xs font-mono text-zinc-200 focus:outline-none resize-y"
                />
              </div>

              {/* Execution Result / Logs */}
              <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 overflow-hidden">
                <div className="px-4 py-3 border-b border-zinc-800 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Terminal className="w-4 h-4 text-indigo-400" />
                    <span className="text-sm font-semibold text-zinc-200">
                      Execution Output
                    </span>
                  </div>

                  {running ? (
                    <StatusBadge value="running" />
                  ) : activeRun ? (
                    <div className="flex items-center gap-3">
                      {activeRun.duration_ms != null && (
                        <span className="inline-flex items-center gap-1 text-xs text-zinc-400">
                          <Clock className="w-3.5 h-3.5" />
                          {activeRun.duration_ms} ms
                        </span>
                      )}
                      <StatusBadge value={activeRun.status} />
                    </div>
                  ) : null}
                </div>

                {running ? (
                  <div className="p-8 text-center text-xs text-zinc-400 flex flex-col items-center gap-2">
                    <Loader2 className="w-6 h-6 animate-spin text-indigo-400" />
                    Running headless Chromium via{" "}
                    <code>npx playwright test --reporter=json</code>...
                  </div>
                ) : activeRun ? (
                  <div className="p-4 space-y-4">
                    {activeRun.error_message && (
                      <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300 font-mono">
                        {activeRun.error_message}
                      </div>
                    )}

                    {(activeRun.stdout || activeRun.stderr) && (
                      <pre className="p-3.5 rounded-lg bg-zinc-950 border border-zinc-800 text-xs font-mono text-zinc-300 whitespace-pre-wrap max-h-72 overflow-y-auto">
                        {activeRun.stdout || ""}
                        {activeRun.stderr ? `\n--- STDERR ---\n${activeRun.stderr}` : ""}
                      </pre>
                    )}

                    {activeRun.screenshots && activeRun.screenshots.length > 0 && (
                      <div className="space-y-2">
                        <div className="flex items-center gap-1.5 text-xs font-semibold text-zinc-300">
                          <ImageIcon className="w-4 h-4 text-rose-400" />
                          Failure Screenshots ({activeRun.screenshots.length})
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                          {activeRun.screenshots.map((shot, idx) => {
                            const src = renderScreenshotSrc(shot);
                            if (!src) return null;
                            return (
                              <div
                                key={idx}
                                className="rounded-lg border border-zinc-800 bg-zinc-950 overflow-hidden"
                              >
                                {/* eslint-disable-next-line @next/next/no-img-element */}
                                <img
                                  src={src}
                                  alt={`Failure screenshot ${idx + 1}`}
                                  className="w-full h-auto object-contain"
                                />
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="p-8 text-center text-xs text-zinc-500">
                    Click &quot;Run on Server&quot; to execute this Playwright script and inspect live logs & failure screenshots.
                  </div>
                )}
              </div>
            </>
          ) : (
            <div className="rounded-xl border border-dashed border-zinc-800 p-12 text-center text-sm text-zinc-500">
              Select a Playwright script from the left panel to view, edit, download, or run it.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
