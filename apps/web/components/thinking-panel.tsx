import type { StreamEvent } from "@/lib/types";

type Props = { events: StreamEvent[]; active: boolean; error: string | null };

export function ThinkingPanel({ events, active, error }: Props) {
  const terminal = events.at(-1)?.type === "analysis_completed";
  return <aside className="rounded-2xl border border-slate-800 bg-slate-950/75 p-5">
    <div className="flex items-center justify-between"><div><p className="text-xs font-semibold uppercase tracking-[0.18em] text-violet-300">{terminal ? "Analysis summary" : "Thinking"}</p><h2 className="mt-1 text-lg font-semibold text-white">{active ? "Working through the case" : terminal ? "Initial review finished" : "Ready for a case"}</h2></div>{active && <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-sky-400" />}</div>
    <div className="mt-6 space-y-4 border-l border-slate-800 pl-4">
      {events.length === 0 && <p className="text-sm leading-6 text-slate-500">Activity will appear here. The panel shares concise system status, never hidden reasoning.</p>}
      {events.filter((item) => item.type !== "missing_fact_identified" && item.type !== "legal_issue_identified").map((item, index) => <div key={`${item.type}-${index}`} className="relative"><span className={`absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full ${item.type === "error" ? "bg-rose-400" : index === events.length - 1 && active ? "bg-sky-400" : "bg-emerald-400"}`} /><p className="text-sm font-medium text-slate-200">{item.title}</p><p className="mt-1 text-xs leading-5 text-slate-500">{item.summary}</p></div>)}
    </div>
    {error && <p className="mt-5 rounded-lg border border-rose-900/60 bg-rose-950/30 p-3 text-sm text-rose-200">{error}</p>}
  </aside>;
}

