"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  FolderKanban,
  Play,
  Plus,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { apiClient } from "@/lib/api-client";
import type { Project, QAReport } from "@/lib/types";
import { StatusBadge } from "@/components/StatusBadge";

export default function DashboardPage() {
  const [report, setReport] = useState<QAReport | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async (projectId?: string) => {
    setLoading(true);
    setError(null);
    try {
      const [rep, projs] = await Promise.all([
        apiClient.getQAReport(projectId || undefined),
        apiClient.listProjects(),
      ]);
      setReport(rep);
      setProjects(projs);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to connect to TestPilot backend"
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData(selectedProjectId);
  }, [selectedProjectId]);

  const totalPriority = report
    ? Object.values(report.by_priority || {}).reduce((a, b) => a + b, 0)
    : 0;
  const totalStatus = report
    ? Object.values(report.by_status || {}).reduce((a, b) => a + b, 0)
    : 0;

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-zinc-100">
            QA Dashboard & Reports
          </h1>
          <p className="text-sm text-zinc-400 mt-1">
            Real-time overview of test coverage, priority breakdown, and Playwright executions.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <select
            value={selectedProjectId}
            onChange={(e) => setSelectedProjectId(e.target.value)}
            className="px-3 py-2 rounded-lg bg-zinc-900 border border-zinc-800 text-sm text-zinc-200 focus:outline-none focus:border-indigo-500"
          >
            <option value="">All Projects</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>

          <button
            onClick={() => loadData(selectedProjectId)}
            className="p-2 rounded-lg bg-zinc-900 border border-zinc-800 text-zinc-300 hover:text-zinc-100 hover:bg-zinc-800 transition-colors cursor-pointer"
            title="Refresh"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          </button>

          <Link
            href="/projects"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors"
          >
            <Plus className="w-4 h-4" />
            Projects
          </Link>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 flex items-start gap-3 text-sm text-amber-200">
          <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
          <div>
            <p className="font-medium text-amber-300">Backend Connection Notice</p>
            <p className="text-xs text-amber-200/80 mt-0.5">
              {error}. Ensure the FastAPI server is running on{" "}
              <code className="px-1 py-0.5 rounded bg-amber-950/60">
                {process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}
              </code>
              .
            </p>
          </div>
        </div>
      )}

      {/* Stats Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 space-y-2">
          <div className="flex items-center justify-between text-zinc-400">
            <span className="text-xs font-medium uppercase tracking-wider">
              Projects
            </span>
            <FolderKanban className="w-4 h-4 text-indigo-400" />
          </div>
          <p className="text-3xl font-bold text-zinc-100">
            {report?.total_projects ?? projects.length}
          </p>
          <p className="text-xs text-zinc-500">Active QA workspaces</p>
        </div>

        <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 space-y-2">
          <div className="flex items-center justify-between text-zinc-400">
            <span className="text-xs font-medium uppercase tracking-wider">
              Test Cases
            </span>
            <ShieldCheck className="w-4 h-4 text-sky-400" />
          </div>
          <p className="text-3xl font-bold text-zinc-100">
            {report?.total_test_cases ?? 0}
          </p>
          <p className="text-xs text-zinc-500">Generated & manual cases</p>
        </div>

        <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 space-y-2">
          <div className="flex items-center justify-between text-zinc-400">
            <span className="text-xs font-medium uppercase tracking-wider">
              Pass Rate
            </span>
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
          </div>
          <p className="text-3xl font-bold text-emerald-400">
            {report ? `${Math.round(report.pass_rate)}%` : "0%"}
          </p>
          <p className="text-xs text-zinc-500">Across Playwright runs</p>
        </div>

        <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 space-y-2">
          <div className="flex items-center justify-between text-zinc-400">
            <span className="text-xs font-medium uppercase tracking-wider">
              Recent Runs
            </span>
            <Activity className="w-4 h-4 text-violet-400" />
          </div>
          <p className="text-3xl font-bold text-zinc-100">
            {report?.recent_runs?.length ?? 0}
          </p>
          <p className="text-xs text-zinc-500">Latest server executions</p>
        </div>
      </div>

      {/* Breakdown Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Priority Breakdown */}
        <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 space-y-4">
          <h2 className="text-sm font-semibold text-zinc-200">
            Test Cases by Priority
          </h2>
          {totalPriority === 0 ? (
            <p className="text-xs text-zinc-500 py-6 text-center">
              No test cases recorded yet.
            </p>
          ) : (
            <div className="space-y-3">
              {["critical", "high", "medium", "low"].map((prio) => {
                const count = report?.by_priority?.[prio] ?? 0;
                const pct = totalPriority ? Math.round((count / totalPriority) * 100) : 0;
                const barColor =
                  prio === "critical"
                    ? "bg-rose-500"
                    : prio === "high"
                    ? "bg-orange-500"
                    : prio === "medium"
                    ? "bg-amber-400"
                    : "bg-zinc-500";
                return (
                  <div key={prio} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="capitalize text-zinc-300 font-medium">
                        {prio}
                      </span>
                      <span className="text-zinc-400">
                        {count} ({pct}%)
                      </span>
                    </div>
                    <div className="h-2 rounded-full bg-zinc-800 overflow-hidden">
                      <div
                        className={`h-full rounded-full ${barColor}`}
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Status Breakdown */}
        <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 space-y-4">
          <h2 className="text-sm font-semibold text-zinc-200">
            Test Cases by Status
          </h2>
          {totalStatus === 0 ? (
            <p className="text-xs text-zinc-500 py-6 text-center">
              No test cases recorded yet.
            </p>
          ) : (
            <div className="space-y-3">
              {["passed", "ready", "draft", "failed", "blocked", "deprecated"].map(
                (st) => {
                  const count = report?.by_status?.[st] ?? 0;
                  const pct = totalStatus ? Math.round((count / totalStatus) * 100) : 0;
                  const barColor =
                    st === "passed"
                      ? "bg-emerald-500"
                      : st === "ready"
                      ? "bg-sky-500"
                      : st === "failed"
                      ? "bg-rose-500"
                      : st === "blocked"
                      ? "bg-amber-500"
                      : "bg-zinc-600";
                  return (
                    <div key={st} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="capitalize text-zinc-300 font-medium">
                          {st}
                        </span>
                        <span className="text-zinc-400">
                          {count} ({pct}%)
                        </span>
                      </div>
                      <div className="h-2 rounded-full bg-zinc-800 overflow-hidden">
                        <div
                          className={`h-full rounded-full ${barColor}`}
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                }
              )}
            </div>
          )}
        </div>
      </div>

      {/* Recent Playwright Runs */}
      <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 overflow-hidden">
        <div className="px-5 py-4 border-b border-zinc-800 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Play className="w-4 h-4 text-indigo-400" />
            <h2 className="text-sm font-semibold text-zinc-200">
              Recent Playwright Runs
            </h2>
          </div>
          <span className="text-xs text-zinc-500">
            Last {report?.recent_runs?.length ?? 0} executions
          </span>
        </div>

        {!report?.recent_runs?.length ? (
          <div className="p-8 text-center text-sm text-zinc-500">
            No Playwright runs yet. Open a project&apos;s Automation tab to execute a{" "}
            <code className="text-zinc-300">.spec.ts</code> script on the server.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-zinc-950/60 text-xs uppercase text-zinc-500 border-b border-zinc-800">
                <tr>
                  <th className="px-5 py-3 font-medium">Run ID</th>
                  <th className="px-5 py-3 font-medium">Status</th>
                  <th className="px-5 py-3 font-medium">Duration</th>
                  <th className="px-5 py-3 font-medium">Created</th>
                  <th className="px-5 py-3 font-medium text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/70">
                {report.recent_runs.map((run) => (
                  <tr key={run.id} className="hover:bg-zinc-800/30">
                    <td className="px-5 py-3 font-mono text-xs text-zinc-300">
                      {run.id.slice(0, 8)}...
                    </td>
                    <td className="px-5 py-3">
                      <StatusBadge value={run.status} />
                    </td>
                    <td className="px-5 py-3 text-xs text-zinc-400">
                      <span className="inline-flex items-center gap-1">
                        <Clock className="w-3.5 h-3.5" />
                        {run.duration_ms != null ? `${run.duration_ms} ms` : "—"}
                      </span>
                    </td>
                    <td className="px-5 py-3 text-xs text-zinc-400">
                      {new Date(run.created_at).toLocaleString()}
                    </td>
                    <td className="px-5 py-3 text-right">
                      <Link
                        href={`/projects/${run.project_id}/automation`}
                        className="text-xs font-medium text-indigo-400 hover:text-indigo-300"
                      >
                        Inspect Logs →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
