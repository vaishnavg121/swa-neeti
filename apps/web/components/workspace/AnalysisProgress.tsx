"use client";

import { useEffect, useMemo, useState } from "react";
import { CheckCircle, CircleNotch, Circle, WarningCircle } from "@phosphor-icons/react";
import type { CaseState } from "@/lib/api";
import type { WorkspaceConnection, WorkspaceEvent } from "@/lib/use-case-workspace";
import { STAGES, parseServerTime } from "@/lib/status";

type StageState = "pending" | "running" | "done" | "degraded";

function formatSeconds(ms: number) {
  const s = Math.max(0, Math.round(ms / 1000));
  return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${String(s % 60).padStart(2, "0")}s`;
}

/**
 * Live stage list driven by the server's stage events, with an elapsed timer.
 *
 * It is shown from the moment the person presses send: `preparing` names a step that runs
 * before the server's analysis starts (saving the case, reading a file), and `since` is when
 * they pressed send, so the timer does not restart when the page changes.
 */
export function AnalysisProgress({ caseState, events, startedAt, since, preparing, connection, onCheck }: { caseState?: CaseState; events: WorkspaceEvent[]; startedAt?: string | null; since?: number | null; preparing?: string | null; connection?: WorkspaceConnection; onCheck?: () => void }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);

  const { states, durations } = useMemo(() => {
    const states: Record<string, StageState> = {};
    const durations: Record<string, number> = {};
    for (const event of events) {
      if (event.type !== "stage_status") continue;
      const status = String(event.metadata?.stage_status ?? "");
      states[event.stage] = status === "completed" ? "done" : status === "degraded" ? "degraded" : "running";
      if (typeof event.metadata?.elapsed_ms === "number") durations[event.stage] = event.metadata.elapsed_ms as number;
    }
    // A stage is running if it has activity events but no completion marker yet.
    for (const event of events) {
      if (event.type !== "stage_status" && STAGES.some((s) => s.key === event.stage) && !states[event.stage]) states[event.stage] = "running";
    }
    return { states, durations };
  }, [events]);

  const connectionMessage = connection === "offline" ? "Your browser is offline. We’ll check when you’re back online."
    : connection === "paused" ? "The case status is unavailable. Check the connection to see whether research finished."
    : connection === "recovering" ? "Reconnecting to the server…" : null;
  const waitingForStatus = connectionMessage !== null;
  const firstPending = preparing || waitingForStatus ? -1 : STAGES.findIndex((s) => !states[s.key] || states[s.key] === "running");
  const latest = [...events].reverse().find((e) => e.type !== "stage_status" && e.type !== "run_started" && e.title);
  // What finished stages of this run have already saved; nothing here is an assessment.
  const issues = states.issue_spotting === "done" ? caseState?.legal_issues ?? [] : [];
  const serverStart = (parseServerTime(startedAt) ?? parseServerTime(events[0]?.timestamp))?.getTime();
  // The click is the true start. Without one (a refresh re-attaching to a run), the server's clock.
  const started = since ?? serverStart ?? now;

  return (
    <section aria-label="Analysis progress" data-testid="analysis-progress" className="rounded-lg border border-accent-brass/30 bg-shell-secondary px-5 py-5">
      <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-[15px] font-medium">Researching your case</h2>
        <span aria-live="off" className="font-mono text-xs tabular-nums text-text-muted">
          {formatSeconds(now - started)} elapsed
        </span>
      </div>
      <ol className="flex flex-col gap-2.5">
        {preparing && (
          <li className="flex items-center gap-3 text-sm" data-testid="progress-preparing">
            <CircleNotch size={18} className="shrink-0 motion-safe:animate-spin text-accent-brass" aria-hidden />
            <span className="text-text-primary">{preparing.replace(/…$/, "")}</span>
            <span className="sr-only">in progress</span>
          </li>
        )}
        {STAGES.map((stage, index) => {
          let state = states[stage.key] ?? "pending";
          if (state === "pending" && index === firstPending) state = "running";
          return (
            <li key={stage.key} className="flex items-center gap-3 text-sm">
              {state === "done" && <CheckCircle size={18} weight="fill" className="shrink-0 text-semantic-success" aria-hidden />}
              {state === "degraded" && <WarningCircle size={18} weight="fill" className="shrink-0 text-semantic-warning" aria-hidden />}
              {state === "running" && <CircleNotch size={18} className={`shrink-0 text-accent-brass ${waitingForStatus ? "" : "motion-safe:animate-spin"}`} aria-hidden />}
              {state === "pending" && <Circle size={18} className="shrink-0 text-border-default" aria-hidden />}
              <span className={state === "pending" ? "text-text-muted" : "text-text-primary"}>{stage.label}</span>
              <span className="sr-only">{state === "done" ? "done" : state === "degraded" ? "finished with gaps" : state === "running" ? "in progress" : "waiting"}</span>
              {durations[stage.key] !== undefined && state !== "running" && (
                <span className="ml-auto font-mono text-[11px] text-text-muted">{formatSeconds(durations[stage.key])}</span>
              )}
            </li>
          );
        })}
      </ol>
      {connectionMessage && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle pt-3">
          <p role="status" className="text-[13px] leading-relaxed text-text-secondary">{connectionMessage}</p>
          {onCheck && <button type="button" className="btn-quiet" onClick={onCheck}>Check connection</button>}
        </div>
      )}
      {!latest && !preparing && !waitingForStatus && (
        <p aria-live="polite" className="mt-4 border-t border-border-subtle pt-3 text-[13px] leading-relaxed text-text-secondary">
          {connection === "connecting" ? "Checking the latest research activity…" : "Starting research…"}
        </p>
      )}
      {latest && (
        <p aria-live="polite" className="mt-4 border-t border-border-subtle pt-3 text-[13px] leading-relaxed text-text-secondary">
          <span className="text-text-primary">{latest.title}.</span> {latest.summary}
        </p>
      )}
      {issues.length > 0 && <p className="mt-2 text-[13px] text-text-secondary"><span className="text-text-primary">Issues found so far:</span> {issues.map((issue) => issue.category).join(", ")}</p>}
      {!preparing && !waitingForStatus && now - started > 120_000 && <p role="status" className="mt-3 text-[13px] text-text-muted">Research is taking longer than usual.</p>}
    </section>
  );
}
