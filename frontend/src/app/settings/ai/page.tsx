"use client";

import React, { useEffect, useState } from "react";
import {
  Check,
  Cpu,
  KeyRound,
  Plus,
  Shield,
  Star,
  Trash2,
} from "lucide-react";
import { apiClient } from "@/lib/api-client";
import type { AIProviderConfig, AIProviderType } from "@/lib/types";

const DEFAULT_MODELS: Record<AIProviderType, string> = {
  gemini: "gemini-3.5-flash-lite",
  openai: "gpt-4o-mini",
  custom: "deepseek-chat",
};

export default function AISettingsPage() {
  const [configs, setConfigs] = useState<AIProviderConfig[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [provider, setProvider] = useState<AIProviderType>("gemini");
  const [modelName, setModelName] = useState(DEFAULT_MODELS.gemini);
  const [baseUrl, setBaseUrl] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [isDefault, setIsDefault] = useState(true);

  const fetchConfigs = async () => {
    setLoading(true);
    try {
      const list = await apiClient.listAIConfigs();
      setConfigs(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load AI configs");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchConfigs();
  }, []);

  const handleProviderChange = (next: AIProviderType) => {
    setProvider(next);
    setModelName(DEFAULT_MODELS[next]);
    if (next !== "custom") {
      setBaseUrl("");
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setSaving(true);
    try {
      await apiClient.createAIConfig({
        provider,
        model_name: modelName.trim(),
        base_url: baseUrl.trim() || null,
        api_key: apiKey.trim(),
        is_default: isDefault,
      });
      setApiKey("");
      setSuccess("Provider configuration encrypted and saved.");
      await fetchConfigs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save provider");
    } finally {
      setSaving(false);
    }
  };

  const handleSetDefault = async (id: string) => {
    setError(null);
    try {
      await apiClient.updateAIConfig(id, { is_default: true });
      await fetchConfigs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update default");
    }
  };

  const handleDelete = async (id: string) => {
    setError(null);
    try {
      await apiClient.deleteAIConfig(id);
      await fetchConfigs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete config");
    }
  };

  return (
    <div className="space-y-8 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-zinc-100">
          AI Providers & BYOK Settings
        </h1>
        <p className="text-sm text-zinc-400 mt-1">
          Configure Bring-Your-Own-Key credentials for Gemini, OpenAI, or any OpenAI-compatible endpoint. Keys are Fernet-encrypted at rest.
        </p>
      </div>

      {error && (
        <div className="p-3.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">
          {error}
        </div>
      )}

      {success && (
        <div className="p-3.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-300 flex items-center gap-2">
          <Check className="w-4 h-4" />
          {success}
        </div>
      )}

      {/* Add Provider Form */}
      <form
        onSubmit={handleCreate}
        className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-6 space-y-5"
      >
        <div className="flex items-center gap-2 text-sm font-semibold text-zinc-200">
          <Plus className="w-4 h-4 text-indigo-400" />
          Add AI Provider Key
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {(["gemini", "openai", "custom"] as AIProviderType[]).map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => handleProviderChange(p)}
              className={`p-3 rounded-lg border text-left transition-colors cursor-pointer ${
                provider === p
                  ? "border-indigo-500 bg-indigo-600/15 text-zinc-100"
                  : "border-zinc-800 bg-zinc-950 text-zinc-400 hover:border-zinc-700"
              }`}
            >
              <div className="text-sm font-semibold capitalize">{p}</div>
              <div className="text-[11px] text-zinc-400 mt-0.5">
                {p === "gemini"
                  ? "Google Gemini API"
                  : p === "openai"
                  ? "Official OpenAI API"
                  : "Custom OpenAI-compatible"}
              </div>
            </button>
          ))}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <label className="block text-xs font-medium text-zinc-300">
              Model Name
            </label>
            <input
              type="text"
              required
              value={modelName}
              onChange={(e) => setModelName(e.target.value)}
              placeholder="gemini-3.5-flash-lite"
              className="w-full px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-sm text-zinc-100 focus:outline-none focus:border-indigo-500"
            />
          </div>

          <div className="space-y-1.5">
            <label className="block text-xs font-medium text-zinc-300">
              API Key (Encrypted at Rest)
            </label>
            <div className="relative">
              <KeyRound className="w-4 h-4 text-zinc-500 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="password"
                required
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="sk-... or AIza..."
                className="w-full pl-9 pr-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-sm text-zinc-100 focus:outline-none focus:border-indigo-500"
              />
            </div>
          </div>
        </div>

        {provider === "custom" && (
          <div className="space-y-1.5">
            <label className="block text-xs font-medium text-zinc-300">
              Custom Base URL (OpenAI-compatible)
            </label>
            <input
              type="url"
              required
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder="https://api.deepseek.com/v1"
              className="w-full px-3 py-2 rounded-lg bg-zinc-950 border border-zinc-800 text-sm text-zinc-100 focus:outline-none focus:border-indigo-500"
            />
          </div>
        )}

        <div className="flex items-center justify-between pt-2">
          <label className="inline-flex items-center gap-2 text-xs text-zinc-300 cursor-pointer">
            <input
              type="checkbox"
              checked={isDefault}
              onChange={(e) => setIsDefault(e.target.checked)}
              className="rounded border-zinc-700 bg-zinc-950 text-indigo-600 focus:ring-indigo-500"
            />
            Set as default provider for AI generation
          </label>

          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-sm font-medium transition-colors cursor-pointer"
          >
            <Shield className="w-4 h-4" />
            {saving ? "Encrypting & Saving..." : "Save Provider"}
          </button>
        </div>
      </form>

      {/* Saved Configs */}
      <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 overflow-hidden">
        <div className="px-5 py-4 border-b border-zinc-800 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-zinc-200">
            Configured Providers
          </h2>
          <span className="text-xs text-zinc-500">{configs.length} saved</span>
        </div>

        {loading ? (
          <div className="p-6 text-sm text-zinc-500">Loading configurations...</div>
        ) : configs.length === 0 ? (
          <div className="p-8 text-center text-sm text-zinc-500">
            No AI providers configured yet. Add one above to enable AI test case and Playwright generation.
          </div>
        ) : (
          <div className="divide-y divide-zinc-800">
            {configs.map((cfg) => (
              <div
                key={cfg.id}
                className="p-4 sm:px-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
              >
                <div className="flex items-start gap-3">
                  <div className="w-9 h-9 rounded-lg bg-zinc-800 flex items-center justify-center text-indigo-400 shrink-0">
                    <Cpu className="w-4 h-4" />
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-semibold text-zinc-100 capitalize">
                        {cfg.provider}
                      </span>
                      <span className="text-xs font-mono text-zinc-400 bg-zinc-950 px-2 py-0.5 rounded border border-zinc-800">
                        {cfg.model_name}
                      </span>
                      {cfg.is_default && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">
                          <Star className="w-3 h-3 fill-indigo-400" />
                          Default
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-zinc-500 mt-1 flex flex-wrap items-center gap-3">
                      <span className="font-mono">{cfg.masked_api_key}</span>
                      {cfg.base_url && <span>Base URL: {cfg.base_url}</span>}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2 self-end sm:self-center">
                  {!cfg.is_default && (
                    <button
                      onClick={() => handleSetDefault(cfg.id)}
                      className="px-3 py-1.5 rounded-lg text-xs font-medium bg-zinc-800 hover:bg-zinc-700 text-zinc-200 transition-colors cursor-pointer"
                    >
                      Make Default
                    </button>
                  )}
                  <button
                    onClick={() => handleDelete(cfg.id)}
                    className="p-2 rounded-lg text-zinc-400 hover:text-rose-400 hover:bg-zinc-800 transition-colors cursor-pointer"
                    title="Delete provider"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
