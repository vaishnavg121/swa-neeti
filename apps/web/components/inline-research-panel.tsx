"use client";

import { useRef, useEffect, useState, useCallback } from "react";
import type { StreamEvent } from "@/lib/types";

interface InlineResearchPanelProps {
  events: StreamEvent[];
  active: boolean;
  error: string | null;
  className?: string;
}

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

function getStageLabel(stage: string): string {
  const labels: Record<string, string> = {
    case_intake: "Understanding facts",
    missing_fact_analysis: "Identifying missing information",
    issue_spotting: "Spotting legal issues",
    legal_research: "Researching statutes & precedent",
    reasoning_graph: "Building reasoning graph",
    adversarial_reasoning: "Adversarial reasoning",
    initial_summary: "Preparing synthesis",
  };
  return labels[stage] ?? stage;
}

function getStageIcon(stage: string): React.ReactNode {
  const icons: Record<string, React.ReactNode> = {
    case_intake: (
      <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
      </svg>
    ),
    missing_fact_analysis: (
      <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
        <circle cx="11" cy="11" r="8" />
        <line x1="21" y1="21" x2="16.65" y2="16.65" />
      </svg>
    ),
    issue_spotting: (
      <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
        <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
      </svg>
    ),
    legal_research: (
      <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
        <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
        <polyline points="22 4 12 14.01 9 11.01" />
      </svg>
    ),
    reasoning_graph: (
      <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
        <rect x="3" y="3" width="7" height="7" rx="1" />
        <rect x="14" y="3" width="7" height="7" rx="1" />
        <rect x="3" y="14" width="7" height="7" rx="1" />
        <rect x="14" y="14" width="7" height="7" rx="1" />
        <line x1="6.5" y1="6.5" x2="10.5" y2="6.5" />
        <line x1="6.5" y1="10.5" x2="10.5" y2="10.5" />
        <line x1="17.5" y1="6.5" x2="21.5" y2="6.5" />
        <line x1="17.5" y1="10.5" x2="21.5" y2="10.5" />
        <line x1="6.5" y1="17.5" x2="10.5" y2="17.5" />
        <line x1="17.5" y1="17.5" x2="21.5" y2="17.5" />
      </svg>
    ),
    adversarial_reasoning: (
      <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
        <path d="M12 22c5.523 0 10-4.477 10-10S17.523 2 12 2 2 6.477 2 12s4.477 10 10 10z" />
        <path d="M12 6v6l4 2" />
      </svg>
    ),
    initial_summary: (
      <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
        <polyline points="14 2 14 8 20 8" />
        <line x1="16" y1="13" x2="8" y2="13" />
        <line x1="16" y1="17" x2="8" y2="17" />
        <polyline points="10 9 9 9 8 9" />
      </svg>
    ),
  };
  return icons[stage] ?? (
    <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <circle cx="12" cy="12" r="10" />
    </svg>
  );
}

export function InlineResearchPanel({ events, active, error, className = "" }: InlineResearchPanelProps) {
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

  if (dedupedEvents.length === 0 && !active && !error) {
    return null;
  }

  return (
    <section className={`rounded-2xl border border-slate-800 bg-slate-950/50 ${className}`}>
      <div className="border-b border-slate-800 px-4 py-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold uppercase tracking-[0.18em] text-violet-300">
            {terminal ? "Analysis summary" : "Research activity"}
          </span>
          {dedupedEvents.length > 0 && (
            <span className="rounded-full border border-slate-700 px-2 py-0.5 text-[10px] font-semibold text-slate-500">
              {dedupedEvents.filter((e) => e.type !== "missing_fact_identified" && e.type !== "legal_issue_identified").length} events
            </span>
          )}
        </div>
        <div className="flex items-center gap-1">
          {active && <span className="h-2 w-2 animate-pulse rounded-full bg-sky-400" aria-hidden="true" />}
          <button
            onClick={() => setAutoFollow(!autoFollow)}
            className={`p-1.5 rounded-base transition ${autoFollow ? "bg-sky-900/30 text-sky-300" : "hover:bg-slate-800 text-slate-500"}`}
            aria-label={autoFollow ? "Disable auto-follow" : "Enable auto-follow"}
            aria-pressed={autoFollow}
            title={autoFollow ? "Auto-follow enabled" : "Auto-follow disabled"}
          >
            <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M18 15l-6 6-6-6" />
              <path d="M18 9l-6-6-6 6" />
            </svg>
          </button>
        </div>
      </div>

      {showNewEventsToast && (
        <div className="mx-4 mt-2 mb-2 px-3 py-2 rounded-base bg-sky-900/30 border border-sky-900/30 flex items-center justify-between animate-slide-up">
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
        className="overflow-y-auto scrollbar-thin max-h-[240px] md:max-h-[300px] lg:max-h-[340px] px-4 pb-4"
        role="log"
        aria-live="polite"
        aria-label="Research activity history"
      >
        <div className="space-y-3 border-l border-slate-800 pl-4">
          {dedupedEvents.length === 0 && (
            <p className="text-sm leading-6 text-slate-500 py-4">Activity will appear here. The panel shares concise system status, never hidden reasoning.</p>
          )}
          {dedupedEvents.map((item, index) => (
            <div key={`${item.type}-${index}`} className="relative py-2">
              <span className={`absolute -left-[17px] top-2 h-2 w-2 rounded-full ${item.type === "error" ? "bg-rose-400" : index === dedupedEvents.length - 1 && active ? "bg-sky-400" : "bg-emerald-400"}`} />
              <div className="flex items-start gap-2">
                {getStageIcon(item.stage)}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-sm font-medium text-slate-200 truncate">{getStageLabel(item.stage)}</p>
                    <span className="text-[10px] text-slate-500 whitespace-nowrap">{new Date(item.timestamp).toLocaleTimeString()}</span>
                  </div>
                  <p className="mt-0.5 text-xs leading-5 text-slate-500">{item.summary}</p>
                  {item.metadata?._dedupedCount && item.metadata._dedupedCount > 1 && (
                    <p className="mt-1 text-[10px] text-slate-500">Compacted from {item.metadata._dedupedCount} similar events</p>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>

        {dedupedEvents.some((e) => e.type === "analysis_completed") && (
          <div className="mt-4 pt-3 border-t border-slate-800">
            <div className="rounded-lg bg-emerald-900/20 border border-emerald-900/30 p-3 flex items-center gap-3">
              <svg className="h-5 w-5 text-emerald-400 flex-shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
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
          <div className="mt-3 pt-3 border-t border-slate-800">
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
        <div className="border-t border-slate-800 px-4 py-3 flex-shrink-0">
          <p className="rounded-lg border border-rose-900/60 bg-rose-950/30 p-3 text-sm text-rose-200">{error}</p>
        </div>
      )}
    </section>
  );
}