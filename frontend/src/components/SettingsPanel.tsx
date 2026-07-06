import { useState } from "react";
import { setProviderKey } from "../api";
import { PROVIDER_ACCENT, PROVIDER_LABELS } from "../models";
import type { ProviderInfo, ToolSpec } from "../types";

interface Props {
  providers: ProviderInfo[];
  tools: ToolSpec[];
  onSaved: () => void;
}

export function SettingsPanel({ providers, tools, onSaved }: Props) {
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function save(provider: string) {
    const key = (drafts[provider] ?? "").trim();
    if (!key) return;
    setSaving(provider);
    setError(null);
    try {
      await setProviderKey(provider, key);
      setDrafts((d) => ({ ...d, [provider]: "" }));
      onSaved();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(null);
    }
  }

  return (
    <aside className="w-80 shrink-0 border-r border-slate-800 bg-[#0e1117] flex flex-col">
      <div className="px-5 py-4 border-b border-slate-800">
        <h1 className="text-slate-100 font-semibold text-lg tracking-tight">AI Gateway</h1>
        <p className="text-slate-500 text-xs mt-0.5">
          One agent, any model. Terminal &amp; tools work on every provider.
        </p>
      </div>

      <div className="px-5 py-4 space-y-4 overflow-y-auto flex-1">
        <div>
          <h2 className="text-slate-300 text-xs font-semibold uppercase tracking-wider mb-2">
            Provider keys
          </h2>
          <div className="space-y-3">
            {providers.map((p) => (
              <div key={p.name} className="rounded-lg border border-slate-800 bg-[#12161f] p-3">
                <div className="flex items-center justify-between mb-2">
                  <span
                    className="text-sm font-medium flex items-center gap-2"
                    style={{ color: PROVIDER_ACCENT[p.name] ?? "#cbd5e1" }}
                  >
                    <span
                      className="inline-block w-2 h-2 rounded-full"
                      style={{ background: PROVIDER_ACCENT[p.name] ?? "#64748b" }}
                    />
                    {PROVIDER_LABELS[p.name] ?? p.name}
                  </span>
                  <span
                    className={`text-[10px] px-2 py-0.5 rounded-full ${
                      p.configured
                        ? "bg-emerald-500/15 text-emerald-400"
                        : "bg-slate-700/40 text-slate-400"
                    }`}
                  >
                    {p.configured ? "connected" : "not set"}
                  </span>
                </div>
                <div className="flex gap-2">
                  <input
                    type="password"
                    placeholder={p.configured ? "update key…" : "paste API key"}
                    value={drafts[p.name] ?? ""}
                    onChange={(e) => setDrafts((d) => ({ ...d, [p.name]: e.target.value }))}
                    onKeyDown={(e) => e.key === "Enter" && save(p.name)}
                    className="flex-1 min-w-0 bg-[#0b0d12] border border-slate-700 rounded-md px-2.5 py-1.5 text-sm text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-slate-500"
                  />
                  <button
                    onClick={() => save(p.name)}
                    disabled={saving === p.name || !(drafts[p.name] ?? "").trim()}
                    className="px-3 py-1.5 rounded-md text-sm font-medium bg-slate-100 text-slate-900 hover:bg-white disabled:opacity-40 disabled:cursor-not-allowed transition"
                  >
                    {saving === p.name ? "…" : "Save"}
                  </button>
                </div>
              </div>
            ))}
          </div>
          {error && <p className="text-red-400 text-xs mt-2">{error}</p>}
        </div>

        <div>
          <h2 className="text-slate-300 text-xs font-semibold uppercase tracking-wider mb-2">
            Agent tools
          </h2>
          <ul className="space-y-1.5">
            {tools.map((t) => (
              <li key={t.name} className="rounded-md bg-[#12161f] border border-slate-800 px-3 py-2">
                <code className="text-xs text-sky-300 font-mono">{t.name}</code>
                <p className="text-[11px] text-slate-500 mt-0.5 leading-snug">{t.description}</p>
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="px-5 py-3 border-t border-slate-800 text-[10px] text-slate-600">
        Keys are held in the gateway process only and never sent to the browser.
      </div>
    </aside>
  );
}
