import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { setProviderKey } from "../api";
import { PROVIDER_ACCENT, PROVIDER_LABELS } from "../models";
import { SubagentsPanel } from "./SubagentsPanel";
import { McpPanel } from "./McpPanel";
import type { McpServerInfo, ProviderInfo, SubagentInfo, ToolSpec } from "../types";

interface Props {
  providers: ProviderInfo[];
  tools: ToolSpec[];
  subagents: SubagentInfo[];
  mcpServers: McpServerInfo[];
  onSaved: () => void;
}

type Tab = "providers" | "subagents" | "mcp" | "tools";

const TABS: { id: Tab; label: string }[] = [
  { id: "providers", label: "Providers" },
  { id: "subagents", label: "Subagents" },
  { id: "mcp", label: "MCP" },
  { id: "tools", label: "Tools" },
];

export function SettingsPanel({ providers, tools, subagents, mcpServers, onSaved }: Props) {
  const [tab, setTab] = useState<Tab>("providers");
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
    <aside className="w-80 shrink-0 border-r border-slate-800 bg-[#0e1117]/80 backdrop-blur flex flex-col">
      <div className="px-5 py-4 border-b border-slate-800">
        <motion.h1
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          className="font-semibold text-lg tracking-tight bg-gradient-to-r from-sky-300 via-violet-300 to-emerald-300 bg-clip-text text-transparent"
        >
          AI Gateway
        </motion.h1>
        <p className="text-slate-500 text-xs mt-0.5">
          One agent, any model — with subagents, MCP tools &amp; a CLI.
        </p>
      </div>

      <div className="px-3 pt-3">
        <div className="flex gap-1 rounded-lg bg-[#12161f] p-1 border border-slate-800">
          {TABS.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={`relative flex-1 text-xs py-1.5 rounded-md transition ${
                tab === t.id ? "text-slate-100" : "text-slate-500 hover:text-slate-300"
              }`}
            >
              {tab === t.id && (
                <motion.span
                  layoutId="tab-pill"
                  className="absolute inset-0 rounded-md bg-slate-700/50"
                  transition={{ type: "spring", stiffness: 400, damping: 30 }}
                />
              )}
              <span className="relative">{t.label}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="px-5 py-4 overflow-y-auto flex-1">
        <AnimatePresence mode="wait">
          <motion.div
            key={tab}
            initial={{ opacity: 0, x: 10 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -10 }}
            transition={{ duration: 0.15 }}
          >
            {tab === "providers" && (
              <div>
                <h2 className="text-slate-300 text-xs font-semibold uppercase tracking-wider mb-2">
                  Provider keys
                </h2>
                <div className="space-y-3">
                  {providers.map((p) => (
                    <div
                      key={p.name}
                      className="rounded-lg border border-slate-800 bg-[#12161f] p-3"
                    >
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
                          onChange={(e) =>
                            setDrafts((d) => ({ ...d, [p.name]: e.target.value }))
                          }
                          onKeyDown={(e) => e.key === "Enter" && save(p.name)}
                          className="flex-1 min-w-0 bg-[#0b0d12] border border-slate-700 rounded-md px-2.5 py-1.5 text-sm text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-slate-500"
                        />
                        <motion.button
                          whileTap={{ scale: 0.95 }}
                          onClick={() => save(p.name)}
                          disabled={saving === p.name || !(drafts[p.name] ?? "").trim()}
                          className="px-3 py-1.5 rounded-md text-sm font-medium bg-slate-100 text-slate-900 hover:bg-white disabled:opacity-40 disabled:cursor-not-allowed transition"
                        >
                          {saving === p.name ? "…" : "Save"}
                        </motion.button>
                      </div>
                    </div>
                  ))}
                </div>
                {error && <p className="text-red-400 text-xs mt-2">{error}</p>}
              </div>
            )}

            {tab === "subagents" && <SubagentsPanel subagents={subagents} />}

            {tab === "mcp" && <McpPanel servers={mcpServers} onChanged={onSaved} />}

            {tab === "tools" && (
              <div>
                <h2 className="text-slate-300 text-xs font-semibold uppercase tracking-wider mb-2">
                  Agent tools
                </h2>
                <ul className="space-y-1.5">
                  {tools.map((t) => (
                    <li
                      key={t.name}
                      className="rounded-md bg-[#12161f] border border-slate-800 px-3 py-2"
                    >
                      <code className="text-xs text-sky-300 font-mono">{t.name}</code>
                      <p className="text-[11px] text-slate-500 mt-0.5 leading-snug">
                        {t.description}
                      </p>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </motion.div>
        </AnimatePresence>
      </div>

      <div className="px-5 py-3 border-t border-slate-800 text-[10px] text-slate-600">
        Keys are held in the gateway process only and never sent to the browser.
      </div>
    </aside>
  );
}
