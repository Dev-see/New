import { motion } from "framer-motion";
import type { SubagentInfo } from "../types";

const AGENT_ICONS: Record<string, string> = {
  researcher: "🔍",
  coder: "⌨️",
  reviewer: "🧐",
  tester: "🧪",
};

export function SubagentsPanel({ subagents }: { subagents: SubagentInfo[] }) {
  return (
    <div>
      <h2 className="text-slate-300 text-xs font-semibold uppercase tracking-wider mb-2">
        Subagents
      </h2>
      <div className="space-y-2">
        {subagents.map((s, i) => (
          <motion.div
            key={s.name}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.05 }}
            whileHover={{ scale: 1.02 }}
            className="rounded-lg border border-violet-500/20 bg-violet-500/5 px-3 py-2.5"
          >
            <div className="flex items-center gap-2">
              <span className="text-sm">{AGENT_ICONS[s.name] ?? "🤖"}</span>
              <code className="text-xs text-violet-300 font-mono font-semibold">{s.name}</code>
              {s.model && (
                <span className="text-[10px] text-slate-500 font-mono">{s.model}</span>
              )}
            </div>
            <p className="text-[11px] text-slate-500 mt-1 leading-snug">{s.description}</p>
          </motion.div>
        ))}
        {subagents.length === 0 && (
          <p className="text-[11px] text-slate-600">No subagents registered.</p>
        )}
      </div>
    </div>
  );
}
