"use client";

import { useRef, useEffect, useState, useCallback } from "react";
import { Spinner, CheckCircle, WarningCircle, CaretUp, CaretDown, ChatCircle, MagnifyingGlass, Sparkle, Building, Scales, Shield, Clock } from "@phosphor-icons/react";
import type { StreamEvent } from "@/lib/types";

interface ResearchActivityProps {
  events: StreamEvent[];
  caseState: CaseState | null;
  className?: string;
}

interface CaseState {
  status?: string;
}

const stageConfig: Record<string, { icon: typeof ChatCircle; label: string; color: string }> = {
  case_intake: { icon: ChatCircle, label: "Understanding facts", color: "semantic-fact" },
  missing_fact_analysis: { icon: MagnifyingGlass, label: "Identifying missing information", color: "semantic-missing" },
  issue_spotting: { icon: Sparkle, label: "Spotting legal issues", color: "semantic-precedent" },
  legal_research: { icon: Building, label: "Researching statutes & precedent", color: "semantic-statute" },
  reasoning_graph: { icon: Scales, label: "Building reasoning graph", color: "semantic-analysis" },
  adversarial_reasoning: { icon: Shield, label: "Adversarial reasoning", color: "semantic-contradiction" },
  initial_summary: { icon: ChatCircle, label: "Preparing synthesis", color: "semantic-analysis" },
};

const stageOrder = [
  "case_intake",
  "missing_fact_analysis",
  "issue_spotting",
  "legal_research",
  "reasoning_graph",
  "adversarial_reasoning",
  "initial_summary",
];

