"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  Check,
  Download,
  Edit3,
  Loader2,
  Play,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { apiClient } from "@/lib/api-client";
import type {
  Project,
  TestCase,
  TestCasePriority,
  TestCaseStep,
  TestCaseStatus,
  TestCaseType,
} from "@/lib/types";
import { StatusBadge } from "@/components/StatusBadge";

export default function ProjectTestCasesPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const projectId = params.id;

  const [project, setProject] = useState<Project | null>(null);
  const [cases, setCases] = useState<TestCase[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");

  // Selection for bulk export
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());

  // Inline editing
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editPriority, setEditPriority] = useState<TestCasePriority>("medium");
  const [editStatus, setEditStatus] = useState<TestCaseStatus>("draft");
  const [editExpected, setEditExpected] = useState("");

  // Create modal
  const [showCreate, setShowCreate] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newDescription, setNewDescription] = useState("");
  const [newPreconditions, setNewPreconditions] = useState("");
  const [newType, setNewType] = useState<TestCaseType>("ui");
  const [newPriority, setNewPriority] = useState<TestCasePriority>("medium");
  const [newStatus, setNewStatus] = useState<TestCaseStatus>("draft");
  const [newTags, setNewTags] = useState("");
  const [newSteps, setNewSteps] = useState<TestCaseStep[]>([
    { action: "", data: "", expected: "" },
  ]);
  const [newExpected, setNewExpected] = useState("");

  const [exporting, setExporting] = useState(false);
  const [generatingScriptFor, setGeneratingScriptFor] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [proj, list] = await Promise.all([
        apiClient.getProject(projectId),
        apiClient.listTestCases(projectId, {
          status: statusFilter || undefined,
          priority: priorityFilter || undefined,
          test_type: typeFilter || undefined,
        }),
      ]);
      setProject(proj);
      setCases(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load test cases");
    } finally {
      setLoading(false);
    }
  }, [projectId, statusFilter, priorityFilter, typeFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const filteredCases = cases.filter((tc) => {
    if (!search.trim()) return true;
    const q = search.toLowerCase();
    return (
      tc.title.toLowerCase().includes(q) ||
      (tc.case_key || "").toLowerCase().includes(q) ||
      (tc.description || "").toLowerCase().includes(q)
    );
  });

  const toggleSelect = (id: string) => {
    const next = new Set(selectedIds);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setSelectedIds(next);
  };

  const toggleSelectAll = () => {
    if (selectedIds.size === filteredCases.length) {
      setSelectedIds(new Set());
    } else {
      setSelectedIds(new Set(filteredCases.map((c) => c.id)));
    }
  };

  const startEdit = (tc: TestCase) => {
    setEditingId(tc.id);
    setEditTitle(tc.title);
    setEditPriority(tc.priority);
    setEditStatus(tc.status);
    setEditExpected(tc.expected_result || "");
  };

  const saveEdit = async (id: string) => {
    setError(null);
    try {
      const updated = await apiClient.updateTestCase(id, {
        title: editTitle,
        priority: editPriority,
        status: editStatus,
        expected_result: editExpected || null,
      });
      setCases((prev) => prev.map((c) => (c.id === id ? updated : c)));
      setEditingId(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update test case");
    }
  };

  const quickStatusUpdate = async (id: string, status: TestCaseStatus) => {
    try {
      const updated = await apiClient.updateTestCase(id, { status });
      setCases((prev) => prev.map((c) => (c.id === id ? updated : c)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update status");
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await apiClient.deleteTestCase(id);
      setCases((prev) => prev.filter((c) => c.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete test case");
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const created = await apiClient.createTestCase({
        project_id: projectId,
        title: newTitle.trim(),
        description: newDescription.trim(),
        preconditions: newPreconditions.trim() || null,
        test_type: newType,
        priority: newPriority,
        status: newStatus,
        tags: newTags.split(",").map((tag) => tag.trim()).filter(Boolean),
        steps: newSteps.map((step, index) => ({
          step_number: index + 1,
          action: step.action.trim(),
          data: step.data?.trim() || "",
          expected: step.expected?.trim() || "",
        })),
        expected_result: newExpected.trim(),
      });
      setCases((prev) => [created, ...prev]);
      setShowCreate(false);
      setNewTitle("");
      setNewDescription("");
      setNewPreconditions("");
      setNewType("ui");
      setNewPriority("medium");
      setNewStatus("draft");
      setNewTags("");
      setNewSteps([{ action: "", data: "", expected: "" }]);
      setNewExpected("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create test case");
    }
  };

  const handleExportExcel = async () => {
    setExporting(true);
    setError(null);
    try {
      const blob = await apiClient.exportTestCasesExcel(
        projectId,
        Array.from(selectedIds)
      );
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${project?.name || "test-cases"}-export.xlsx`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Excel export failed");
    } finally {
      setExporting(false);
    }
  };

  const handleGeneratePlaywright = async (tcId: string) => {
    setGeneratingScriptFor(tcId);
    setError(null);
    try {
      await apiClient.generateAutomationScript({
        project_id: projectId,
        test_case_id: tcId,
      });
      router.push(`/projects/${projectId}/automation`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Playwright generation failed");
    } finally {
      setGeneratingScriptFor(null);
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
            Test Cases
          </h1>
          <p className="text-sm text-zinc-400 mt-1">
            Filter, edit inline, export to Excel (.xlsx), or generate Playwright TypeScript scripts.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={handleExportExcel}
            disabled={exporting || cases.length === 0}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-zinc-900 border border-zinc-800 hover:bg-zinc-800 disabled:opacity-50 text-xs font-medium text-zinc-200 cursor-pointer"
          >
            {exporting ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Download className="w-3.5 h-3.5 text-emerald-400" />
            )}
            Export .xlsx {selectedIds.size > 0 ? `(${selectedIds.size})` : "(All)"}
          </button>

          <button
            onClick={() => setShowCreate(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
            New Case
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">
          {error}
        </div>
      )}

      {showCreate && (
        <form
          onSubmit={handleCreate}
          className="rounded-xl border border-indigo-500/30 bg-zinc-900/80 p-5 space-y-4"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-zinc-100">
              Add Manual Test Case
            </h2>
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="text-zinc-400 hover:text-zinc-200 cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <input
              type="text"
              required
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="Test case title *"
              aria-label="Test case title"
              className="px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-sm text-zinc-100"
            />
            <select
              value={newType}
              onChange={(e) => setNewType(e.target.value as TestCaseType)}
              className="px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-sm text-zinc-200"
            >
              <option value="ui">UI</option>
              <option value="api">API</option>
              <option value="e2e">E2E</option>
              <option value="functional">Functional</option>
              <option value="negative">Negative</option>
              <option value="security">Security</option>
            </select>
            <select
              value={newPriority}
              onChange={(e) => setNewPriority(e.target.value as TestCasePriority)}
              className="px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-sm text-zinc-200"
            >
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
            <select
              value={newStatus}
              onChange={(e) => setNewStatus(e.target.value as TestCaseStatus)}
              aria-label="Test case status"
              className="px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-sm text-zinc-200"
            >
              <option value="draft">Draft</option>
              <option value="ready">Ready</option>
              <option value="passed">Passed</option>
              <option value="failed">Failed</option>
              <option value="blocked">Blocked</option>
              <option value="deprecated">Deprecated</option>
            </select>
          </div>
          <textarea
            value={newDescription}
            onChange={(e) => setNewDescription(e.target.value)}
            placeholder="Description (optional)"
            aria-label="Test case description"
            rows={2}
            className="w-full px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-sm text-zinc-100"
          />
          <textarea
            value={newPreconditions}
            onChange={(e) => setNewPreconditions(e.target.value)}
            placeholder="Preconditions (optional)"
            aria-label="Test case preconditions"
            rows={2}
            className="w-full px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-sm text-zinc-100"
          />
          <input
            type="text"
            value={newTags}
            onChange={(e) => setNewTags(e.target.value)}
            placeholder="Tags, separated by commas (optional)"
            aria-label="Test case tags"
            className="w-full px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-sm text-zinc-100"
          />
          <input
            type="text"
            value={newExpected}
            onChange={(e) => setNewExpected(e.target.value)}
            placeholder="Overall expected result (optional)"
            aria-label="Overall expected result"
            className="w-full px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-sm text-zinc-100"
          />
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold text-zinc-200">Test Steps</h3>
              <button
                type="button"
                onClick={() =>
                  setNewSteps((steps) => [
                    ...steps,
                    { action: "", data: "", expected: "" },
                  ])
                }
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md bg-zinc-800 hover:bg-zinc-700 text-xs text-zinc-200 cursor-pointer"
              >
                <Plus className="w-3 h-3" />
                Add Step
              </button>
            </div>
            {newSteps.map((step, index) => (
              <div
                key={index}
                className="grid grid-cols-1 sm:grid-cols-[auto_1fr_1fr_1fr_auto] gap-2 items-start rounded-lg border border-zinc-800 bg-zinc-950/60 p-3"
              >
                <span className="pt-2 text-xs text-zinc-500">
                  {index + 1}.
                </span>
                <textarea
                  required
                  value={step.action}
                  onChange={(e) =>
                    setNewSteps((steps) =>
                      steps.map((item, itemIndex) =>
                        itemIndex === index
                          ? { ...item, action: e.target.value }
                          : item
                      )
                    )
                  }
                  placeholder="Action *"
                  aria-label={`Step ${index + 1} action`}
                  rows={2}
                  className="w-full px-2.5 py-2 rounded-md bg-zinc-900 border border-zinc-800 text-xs text-zinc-100"
                />
                <textarea
                  value={step.data || ""}
                  onChange={(e) =>
                    setNewSteps((steps) =>
                      steps.map((item, itemIndex) =>
                        itemIndex === index
                          ? { ...item, data: e.target.value }
                          : item
                      )
                    )
                  }
                  placeholder="Test data (optional)"
                  aria-label={`Step ${index + 1} test data`}
                  rows={2}
                  className="w-full px-2.5 py-2 rounded-md bg-zinc-900 border border-zinc-800 text-xs text-zinc-100"
                />
                <textarea
                  value={step.expected || ""}
                  onChange={(e) =>
                    setNewSteps((steps) =>
                      steps.map((item, itemIndex) =>
                        itemIndex === index
                          ? { ...item, expected: e.target.value }
                          : item
                      )
                    )
                  }
                  placeholder="Expected result (optional)"
                  aria-label={`Step ${index + 1} expected result`}
                  rows={2}
                  className="w-full px-2.5 py-2 rounded-md bg-zinc-900 border border-zinc-800 text-xs text-zinc-100"
                />
                <button
                  type="button"
                  disabled={newSteps.length === 1}
                  onClick={() =>
                    setNewSteps((steps) =>
                      steps.filter((_, itemIndex) => itemIndex !== index)
                    )
                  }
                  aria-label={`Remove step ${index + 1}`}
                  className="p-2 rounded-md text-zinc-400 hover:text-rose-400 hover:bg-zinc-800 disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs font-medium text-white cursor-pointer"
            >
              Create Test Case
            </button>
          </div>
        </form>
      )}

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-zinc-500 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search title, key, or description..."
            className="w-full pl-9 pr-3 py-2 rounded-lg bg-zinc-900 border border-zinc-800 text-sm text-zinc-100 placeholder:text-zinc-500 focus:outline-none focus:border-indigo-500"
          />
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 rounded-lg bg-zinc-900 border border-zinc-800 text-xs text-zinc-200"
        >
          <option value="">All Statuses</option>
          <option value="draft">Draft</option>
          <option value="ready">Ready</option>
          <option value="passed">Passed</option>
          <option value="failed">Failed</option>
          <option value="blocked">Blocked</option>
          <option value="deprecated">Deprecated</option>
        </select>

        <select
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
          className="px-3 py-2 rounded-lg bg-zinc-900 border border-zinc-800 text-xs text-zinc-200"
        >
          <option value="">All Priorities</option>
          <option value="critical">Critical</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>

        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="px-3 py-2 rounded-lg bg-zinc-900 border border-zinc-800 text-xs text-zinc-200"
        >
          <option value="">All Types</option>
          <option value="ui">UI</option>
          <option value="api">API</option>
          <option value="e2e">E2E</option>
          <option value="functional">Functional</option>
          <option value="negative">Negative</option>
          <option value="security">Security</option>
        </select>
      </div>

      {/* Table */}
      <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-sm text-zinc-500">
            Loading test cases...
          </div>
        ) : filteredCases.length === 0 ? (
          <div className="p-10 text-center text-sm text-zinc-500">
            No test cases found. Upload a requirement or API spec to generate test cases with AI.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-zinc-950/70 text-xs uppercase text-zinc-500 border-b border-zinc-800">
                <tr>
                  <th className="px-4 py-3 w-10">
                    <input
                      type="checkbox"
                      checked={
                        filteredCases.length > 0 &&
                        selectedIds.size === filteredCases.length
                      }
                      onChange={toggleSelectAll}
                      className="rounded border-zinc-700 bg-zinc-950"
                    />
                  </th>
                  <th className="px-4 py-3 font-medium">Title & Expected</th>
                  <th className="px-4 py-3 font-medium">Type</th>
                  <th className="px-4 py-3 font-medium">Priority</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/70">
                {filteredCases.map((tc) => {
                  const isEditing = editingId === tc.id;
                  return (
                    <tr key={tc.id} className="hover:bg-zinc-800/30 align-top">
                      <td className="px-4 py-3.5">
                        <input
                          type="checkbox"
                          checked={selectedIds.has(tc.id)}
                          onChange={() => toggleSelect(tc.id)}
                          className="rounded border-zinc-700 bg-zinc-950"
                        />
                      </td>
                      <td className="px-4 py-3.5 max-w-md">
                        {isEditing ? (
                          <div className="space-y-2">
                            <input
                              type="text"
                              value={editTitle}
                              onChange={(e) => setEditTitle(e.target.value)}
                              className="w-full px-2.5 py-1 rounded bg-zinc-950 border border-zinc-700 text-xs text-zinc-100"
                            />
                            <input
                              type="text"
                              value={editExpected}
                              onChange={(e) => setEditExpected(e.target.value)}
                              placeholder="Expected result"
                              className="w-full px-2.5 py-1 rounded bg-zinc-950 border border-zinc-700 text-xs text-zinc-300"
                            />
                          </div>
                        ) : (
                          <div>
                            <div className="font-medium text-zinc-100">
                              {tc.case_key && (
                                <span className="font-mono text-xs text-indigo-400 mr-2">
                                  {tc.case_key}
                                </span>
                              )}
                              {tc.title}
                            </div>
                            {tc.expected_result && (
                              <p className="text-xs text-zinc-400 mt-1 line-clamp-2">
                                Expected: {tc.expected_result}
                              </p>
                            )}
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3.5">
                        <StatusBadge value={tc.test_type} />
                      </td>
                      <td className="px-4 py-3.5">
                        {isEditing ? (
                          <select
                            value={editPriority}
                            onChange={(e) =>
                              setEditPriority(e.target.value as TestCasePriority)
                            }
                            className="px-2 py-1 rounded bg-zinc-950 border border-zinc-700 text-xs text-zinc-200"
                          >
                            <option value="critical">critical</option>
                            <option value="high">high</option>
                            <option value="medium">medium</option>
                            <option value="low">low</option>
                          </select>
                        ) : (
                          <StatusBadge value={tc.priority} />
                        )}
                      </td>
                      <td className="px-4 py-3.5">
                        <select
                          value={isEditing ? editStatus : tc.status}
                          onChange={(e) => {
                            const val = e.target.value as TestCaseStatus;
                            if (isEditing) setEditStatus(val);
                            else quickStatusUpdate(tc.id, val);
                          }}
                          className="px-2 py-1 rounded bg-zinc-950 border border-zinc-800 text-xs text-zinc-200"
                        >
                          <option value="draft">draft</option>
                          <option value="ready">ready</option>
                          <option value="passed">passed</option>
                          <option value="failed">failed</option>
                          <option value="blocked">blocked</option>
                          <option value="deprecated">deprecated</option>
                        </select>
                      </td>
                      <td className="px-4 py-3.5 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-1.5">
                          {isEditing ? (
                            <>
                              <button
                                onClick={() => saveEdit(tc.id)}
                                className="p-1.5 rounded bg-emerald-600/20 text-emerald-400 hover:bg-emerald-600/30 cursor-pointer"
                                title="Save"
                              >
                                <Check className="w-3.5 h-3.5" />
                              </button>
                              <button
                                onClick={() => setEditingId(null)}
                                className="p-1.5 rounded bg-zinc-800 text-zinc-400 hover:text-zinc-200 cursor-pointer"
                                title="Cancel"
                              >
                                <X className="w-3.5 h-3.5" />
                              </button>
                            </>
                          ) : (
                            <>
                              <button
                                onClick={() => handleGeneratePlaywright(tc.id)}
                                disabled={generatingScriptFor === tc.id}
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-violet-600/20 hover:bg-violet-600/30 border border-violet-500/30 text-violet-300 text-xs font-medium cursor-pointer"
                                title="Generate Playwright .spec.ts"
                              >
                                {generatingScriptFor === tc.id ? (
                                  <Loader2 className="w-3 h-3 animate-spin" />
                                ) : (
                                  <Play className="w-3 h-3" />
                                )}
                                Playwright
                              </button>
                              <button
                                onClick={() => startEdit(tc)}
                                className="p-1.5 rounded text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 cursor-pointer"
                                title="Edit inline"
                              >
                                <Edit3 className="w-3.5 h-3.5" />
                              </button>
                              <button
                                onClick={() => handleDelete(tc.id)}
                                className="p-1.5 rounded text-zinc-400 hover:text-rose-400 hover:bg-zinc-800 cursor-pointer"
                                title="Delete"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
