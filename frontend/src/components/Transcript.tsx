import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import type { TranscriptEvent } from "../types";

function ToolEvent({ event }: { event: TranscriptEvent }) {
  if (event.type === "tool_call") {
    return (
      <div className="text-xs">
        <span className="text-amber-400 font-mono">▸ {event.name}</span>
        <pre className="mt-1 bg-[#0b0d12] rounded-md p-2 text-slate-300 overflow-x-auto font-mono text-[11px]">
          {JSON.stringify(event.arguments, null, 2)}
        </pre>
      </div>
    );
  }
  if (event.type === "tool_result") {
    return (
      <div className="text-xs">
        <span className="text-emerald-400 font-mono">◂ result</span>
        <pre className="mt-1 bg-[#0b0d12] rounded-md p-2 text-slate-400 overflow-x-auto font-mono text-[11px] whitespace-pre-wrap max-h-48">
          {event.content}
        </pre>
      </div>
    );
  }
  return null;
}

function DelegationCard({
  event,
}: {
  event: Extract<TranscriptEvent, { type: "delegation" }>;
}) {
  const [open, setOpen] = useState(false);
  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      className="rounded-lg border border-violet-500/30 bg-violet-500/5 p-2.5"
    >
      <button
        onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center gap-2 text-left"
      >
        <span className="text-[10px] uppercase tracking-wider font-semibold text-violet-400 bg-violet-500/15 px-2 py-0.5 rounded-full">
          subagent · {event.subagent}
        </span>
        <span className="text-xs text-slate-400 truncate flex-1">{event.task}</span>
        <motion.span
          animate={{ rotate: open ? 90 : 0 }}
          className="text-violet-400 text-xs shrink-0"
        >
          ▸
        </motion.span>
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="overflow-hidden"
          >
            <div className="mt-2 space-y-2 border-l-2 border-violet-500/30 pl-3">
              {event.transcript
                .filter((e) => e.type !== "message" && e.type !== "delegation")
                .map((e, i) => (
                  <ToolEvent key={i} event={e} />
                ))}
              {event.result && (
                <p className="text-xs text-slate-300 whitespace-pre-wrap">{event.result}</p>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

export function Transcript({ events }: { events: TranscriptEvent[] }) {
  const shown = events.filter((e) => e.type !== "message");
  if (shown.length === 0) return null;

  return (
    <div className="mt-3 space-y-2 border-l-2 border-slate-700 pl-3">
      {shown.map((e, i) =>
        e.type === "delegation" ? (
          <DelegationCard key={i} event={e} />
        ) : (
          <motion.div key={i} initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }}>
            <ToolEvent event={e} />
          </motion.div>
        ),
      )}
    </div>
  );
}
