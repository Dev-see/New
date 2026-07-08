import { useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { getMcpServers, getProviders, getSubagents, getTools, runAgent } from "./api";
import { Transcript } from "./components/Transcript";
import { SettingsPanel } from "./components/SettingsPanel";
import { MODELS_BY_PROVIDER, PROVIDER_ACCENT, PROVIDER_LABELS, providerForModel } from "./models";
import type { ChatTurn, McpServerInfo, ProviderInfo, SubagentInfo, ToolSpec } from "./types";

function useGateway() {
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [tools, setTools] = useState<ToolSpec[]>([]);
  const [subagents, setSubagents] = useState<SubagentInfo[]>([]);
  const [mcpServers, setMcpServers] = useState<McpServerInfo[]>([]);
  const refresh = async () => {
    try {
      const [p, t, s, m] = await Promise.all([
        getProviders(),
        getTools(),
        getSubagents(),
        getMcpServers(),
      ]);
      setProviders(p);
      setTools(t);
      setSubagents(s);
      setMcpServers(m);
    } catch {
      /* backend not up yet */
    }
  };
  useEffect(() => {
    void refresh();
  }, []);
  return { providers, tools, subagents, mcpServers, refresh };
}

function TypingIndicator() {
  return (
    <span className="inline-flex gap-1 items-center">
      {[0, 1, 2].map((i) => (
        <motion.span
          key={i}
          className="w-1.5 h-1.5 rounded-full bg-slate-500"
          animate={{ opacity: [0.3, 1, 0.3], y: [0, -3, 0] }}
          transition={{ repeat: Infinity, duration: 1, delay: i * 0.15 }}
        />
      ))}
    </span>
  );
}

export default function App() {
  const { providers, tools, subagents, mcpServers, refresh } = useGateway();
  const [model, setModel] = useState("gpt-4o");
  const [input, setInput] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [busy, setBusy] = useState(false);
  const [useSubagents, setUseSubagents] = useState(true);
  const scrollRef = useRef<HTMLDivElement>(null);

  const modelOptions = useMemo(() => {
    const configured = new Set(providers.filter((p) => p.configured).map((p) => p.name));
    return Object.entries(MODELS_BY_PROVIDER).map(([provider, models]) => ({
      provider,
      models,
      configured: configured.has(provider),
    }));
  }, [providers]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [turns, busy]);

  async function send() {
    const text = input.trim();
    if (!text || busy) return;
    setInput("");
    const userTurn: ChatTurn = { id: crypto.randomUUID(), role: "user", content: text };
    const history = [...turns, userTurn];
    setTurns(history);
    setBusy(true);

    const messages = history
      .filter((t) => t.role === "user" || t.content)
      .map((t) => ({ role: t.role, content: t.content }));

    try {
      const res = await runAgent(model, messages, 8, useSubagents);
      setTurns((prev) => [
        ...prev,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: res.final_message.content ?? "",
          provider: res.provider,
          model: res.model,
          transcript: res.transcript,
        },
      ]);
    } catch (e) {
      setTurns((prev) => [
        ...prev,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: e instanceof Error ? e.message : String(e),
          error: true,
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  const activeProvider = providerForModel(model);

  return (
    <div className="h-full flex text-slate-200 font-sans bg-gradient-to-br from-[#0b0d12] via-[#0e1117] to-[#101322]">
      <SettingsPanel
        providers={providers}
        tools={tools}
        subagents={subagents}
        mcpServers={mcpServers}
        onSaved={refresh}
      />

      <main className="flex-1 flex flex-col min-w-0">
        <header className="px-6 py-3 border-b border-slate-800 flex items-center gap-3 bg-[#0e1117]/80 backdrop-blur">
          <label className="text-xs text-slate-500">Model</label>
          <select
            value={model}
            onChange={(e) => setModel(e.target.value)}
            className="bg-[#12161f] border border-slate-700 rounded-md px-3 py-1.5 text-sm text-slate-200 focus:outline-none focus:border-slate-500"
          >
            {modelOptions.map((group) => (
              <optgroup key={group.provider} label={PROVIDER_LABELS[group.provider]}>
                {group.models.map((m) => (
                  <option key={m} value={m}>
                    {m}
                    {group.configured ? "" : "  (key not set)"}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
          <motion.span
            key={activeProvider}
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            className="text-xs px-2 py-0.5 rounded-full"
            style={{
              background: `${PROVIDER_ACCENT[activeProvider]}22`,
              color: PROVIDER_ACCENT[activeProvider],
            }}
          >
            via {PROVIDER_LABELS[activeProvider]}
          </motion.span>

          <div className="flex-1" />

          <button
            onClick={() => setUseSubagents((v) => !v)}
            className="flex items-center gap-2 text-xs text-slate-400 hover:text-slate-200 transition"
            title="When on, the agent can delegate focused tasks to specialist subagents."
          >
            <span
              className={`relative w-9 h-5 rounded-full transition-colors ${
                useSubagents ? "bg-violet-500/60" : "bg-slate-700"
              }`}
            >
              <motion.span
                className="absolute top-0.5 w-4 h-4 rounded-full bg-white"
                animate={{ left: useSubagents ? 18 : 2 }}
                transition={{ type: "spring", stiffness: 500, damping: 30 }}
              />
            </span>
            Subagents
          </button>
        </header>

        <div ref={scrollRef} className="flex-1 overflow-y-auto px-6 py-6 space-y-5">
          {turns.length === 0 && (
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              className="h-full flex flex-col items-center justify-center text-center text-slate-600"
            >
              <motion.div
                className="text-4xl mb-3"
                animate={{ y: [0, -6, 0] }}
                transition={{ repeat: Infinity, duration: 3, ease: "easeInOut" }}
              >
                🛠️
              </motion.div>
              <p className="text-slate-400 font-medium">Start an agent session</p>
              <p className="text-sm mt-1 max-w-md">
                Ask it to run a command, create a file, or run tests — and with subagents on, it
                can delegate research, coding, review, and testing to specialists. The same tools
                work whether you pick GPT, Claude, or Gemini.
              </p>
            </motion.div>
          )}

          <AnimatePresence initial={false}>
            {turns.map((turn) => (
              <motion.div
                key={turn.id}
                initial={{ opacity: 0, y: 14, scale: 0.98 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                transition={{ type: "spring", stiffness: 400, damping: 32 }}
                className={turn.role === "user" ? "flex justify-end" : "flex justify-start"}
              >
                <div
                  className={`max-w-2xl rounded-2xl px-4 py-3 ${
                    turn.role === "user"
                      ? "bg-slate-100 text-slate-900"
                      : turn.error
                        ? "bg-red-500/10 border border-red-500/30 text-red-300"
                        : "bg-[#12161f] border border-slate-800 shadow-lg shadow-black/20"
                  }`}
                >
                  {turn.role === "assistant" && turn.provider && (
                    <div
                      className="text-[10px] uppercase tracking-wider mb-1.5 font-semibold"
                      style={{ color: PROVIDER_ACCENT[turn.provider] ?? "#94a3b8" }}
                    >
                      {PROVIDER_LABELS[turn.provider] ?? turn.provider} · {turn.model}
                    </div>
                  )}
                  <div className="whitespace-pre-wrap text-sm leading-relaxed">{turn.content}</div>
                  {turn.transcript && <Transcript events={turn.transcript} />}
                </div>
              </motion.div>
            ))}
          </AnimatePresence>

          {busy && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="flex justify-start"
            >
              <div className="bg-[#12161f] border border-slate-800 rounded-2xl px-4 py-3 text-slate-500 text-sm flex items-center gap-2">
                agent working <TypingIndicator />
              </div>
            </motion.div>
          )}
        </div>

        <div className="border-t border-slate-800 px-6 py-4 bg-[#0e1117]/80 backdrop-blur">
          <div className="flex gap-3 items-end max-w-3xl mx-auto">
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void send();
                }
              }}
              rows={1}
              placeholder="Message the agent…  (Shift+Enter for newline)"
              className="flex-1 resize-none bg-[#12161f] border border-slate-700 rounded-xl px-4 py-3 text-sm text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-slate-500 max-h-40"
            />
            <motion.button
              whileTap={{ scale: 0.96 }}
              whileHover={{ scale: 1.02 }}
              onClick={() => void send()}
              disabled={busy || !input.trim()}
              className="px-5 py-3 rounded-xl bg-slate-100 text-slate-900 font-medium text-sm hover:bg-white disabled:opacity-40 disabled:cursor-not-allowed transition"
            >
              Send
            </motion.button>
          </div>
        </div>
      </main>
    </div>
  );
}
