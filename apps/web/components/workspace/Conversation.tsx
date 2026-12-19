"use client";

import { useState } from "react";
import { WarningCircle } from "@phosphor-icons/react";
import type { CaseState, FollowUpExchange } from "@/lib/api";
import { INTENT_LABELS, modelLabel, plural } from "@/lib/status";
import { RichText } from "@/components/ui/RichText";
import { AuthorityChip, useInspector } from "./SourceInspector";
import { CaseAnswer } from "./CaseAnswer";

const SHOWN = 6;
const LONG_INTAKE = 420;

function Mine({ label, children, dim }: { label?: string; children: React.ReactNode; dim?: boolean }) {
  return (
    <div className="flex flex-col items-end gap-1">
      {label && <span className="text-[12px] text-text-muted">{label}</span>}
      <div className={`max-w-[88%] whitespace-pre-wrap break-words rounded-2xl rounded-tr-sm bg-shell-secondary-alt px-4 py-2.5 text-[15px] leading-relaxed ${dim ? "opacity-70" : ""}`}>{children}</div>
    </div>
  );
}

export function Conversation({ caseState, finished, pending, failed, onRetry, onRerun }: {
  caseState: CaseState;
  finished: boolean;
  pending: string | null;
  failed: string | null;
  onRetry: () => void;
  onRerun: () => void;
}) {
  const [all, setAll] = useState(false);
  const [fullIntake, setFullIntake] = useState(false);
  const exchanges = caseState.follow_ups ?? [];
  const shown = all ? exchanges : exchanges.slice(-SHOWN);
  const hidden = exchanges.length - shown.length;
  const intake = caseState.original_description ?? caseState.raw_intake;
  const open = (caseState.missing_facts ?? []).filter((q) => q.status === "missing").length;

  return (
    <section aria-labelledby="conversation-heading">
      <h2 id="conversation-heading" className="sr-only">Conversation</h2>
      <div className="flex flex-col gap-7">
        <Mine>
          {intake.length > LONG_INTAKE && !fullIntake ? `${intake.slice(0, LONG_INTAKE).trimEnd()}… ` : intake}
          {intake.length > LONG_INTAKE && <button type="button" className="btn-text ml-1" aria-expanded={fullIntake} onClick={() => setFullIntake((v) => !v)}>{fullIntake ? "Show less" : "Show all"}</button>}
        </Mine>
        {finished && (
          <div className="flex flex-col gap-3">
            <CaseAnswer caseState={caseState} />
            {!caseState.case_answer && !caseState.legal_issues?.length && caseState.case_summary && <p className="text-[15px] leading-relaxed text-text-secondary">{caseState.case_summary}</p>}
            <p className="text-[14px] leading-relaxed text-text-muted">
              I found {plural(caseState.legal_issues?.length ?? 0, "legal issue")} and read {plural(caseState.retrieved_authorities?.length ?? 0, "source")}. Ask a follow-up below{open > 0 && <>, or <a href="#questions" className="text-accent-brass underline-offset-4 hover:underline">answer {plural(open, "question")}</a> to sharpen the answer</>}.
            </p>
          </div>
        )}
      </div>

      {hidden > 0 && <button type="button" className="btn-text mt-7" onClick={() => setAll(true)}>Show {plural(hidden, "earlier message")}</button>}
      {(shown.length > 0 || pending || failed) && (
        <ol className="mt-7 flex flex-col gap-7" data-testid="conversation-thread">
          {shown.map((exchange, i) => <Exchange key={exchange.id} exchange={exchange} onRerun={onRerun} offerUpdate={caseState.analysis_stale && caseState.status !== "analyzing" && hidden + i === exchanges.length - 1} />)}
          {pending && (
            <li className="flex flex-col gap-4" aria-busy>
              <Mine>{pending}</Mine>
              <p role="status" className="flex items-center gap-2.5 text-[14px] text-text-muted"><span className="h-2 w-2 animate-pulse rounded-full bg-accent-brass" aria-hidden /> Sent. Checking your case and its sources…</p>
            </li>
          )}
          {failed && !pending && (
            <li className="flex flex-col items-end gap-2">
              <Mine dim>{failed}</Mine>
              <p className="flex items-center gap-1.5 text-[13px] text-semantic-danger"><WarningCircle size={15} aria-hidden /> Not answered. <button type="button" className="btn-text" onClick={onRetry}>Try again</button></p>
            </li>
          )}
        </ol>
      )}
    </section>
  );
}

function Exchange({ exchange, offerUpdate, onRerun }: { exchange: FollowUpExchange; offerUpdate: boolean; onRerun: () => void }) {
  const { authorities } = useInspector();
  const sources = (exchange.authority_ids ?? []).filter((id) => authorities.has(id));
  return (
    <li className="flex flex-col gap-4" data-testid="followup-exchange" data-intent={exchange.intent}>
      <Mine label={INTENT_LABELS[exchange.intent] ?? "Question"}>{exchange.question}</Mine>
      <div className={`max-w-[92%] ${exchange.status === "unavailable" ? "border-l-2 border-semantic-warning/60 pl-4" : ""}`}>
        <div data-testid="followup-answer"><RichText text={exchange.answer} className="break-words text-[15px] leading-relaxed text-text-secondary" /></div>
        {sources.length > 0 && <div className="mt-3 flex flex-wrap gap-1.5">{sources.map((id) => <AuthorityChip key={id} id={id} />)}</div>}
        {(exchange.warnings ?? []).map((warning) => <p key={warning} className="mt-2 text-[13px] text-text-muted">{warning}</p>)}
        {exchange.model_use && <p data-testid="followup-model" className="mt-2 text-[12px] text-text-muted">Model: {modelLabel(exchange.model_use)}</p>}
        {offerUpdate && exchange.case_updated && exchange.reanalysis_recommended && <button type="button" onClick={onRerun} className="btn-text mt-3">Update the analysis with this</button>}
      </div>
    </li>
  );
}
