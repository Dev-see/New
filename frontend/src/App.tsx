import { useEffect, useMemo, useRef, useState } from "react";
import { getProviders, getTools, runAgent } from "./api";
import { Transcript } from "./components/Transcript";
import { SettingsPanel } from "./components/SettingsPanel";
import { MODELS_BY_PROVIDER, PROVIDER_ACCENT, PROVIDER_LABELS } from "./models";
import type { ChatTurn, ProviderInfo, ToolSpec } from "./types";

function useProviders() {
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [tools, setTools] = useState<ToolSpec[]>([]);
  const refresh = async () => {
    try {
      setProviders(await getProviders());
      setTools(await getTools());
    } catch {
      /* backend not up yet */
    }
  };
  useEffect(() => {
    void refresh();
  }, []);
  return { providers, tools, refresh };
}

export default function App() {
  const { providers, tools, refresh } = useProviders();
  const [model, setModel] = useState("gpt-4o");
  const [input, setInput] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [busy, setBusy] = useState(false);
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
      const res = await runAgent(model, messages);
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

  const activeProvider = model.toLowerCase().startsWith("claude")
    ? "anthropic"
    : model.toLowerCase().startsWith("gemini")
      ? "gemini"
      : "openai";

  return (
    <div className="h-full flex text-slate-200 font-sans">
      <SettingsPanel providers={providers} tools={tools} onSaved={refresh} />

      <main className="flex-1 flex flex-col min-w-0">
        <header className="px-6 py-3 border-b border-slate-800 flex items-center gap-3 bg-[#0e1117]">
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
          <span
            className="text-xs px-2 py-0.5 rounded-full"
            style={{
              background: `${PROVIDER_ACCENT[activeProvider]}22`,
              color: PROVIDER_ACCENT[activeProvider],
            }}
          >
            via {PROVIDER_LABELS[activeProvider]}
          </span>
        </header>

        <div ref={scrollRef} className="flex-1 overflow-y-auto px-6 py-6 space-y-5">
          {turns.length === 0 && (
            <div className="h-full flex flex-col items-center justify-center text-center text-slate-600">
              <div className="text-4xl mb-3">🛠️</div>
              <p className="text-slate-400 font-medium">Start an agent session</p>
              <p className="text-sm mt-1 max-w-md">
                Ask it to run a command, create a file, or run tests. The same tools work whether
                you pick GPT, Claude, or Gemini.
              </p>
            </div>
          )}

          {turns.map((turn) => (
            <div key={turn.id} className={turn.role === "user" ? "flex justify-end" : "flex justify-start"}>
              <div
                className={`max-w-2xl rounded-2xl px-4 py-3 ${
                  turn.role === "user"
                    ? "bg-slate-100 text-slate-900"
                    : turn.error
                      ? "bg-red-500/10 border border-red-500/30 text-red-300"
                      : "bg-[#12161f] border border-slate-800"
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
            </div>
          ))}

          {busy && (
            <div className="flex justify-start">
              <div className="bg-[#12161f] border border-slate-800 rounded-2xl px-4 py-3 text-slate-500 text-sm">
                <span className="inline-flex gap-1">
                  agent working
                  <span className="animate-pulse">…</span>
                </span>
              </div>
            </div>
          )}
        </div>

        <div className="border-t border-slate-800 px-6 py-4 bg-[#0e1117]">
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
            <button
              onClick={() => void send()}
              disabled={busy || !input.trim()}
              className="px-5 py-3 rounded-xl bg-slate-100 text-slate-900 font-medium text-sm hover:bg-white disabled:opacity-40 disabled:cursor-not-allowed transition"
            >
              Send
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}
