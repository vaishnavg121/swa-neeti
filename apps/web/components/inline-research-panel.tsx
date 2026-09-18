"use client";

import { useRef, useEffect, useState, useCallback } from "react";
import { ArrowsDownUp, Clock, Gavel, BookOpen, MagnifyingGlass, Network, Scales, Sparkle } from "@phosphor-icons/react";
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
      <BookOpen className="h-4 w-4" aria-hidden="true" />
    ),
    missing_fact_analysis: (
      <MagnifyingGlass className="h-4 w-4" aria-hidden="true" />
    ),
    issue_spotting: (
      <Sparkle className="h-4 w-4" aria-hidden="true" />
    ),
    legal_research: (
      <Gavel className="h-4 w-4" aria-hidden="true" />
    ),
    reasoning_graph: (
      <Network className="h-4 w-4" aria-hidden="true" />
    ),
    adversarial_reasoning: (
      <Scales className="h-4 w-4" aria-hidden="true" />
    ),
    initial_summary: (
      <Sparkle className="h-4 w-4" aria-hidden="true" />
    ),
  };
  return icons[stage] ?? (
    <Clock className="h-4 w-4" aria-hidden="true" />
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
    <section className={`rounded-lg border border-border-default bg-surface-base ${className}`}>
      <div className="border-b border-border-subtle px-4 py-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold uppercase tracking-[0.18em] text-accent-brass">
            {terminal ? "Analysis summary" : "Research activity"}
          </span>
          {dedupedEvents.length > 0 && (
            <span className="rounded-full border border-border-subtle px-2 py-0.5 text-[10px] font-semibold text-text-muted">
              {dedupedEvents.filter((e) => e.type !== "missing_fact_identified" && e.type !== "legal_issue_identified").length} events
            </span>
          )}
        </div>
        <div className="flex items-center gap-1">
          {active && <span className="h-2 w-2 animate-pulse rounded-full bg-accent-brass" aria-hidden="true" />}
          <button
            onClick={() => setAutoFollow(!autoFollow)}
            className={`p-1.5 rounded-base transition ${autoFollow ? "bg-accent-brass/10 text-accent-brass" : "hover:bg-surface-raised text-text-muted"}`}
            aria-label={autoFollow ? "Disable auto-follow" : "Enable auto-follow"}
            aria-pressed={autoFollow}
            title={autoFollow ? "Auto-follow enabled" : "Auto-follow disabled"}
          >
            <ArrowsDownUp className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {showNewEventsToast && (
        <div className="mx-4 mt-2 mb-2 px-3 py-2 rounded-base bg-accent-brass/10 border border-accent-brass/20 flex items-center justify-between animate-slide-up">
          <span className="text-xs font-medium text-accent-brass">New activity</span>
          <button
            onClick={() => {
              setShowNewEventsToast(false);
              setAutoFollow(true);
              setTimeout(() => historyRef.current?.scrollTo({ top: historyRef.current.scrollHeight, behavior: "smooth" }), 0);
            }}
            className="text-xs font-medium text-accent-brass hover:underline"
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
        <div className="space-y-3 border-l border-border-subtle pl-4">
          {dedupedEvents.length === 0 && (
            <p className="text-sm leading-6 text-text-muted py-4">Activity will appear here. The panel shares concise system status, never hidden reasoning.</p>
          )}
          {dedupedEvents.map((item, index) => (
            <div key={`${item.type}-${index}`} className="relative py-2">
              <span className={`absolute -left-[17px] top-2 h-2 w-2 rounded-full ${item.type === "error" ? "bg-semantic-error" : index === dedupedEvents.length - 1 && active ? "bg-accent-brass" : "bg-semantic-success"}`} />
              <div className="flex items-start gap-2">
                <span className="flex-shrink-0 mt-0.5 text-text-muted/50">{getStageIcon(item.stage)}</span>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-sm font-medium text-text-primary truncate">{getStageLabel(item.stage)}</p>
                    <span className="text-[10px] text-text-muted whitespace-nowrap">{new Date(item.timestamp).toLocaleTimeString()}</span>
                  </div>
                  <p className="mt-0.5 text-xs leading-5 text-text-secondary">{item.summary}</p>
                  {item.metadata?._dedupedCount && item.metadata._dedupedCount > 1 && (
                    <p className="mt-1 text-[10px] text-text-muted">Compacted from {item.metadata._dedupedCount} similar events</p>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>

        {dedupedEvents.some((e) => e.type === "analysis_completed") && (
          <div className="mt-4 pt-3 border-t border-border-subtle">
            <div className="rounded-lg border border-semantic-success/30 bg-semantic-success/10 p-3 flex items-center gap-3">
              <svg className="h-5 w-5 text-semantic-success flex-shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
                <polyline points="22 4 12 14.01 9 11.01" />
              </svg>
              <div>
                <p className="text-sm font-medium text-semantic-success">Analysis complete</p>
                <p className="text-xs text-semantic-success/80">All research stages finished. The case is ready for review.</p>
              </div>
            </div>
          </div>
        )}

        {dedupedEvents.some((e) => e.type === "error") && (
          <div className="mt-3 pt-3 border-t border-border-subtle">
            {dedupedEvents.filter((e) => e.type === "error").map((event, i) => (
              <div key={i} className="rounded-lg border border-semantic-error/30 bg-semantic-error/10 p-3">
                <div className="flex items-center gap-2 mb-1">
                  <svg className="h-4 w-4 text-semantic-error" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <circle cx="12" cy="12" r="10" />
                    <line x1="15" y1="9" x2="9" y2="15" />
                    <line x1="9" y1="9" x2="15" y2="15" />
                  </svg>
                  <span className="text-sm font-medium text-semantic-error">Error encountered</span>
                </div>
                <p className="text-sm text-semantic-error/90">{event.summary}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {error && (
        <div className="border-t border-border-subtle px-4 py-3 flex-shrink-0">
          <p className="rounded-lg border border-semantic-error/40 bg-semantic-error/10 p-3 text-sm text-semantic-error">{error}</p>
        </div>
      )}
    </section>
  );
}
