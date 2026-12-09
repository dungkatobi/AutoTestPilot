"use client";

import React from "react";

const COLOR_MAP: Record<string, string> = {
  // Statuses
  passed: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
  ready: "bg-sky-500/15 text-sky-400 border-sky-500/30",
  running: "bg-indigo-500/15 text-indigo-400 border-indigo-500/30 animate-pulse",
  queued: "bg-zinc-500/15 text-zinc-300 border-zinc-500/30",
  draft: "bg-zinc-500/15 text-zinc-400 border-zinc-600/40",
  failed: "bg-rose-500/15 text-rose-400 border-rose-500/30",
  error: "bg-rose-500/15 text-rose-400 border-rose-500/30",
  timeout: "bg-amber-500/15 text-amber-400 border-amber-500/30",
  blocked: "bg-amber-500/15 text-amber-400 border-amber-500/30",
  deprecated: "bg-zinc-700/30 text-zinc-500 border-zinc-700/50",

  // Priorities
  critical: "bg-rose-500/15 text-rose-400 border-rose-500/30",
  high: "bg-orange-500/15 text-orange-400 border-orange-500/30",
  medium: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  low: "bg-zinc-500/15 text-zinc-400 border-zinc-600/40",

  // Types
  ui: "bg-violet-500/15 text-violet-300 border-violet-500/30",
  api: "bg-cyan-500/15 text-cyan-300 border-cyan-500/30",
  e2e: "bg-indigo-500/15 text-indigo-300 border-indigo-500/30",
  functional: "bg-blue-500/15 text-blue-300 border-blue-500/30",
  negative: "bg-pink-500/15 text-pink-300 border-pink-500/30",
  security: "bg-red-500/15 text-red-300 border-red-500/30",
};

export function StatusBadge({
  value,
  className = "",
}: {
  value: string;
  className?: string;
}) {
  const key = (value || "").toLowerCase();
  const style =
    COLOR_MAP[key] || "bg-zinc-800 text-zinc-300 border-zinc-700";

  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium border uppercase tracking-wider ${style} ${className}`}
    >
      {value}
    </span>
  );
}
