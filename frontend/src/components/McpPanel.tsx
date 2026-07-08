import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { addMcpServer, removeMcpServer } from "../api";
import type { McpServerInfo } from "../types";

interface Props {
  servers: McpServerInfo[];
  onChanged: () => void;
}

export function McpPanel({ servers, onChanged }: Props) {
  const [name, setName] = useState("");
  const [command, setCommand] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function connect() {
    const n = name.trim();
    const parts = command.trim().split(/\s+/).filter(Boolean);
    if (!n || parts.length === 0 || busy) return;
    setBusy(true);
    setError(null);
    try {
      await addMcpServer(n, parts[0], parts.slice(1));
      setName("");
      setCommand("");
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  async function disconnect(serverName: string) {
    try {
      await removeMcpServer(serverName);
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  return (
    <div>
      <h2 className="text-slate-300 text-xs font-semibold uppercase tracking-wider mb-2">
        MCP servers
      </h2>
      <div className="space-y-2 mb-3">
        <AnimatePresence>
          {servers.map((s) => (
            <motion.div
              key={s.name}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95 }}
              className="rounded-lg border border-sky-500/20 bg-sky-500/5 px-3 py-2.5"
            >
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2">
                  <motion.span
                    animate={{ opacity: s.alive ? [1, 0.4, 1] : 0.4 }}
                    transition={{ repeat: s.alive ? Infinity : 0, duration: 2 }}
                    className={`inline-block w-2 h-2 rounded-full ${
                      s.alive ? "bg-emerald-400" : "bg-red-400"
                    }`}
                  />
                  <code className="text-xs text-sky-300 font-mono font-semibold">{s.name}</code>
                </span>
                <button
                  onClick={() => void disconnect(s.name)}
                  className="text-[10px] text-slate-500 hover:text-red-400 transition"
                >
                  disconnect
                </button>
              </div>
              <p className="text-[10px] text-slate-600 font-mono mt-1 truncate">
                {s.command} {s.args.join(" ")}
              </p>
              {s.tools.length > 0 && (
                <div className="flex flex-wrap gap-1 mt-1.5">
                  {s.tools.map((t) => (
                    <span
                      key={t}
                      className="text-[10px] px-1.5 py-0.5 rounded bg-sky-500/10 text-sky-400 font-mono"
                    >
                      {t}
                    </span>
                  ))}
                </div>
              )}
            </motion.div>
          ))}
        </AnimatePresence>
        {servers.length === 0 && (
          <p className="text-[11px] text-slate-600">
            No MCP servers connected. Add one below to bridge its tools into the agent.
          </p>
        )}
      </div>
      <div className="space-y-2">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="server name (e.g. filesystem)"
          className="w-full bg-[#0b0d12] border border-slate-700 rounded-md px-2.5 py-1.5 text-sm text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-slate-500"
        />
        <input
          value={command}
          onChange={(e) => setCommand(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && void connect()}
          placeholder="command (e.g. npx -y @modelcontextprotocol/server-filesystem /tmp)"
          className="w-full bg-[#0b0d12] border border-slate-700 rounded-md px-2.5 py-1.5 text-sm text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-slate-500"
        />
        <motion.button
          whileTap={{ scale: 0.97 }}
          onClick={() => void connect()}
          disabled={busy || !name.trim() || !command.trim()}
          className="w-full px-3 py-1.5 rounded-md text-sm font-medium bg-sky-500/20 text-sky-300 border border-sky-500/30 hover:bg-sky-500/30 disabled:opacity-40 disabled:cursor-not-allowed transition"
        >
          {busy ? "connecting…" : "Connect server"}
        </motion.button>
      </div>
      {error && <p className="text-red-400 text-xs mt-2">{error}</p>}
    </div>
  );
}
