"use client";

import type { CaseState } from "@/lib/api";
import type { WorkspaceConnection, WorkspaceEvent } from "@/lib/use-case-workspace";
import { DEGRADED_LABELS, describeStatus } from "@/lib/status";
import { AnalysisProgress } from "./AnalysisProgress";

/**
 * Results are an assessment only when they come from a run that finished. A run in progress,
 * or one that was cut off, leaves partial state behind which must not be presented as one.
 */
export function hasFinishedResults(caseState: CaseState): boolean {
  const run = caseState.run;
  const source = run?.results_from_run_id;
  if (!source || !caseState.established_facts?.length) return false;
  return source !== run?.run_id || run?.status === "COMPLETED" || run?.status === "PARTIAL";
}

export function RunStatus({ caseState, events, connection, since, startError, onRerun, onCheck }: { caseState: CaseState; events: WorkspaceEvent[]; connection: WorkspaceConnection; since?: number | null; startError: string | null; onRerun: () => void; onCheck: () => void }) {
  const { status, run } = caseState;
  const results = hasFinishedResults(caseState);
  if (status === "analyzing" || connection !== "idle") {
    return <AnalysisProgress caseState={caseState} events={events} startedAt={status === "analyzing" ? run?.started_at : null} since={since} connection={connection} onCheck={onCheck} />;
  }
  if (startError || status === "draft") {
    return (
      <section className="rounded-lg border border-border-subtle bg-shell-secondary px-5 py-4">
        {startError && <p role="alert" className="mb-3 text-sm text-text-secondary">{startError}</p>}
        <button type="button" onClick={onRerun} className="btn-primary">{startError ? "Retry analysis" : "Start analysis"}</button>
      </section>
    );
  }
  if (status === "failed" || status === "interrupted") {
    const view = describeStatus(status);
    return (
      <section role="alert" className="rounded-lg border border-semantic-error/70 bg-semantic-error/10 px-5 py-4">
        <h2 className="text-[15px] font-medium">{view.label}</h2>
        <p className="mt-1 text-sm text-text-secondary">{run?.failure_type === "PROCESS_RESTART" ? "Research was interrupted while the server restarted. Your case is saved." : run?.failure_message || view.description}</p>
        {results && <p className="mt-1 text-sm text-text-secondary">The results below are from the last analysis that finished.</p>}
        <div className="mt-4 flex flex-wrap gap-2">
          <button type="button" onClick={onRerun} className="btn-primary">Retry analysis</button>
          {results && <a href="#case-assessment" className="btn-quiet">View available results</a>}
        </div>
      </section>
    );
  }
  if (caseState.analysis_stale && results) {
    return (
      <section className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-accent-brass/40 bg-accent-brass/5 px-5 py-3.5">
        <p className="min-w-0 flex-1 basis-64 text-sm text-text-secondary">You have added or corrected information since this analysis ran.</p>
        <button type="button" onClick={onRerun} className="btn-primary" data-testid="update-analysis">Update analysis</button>
      </section>
    );
  }
  if (status === "partial") {
    return (
      <section className="rounded-lg border border-semantic-warning/30 bg-semantic-warning/5 px-5 py-4">
        <h2 className="text-[15px] font-medium">Some research could not be completed</h2>
        <ul className="mt-1.5 list-disc pl-5 text-sm text-text-secondary">{(caseState.degraded_stages ?? []).map((stage) => <li key={stage}>{DEGRADED_LABELS[stage] ?? stage}</li>)}</ul>
        {run?.failure_message && <p className="mt-2 text-sm text-text-muted">{run.failure_message}</p>}
        <button type="button" onClick={onRerun} className="btn-quiet mt-3">Run the analysis again</button>
      </section>
    );
  }
  return null;
}
