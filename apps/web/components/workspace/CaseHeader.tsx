"use client";

import { ArrowClockwise } from "@phosphor-icons/react";
import type { CaseState } from "@/lib/api";
import { CaseActions } from "@/components/shell/CaseActions";
import { describeStatus, modelLabel, relativeTime, toneClasses } from "@/lib/status";

export function CaseHeader({ caseState, analyzing, onRerun, onChanged }: { caseState: CaseState; analyzing: boolean; onRerun: () => void; onChanged: (state: CaseState) => void }) {
  const status = describeStatus(caseState.status);
  const title = caseState.title || "New case";
  const retry = caseState.status === "failed" || caseState.status === "interrupted";

  return (
    <header>
      <div className="flex items-start justify-between gap-3">
        <h1 className="min-w-0 break-words font-display text-3xl font-medium leading-tight tracking-tight sm:text-4xl">{title}</h1>
        <div className="flex shrink-0 items-center gap-1">
          {!analyzing && caseState.status !== "draft" && !retry && (
            <button type="button" className="icon-btn" onClick={onRerun} data-testid="rerun-analysis" aria-label="Run the analysis again" title="Run the analysis again"><ArrowClockwise size={18} aria-hidden /></button>
          )}
          <CaseActions target={{ case_id: caseState.case_id!, title, pinned: caseState.pinned, archived: caseState.archived }} onChanged={onChanged} />
        </div>
      </div>
      <p className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1.5 text-[13px] text-text-muted">
        <span data-testid="case-status" data-status={caseState.status} className={`rounded-full border px-2.5 py-0.5 text-[12px] font-medium ${toneClasses[status.tone]}`}>{status.label}</span>
        {caseState.analysis_stale && !analyzing && <span className="text-semantic-warning">Updated since last analysis</span>}
        {!analyzing && caseState.model_use && <span data-testid="case-model">Model: {modelLabel(caseState.model_use)}</span>}
        <span>Last updated {relativeTime(caseState.updated_at)}</span>
        {caseState.archived && <span>Archived</span>}
      </p>
    </header>
  );
}