export function ResearchActivity({ events, caseState, className = "" }: ResearchActivityProps) {
  const historyRef = useRef<HTMLDivElement>(null);
  const [autoFollow, setAutoFollow] = useState(true);
  const [showNewEventsToast, setShowNewEventsToast] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const lastEventCountRef = useRef(events.length);

  const isNearBottom = useCallback(() => {
    if (!historyRef.current) return true;
    const { scrollTop, scrollHeight, clientHeight } = historyRef.current;
    return scrollHeight - scrollTop - clientHeight < 100;
  }, []);

  useEffect(() => {
    if (autoFollow && historyRef.current && !collapsed) {
      historyRef.current.scrollTop = historyRef.current.scrollHeight;
    }
  }, [events.length, autoFollow, collapsed]);

  useEffect(() => {
    if (events.length > lastEventCountRef.current) {
      if (!isNearBottom() && !collapsed) {
        setShowNewEventsToast(true);
      }
      lastEventCountRef.current = events.length;
    }
  }, [events.length, isNearBottom, collapsed]);

  function getCurrentStage(): string {
    for (const stage of stageOrder) {
      const stageEvents = events.filter(e => e.stage === stage);
      if (stageEvents.length > 0) {
        const lastEvent = stageEvents[stageEvents.length - 1];
        if (lastEvent.type !== "analysis_completed" && lastEvent.type !== "error") {
          return stage;
        }
      }
    }
    return "initial_summary";
  }

  const currentStage = getCurrentStage();
  const completedStages = stageOrder.filter(s => stageOrder.indexOf(s) < stageOrder.indexOf(currentStage));

  if (events.length === 0 && !caseState) {
    return null;
  }

  return (
    <section className={`${className} rounded-none bg-surface-base/50`}>
      <div className="flex items-center justify-between px-4 sm:px-6 py-3 border-b border-border-subtle bg-surface-base">
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2">
            <ChatCircle className="h-5 w-5 text-accent" />
            <span className="text-xs font-semibold uppercase tracking-[0.18em] text-text-primary">Research Activity</span>
          </div>
          {events.length > 0 && (
            <span className="rounded-full border border-border-default px-2 py-0.5 text-[10px] font-semibold text-text-muted">
              {events.filter(e => e.type !== "missing_fact_identified" && e.type !== "legal_issue_identified").length} events
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setCollapsed(!collapsed)}
            className="p-1.5 rounded-base hover:bg-surface-elevated transition"
            aria-label={collapsed ? "Expand research activity" : "Collapse research activity"}
            aria-expanded={!collapsed}
          >
            {collapsed ? <CaretDown className="h-4 w-4 text-text-muted" /> : <CaretUp className="h-4 w-4 text-text-muted" />}
          </button>
          <button
            onClick={() => setAutoFollow(!autoFollow)}
            className={`p-1.5 rounded-base transition ${autoFollow ? "bg-accent/10 text-accent" : "hover:bg-surface-elevated text-text-muted"}`}
            aria-label={autoFollow ? "Disable auto-follow" : "Enable auto-follow"}
            aria-pressed={autoFollow}
          >
            <ChatCircle className="h-4 w-4" />
          </button>
        </div>
      </div>

      {showNewEventsToast && !collapsed && (
        <div className="mx-4 mt-2 mb-2 px-3 py-2 rounded-base bg-accent/10 border border-accent/20 flex items-center justify-between animate-slide-up">
          <span className="text-xs font-medium text-accent">New events</span>
          <button
            onClick={() => {
              setShowNewEventsToast(false);
              setAutoFollow(true);
              setTimeout(() => historyRef.current?.scrollTo({ top: historyRef.current.scrollHeight, behavior: "smooth" }), 0);
            }}
            className="text-xs font-medium text-accent hover:underline"
          >
            Jump to latest
          </button>
        </div>
      )}

      {!collapsed && (
        <div
          ref={historyRef}
          className="overflow-y-auto scrollbar-thin max-h-[240px] md:max-h-[300px] lg:max-h-[340px]"
          role="log"
          aria-live="polite"
          aria-label="Research activity history"
        >
          <div className="px-4 sm:px-6 py-4 space-y-4 border-l border-border-subtle pl-4">
            <div className="space-y-3">
              {stageOrder.map((stage) => {
                const config = stageConfig[stage];
                const stageEvents = events.filter(e => e.stage === stage);
                const isCompleted = completedStages.includes(stage);
                const isCurrent = stage === currentStage;
                const isFuture = stageOrder.indexOf(stage) > stageOrder.indexOf(currentStage);

                if (stageEvents.length === 0 && isFuture) return null;

                const IconComponent = config.icon;
                const iconClassName = `h-4 w-4 ${isCompleted ? `text-${config.color}` : isCurrent ? "text-accent" : "text-text-muted"}`;
                const labelClassName = `text-sm font-medium ${isCompleted ? "text-text-primary" : isCurrent ? "text-accent" : "text-text-muted"}`;
                const circleClassName = `w-5 h-5 rounded-full border-2 flex items-center justify-center transition ${isCompleted ? `bg-${config.color} border-${config.color}` : isCurrent ? `border-${config.color} bg-transparent` : `border-border-subtle bg-surface-base`}`;

                return (
                  <div key={stage} className="relative">
                    <div className="absolute left-[9px] top-0 bottom-0 w-px border-l border-dashed border-border-subtle" />
                    <div className="flex gap-3">
                      <div className="flex-shrink-0 relative z-10">
                        <div className={circleClassName}>
                          {isCompleted ? (
                            <CheckCircle className="h-3 w-3 text-shell-bg" />
                          ) : isCurrent ? (
                            <Spinner className="h-3 w-3 text-accent animate-spin" />
                          ) : (
                            <Clock className="h-3 w-3 text-text-muted" />
                          )}
                        </div>
                      </div>
                      <div className="flex-1 min-w-0 pb-3">
                        <div className="flex items-center gap-2 mb-1">
                          <IconComponent className={iconClassName} />
                          <span className={labelClassName}>
                            {config.label}
                          </span>
                          {isCurrent && <span className="text-xs text-accent">●</span>}
                        </div>
                        {stageEvents.map((event, eventIndex) => (
                          <div key={`${stage}-${eventIndex}`} className="relative">
                            <div className="absolute left-[-13px] top-1 w-2 h-2 rounded-full border-2 border-border-subtle bg-surface-base" />
                            <div className={`rounded-lg p-3 bg-surface-base border border-border-subtle ${event.type === "error" ? "border-error/30 bg-error/5" : ""}`}>
                              <div className="flex items-center justify-between">
                                <p className="text-sm font-medium text-text-primary">{event.title}</p>
                                <span className="text-[10px] text-text-muted">{new Date(event.timestamp).toLocaleTimeString()}</span>
                              </div>
                              <p className="mt-1 text-sm text-text-secondary">{event.summary}</p>
                              {event.metadata && Object.keys(event.metadata).length > 0 && (
                                <details className="mt-2">
                                  <summary className="text-xs text-text-muted cursor-pointer">Metadata</summary>
                                  <pre className="mt-1 text-[10px] font-mono text-text-muted bg-surface-base/50 p-2 rounded-sm overflow-auto max-h-24">
                                    {JSON.stringify(event.metadata, null, 2)}
                                  </pre>
                                </details>
                              )}
                              {event.type === "error" && (
                                <div className="mt-2 p-2 rounded bg-error/10 border border-error/20 text-sm text-error">
                                  {event.summary}
                                </div>
                              )}
                            </div>
                          </div>
                        ))}
                        {isCurrent && stageEvents.length === 0 && (
                          <div className="ml-10 mt-2">
                            <div className="rounded-lg p-3 bg-surface-base border border-border-subtle animate-pulse">
                              <div className="flex items-center gap-2 text-text-muted">
                                <Spinner className="h-4 w-4 text-accent animate-spin" />
                                <span className="text-sm">Waiting for events…</span>
                              </div>
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>

            {events.some(e => e.type === "analysis_completed") && (
              <div className="mt-6 pt-4 border-t border-border-subtle">
                <div className="rounded-lg bg-success/10 border border-success/20 p-4 flex items-center gap-3">
                  <CheckCircle className="h-5 w-5 text-success" />
                  <div>
                    <p className="text-sm font-medium text-success">Analysis complete</p>
                    <p className="text-xs text-success/80">All research stages finished. The case is ready for review.</p>
                  </div>
                </div>
              </div>
            )}

            {events.some(e => e.type === "error") && (
              <div className="mt-4 pt-4 border-t border-border-subtle">
                {events.filter(e => e.type === "error").map((event, i) => (
                  <div key={i} className="rounded-lg bg-error/10 border border-error/20 p-3">
                    <div className="flex items-center gap-2 mb-1">
                      <WarningCircle className="h-4 w-4 text-error" />
                      <span className="text-sm font-medium text-error">Error encountered</span>
                    </div>
                    <p className="text-sm text-error/90">{event.summary}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}