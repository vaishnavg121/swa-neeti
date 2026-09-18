"use client";

import { useRef, useEffect, useState, useCallback } from "react";
import type { StreamEvent } from "@/lib/types";

type Props = { events: StreamEvent[]; active: boolean; error: string | null };

function deduplicateEvents(events: StreamEvent[]): StreamEvent[] {
  const seen = new Map<string, { count: number; lastEvent: StreamEvent }>();
  const deduped: StreamEvent[] = [];

  for (const event of events) {
    if (event.type === "missing_fact_identified" || event.type === "legal_issue_identified") {
      continue;
    }

    const key = `${event.stage}:${event.type}`;
    const existing = seen.get(key);

    if (existing) {
      existing.count++;
      existing.lastEvent = event;
    } else {
      seen.set(key, { count: 1, lastEvent: event });
    }
  }

  for (const [, value] of seen) {
    const event = value.lastEvent;
    if (value.count > 1) {
      deduped.push({
        ...event,
        summary: `${event.summary} (${value.count} events)`,
        metadata: { ...event.metadata, _dedupedCount: value.count },
      });
    } else {
      deduped.push(event);
    }
  }

  return deduped.sort((a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime());
}

export function AnalysisProgressPanel({ events, active, error }: Props) {
  const historyRef = useRef<HTMLDivElement>(null);
  const [autoFollow, setAutoFollow] = useState(true);
  const [showNewEventsToast, setShowNewEventsToast] = useState(false);
  const lastEventCountRef = useRef(0);

  const isNearBottom = useCallback(() => {
    if (!historyRef.current) return true;
    const { scrollTop, scrollHeight, clientHeight } = historyRef.current;
    return scrollHeight - scrollTop - clientHeight < 100;
  }, []);

  useEffect(() => {
    if (autoFollow && historyRef.current && !showNewEventsToast) {
      historyRef.current.scrollTop = historyRef.current.scrollHeight;
    }
  }, [events.length, autoFollow, showNewEventsToast]);

  useEffect(() => {
    if (events.length > lastEventCountRef.current) {
      if (!isNearBottom()) {
        setShowNewEventsToast(true);
      }
      lastEventCountRef.current = events.length;
    }
  }, [events.length, isNearBottom]);

  const dedupedEvents = deduplicateEvents(events);
  const terminal = dedupedEvents.at(-1)?.type === "analysis_completed";

  return (
    <aside className="rounded-lg border border-slate-800 bg-slate-950/75 p-5 flex flex-col h-full max-h-[240px] md:max-h-[300px] lg:max-h-[340px]">
      <div className="flex items-center justify-between flex-shrink-0">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-violet-300">
            {terminal ? "Analysis summary" : "Analysis Progress"}
          </p>
          <h2 className="mt-1 text-lg font-semibold text-white">
            {active ? "Working through the case" : terminal ? "Initial review finished" : "Ready for a case"}
          </h2>
        </div>
        <div className="flex items-center gap-2">
          {active && <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-sky-400" />}
          <button
            onClick={() => setAutoFollow(!autoFollow)}
            className={`p-1.5 rounded-base transition ${autoFollow ? "bg-sky-900/30 text-sky-300" : "hover:bg-slate-800 text-slate-500"}`}
            aria-label={autoFollow ? "Disable auto-follow" : "Enable auto-follow"}
            aria-pressed={autoFollow}
            title={autoFollow ? "Auto-follow enabled" : "Auto-follow disabled"}
          >
            <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M18 15l-6 6-6-6" />
              <path d="M18 9l-6-6-6 6" />
            </svg>
          </button>
        </div>
      </div>

      {showNewEventsToast && (
        <div className="mx-0 mt-2 mb-2 px-3 py-2 rounded-base bg-sky-900/30 border border-sky-900/30 flex items-center justify-between animate-slide-up">
          <span className="text-xs font-medium text-sky-300">New activity</span>
          <button
            onClick={() => {
              setShowNewEventsToast(false);
              setAutoFollow(true);
              setTimeout(() => historyRef.current?.scrollTo({ top: historyRef.current.scrollHeight, behavior: "smooth" }), 0);
            }}
            className="text-xs font-medium text-sky-300 hover:underline"
          >
            Jump to latest
          </button>
        </div>
      )}

      <div
        ref={historyRef}
        className="overflow-y-auto scrollbar-thin flex-1 min-h-0"
        role="log"
        aria-live="polite"
        aria-label="Analysis Progress activity history"
      >
        <div className="space-y-4 border-l border-slate-800 pl-4">
          {dedupedEvents.length === 0 && (
            <p className="text-sm leading-6 text-slate-500">Activity will appear here. The panel shares concise system status, never hidden reasoning.</p>
          )}
          {dedupedEvents.map((item, index) => (
            <div key={`${item.type}-${index}`} className="relative">
              <span className={`absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full ${item.type === "error" ? "bg-rose-400" : index === dedupedEvents.length - 1 && active ? "bg-sky-400" : "bg-emerald-400"}`} />
              <p className="text-sm font-medium text-slate-200">{item.title}</p>
              <p className="mt-1 text-xs leading-5 text-slate-500">{item.summary}</p>
              {item.metadata?._dedupedCount && item.metadata._dedupedCount > 1 && (
                <p className="mt-1 text-[10px] text-slate-500">Compacted from {item.metadata._dedupedCount} similar events</p>
              )}
            </div>
          ))}
        </div>

        {dedupedEvents.some((e) => e.type === "analysis_completed") && (
          <div className="mt-6 pt-4 border-t border-slate-800">
            <div className="rounded-lg bg-emerald-900/20 border border-emerald-900/30 p-3 flex items-center gap-3">
              <svg className="h-5 w-5 text-emerald-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
                <polyline points="22 4 12 14.01 9 11.01" />
              </svg>
              <div>
                <p className="text-sm font-medium text-emerald-300">Analysis complete</p>
                <p className="text-xs text-emerald-400/80">All research stages finished. The case is ready for review.</p>
              </div>
            </div>
          </div>
        )}

        {dedupedEvents.some((e) => e.type === "error") && (
          <div className="mt-4 pt-4 border-t border-slate-800">
            {dedupedEvents.filter((e) => e.type === "error").map((event, i) => (
              <div key={i} className="rounded-lg bg-rose-900/20 border border-rose-900/30 p-3">
                <div className="flex items-center gap-2 mb-1">
                  <svg className="h-4 w-4 text-rose-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <circle cx="12" cy="12" r="10" />
                    <line x1="15" y1="9" x2="9" y2="15" />
                    <line x1="9" y1="9" x2="15" y2="15" />
                  </svg>
                  <span className="text-sm font-medium text-rose-300">Error encountered</span>
                </div>
                <p className="text-sm text-rose-200/90">{event.summary}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {error && (
        <div className="mt-4 flex-shrink-0">
          <p className="rounded-lg border border-rose-900/60 bg-rose-950/30 p-3 text-sm text-rose-200">{error}</p>
        </div>
      )}
    </aside>
  );
}
