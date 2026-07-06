import type { TranscriptEvent } from "../types";

export function Transcript({ events }: { events: TranscriptEvent[] }) {
  const toolEvents = events.filter((e) => e.type !== "message");
  if (toolEvents.length === 0) return null;

  return (
    <div className="mt-3 space-y-2 border-l-2 border-slate-700 pl-3">
      {toolEvents.map((e, i) => {
        if (e.type === "tool_call") {
          return (
            <div key={i} className="text-xs">
              <span className="text-amber-400 font-mono">▸ {e.name}</span>
              <pre className="mt-1 bg-[#0b0d12] rounded-md p-2 text-slate-300 overflow-x-auto font-mono text-[11px]">
                {JSON.stringify(e.arguments, null, 2)}
              </pre>
            </div>
          );
        }
        return (
          <div key={i} className="text-xs">
            <span className="text-emerald-400 font-mono">◂ result</span>
            <pre className="mt-1 bg-[#0b0d12] rounded-md p-2 text-slate-400 overflow-x-auto font-mono text-[11px] whitespace-pre-wrap max-h-48">
              {e.content}
            </pre>
          </div>
        );
      })}
    </div>
  );
}
