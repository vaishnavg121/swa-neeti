import { ArrowClockwise } from "@phosphor-icons/react";
import type { CaseState } from "@/lib/api";
import { describeStatus, toneClasses } from "@/lib/status";

export function CaseHeader({ caseState, onRerun }: { caseState: CaseState; onRerun: () => void }) {
  const status = describeStatus(caseState.status);
  const analyzing = caseState.status === "analyzing";
  const canRerun = !analyzing && caseState.status !== "draft";
  const updated = caseState.updated_at ? new Date(caseState.updated_at) : null;
  const facts = (caseState.established_facts ?? []).filter((f) => f.status !== "superseded").length;

  return (
    <header className="sticky top-0 z-20 border-b border-border-subtle bg-shell-bg/90 px-4 py-4 backdrop-blur-md md:px-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="truncate font-display text-2xl font-medium tracking-tight text-text-primary" title={caseState.title ?? undefined}>
              {caseState.title || "Case workspace"}
            </h1>
            <span data-testid="case-status" data-status={caseState.status}
              className={`rounded-full border px-2.5 py-1 text-[11px] font-semibold uppercase tracking-widest ${toneClasses[status.tone]} ${analyzing ? "animate-pulse" : ""}`}>
              {status.label}
            </span>
            {caseState.analysis_stale && !analyzing && (
              <span className="rounded-full border border-semantic-warning/30 px-2.5 py-1 text-[11px] font-medium text-semantic-warning">Updated since last analysis</span>
            )}
          </div>
          <p className="mt-1 flex flex-wrap items-center gap-x-2 text-xs text-text-muted">
            <span>{facts} facts</span>
            <span aria-hidden>·</span>
            <span>{caseState.legal_issues?.length ?? 0} issues</span>
            <span aria-hidden>·</span>
            <span>{caseState.retrieved_authorities?.length ?? 0} sources</span>
            {updated && (<><span aria-hidden>·</span><span>Updated {updated.toLocaleString()}</span></>)}
          </p>
        </div>
        {canRerun && (
          <button type="button" onClick={onRerun} data-testid="rerun-analysis"
            className={`inline-flex items-center gap-2 rounded-base border px-3.5 py-1.5 text-sm font-medium transition-colors focus-visible-ring ${caseState.analysis_stale || ["failed", "interrupted", "partial"].includes(caseState.status) ? "border-accent-brass bg-accent-brass text-shell-bg hover:bg-accent-brass-light" : "border-border-default text-text-secondary hover:border-accent-brass hover:text-text-primary"}`}>
            <ArrowClockwise size={15} aria-hidden /> {caseState.status === "failed" || caseState.status === "interrupted" ? "Retry analysis" : "Re-run analysis"}
          </button>
        )}
      </div>
    </header>
  );
}
