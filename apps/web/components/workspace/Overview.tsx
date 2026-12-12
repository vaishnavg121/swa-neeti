"use client";

import { useState } from "react";
import type { CaseState, LegalAuthority } from "@/lib/api";
import { submitClarifications } from "@/lib/api";
import type { WorkspaceEvent } from "@/lib/use-case-workspace";
import { DEGRADED_LABELS, describeStatus, parseServerTime } from "@/lib/status";
import { AnalysisProgress } from "./AnalysisProgress";
import { Conversation } from "./Conversation";
import { useSourceInspector, authorityToSource } from "./SourceInspector";

type Authority = LegalAuthority;

export function Overview({ caseState, events, connected, onUpdated, onRerun }: {
  caseState: CaseState;
  events: WorkspaceEvent[];
  connected: boolean;
  onUpdated: (state: CaseState) => void;
  onRerun: () => void;
}) {
  const status = caseState.status;
  const analyzing = status === "analyzing";
  const run = caseState.run;
  // Results are shown only from a run that finished. A run still in progress (or cut off
  // before it finished) checkpoints partial state, which is not an assessment.
  const resultsRun = run?.results_from_run_id;
  const resultsFinished = !!resultsRun && (resultsRun !== run?.run_id || run?.status === "COMPLETED" || run?.status === "PARTIAL");
  const hasResults = (caseState.established_facts?.length ?? 0) > 0 && resultsFinished;

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-8 px-4 pb-32 pt-6 md:px-6">
      {analyzing && <AnalysisProgress events={events} startedAt={run?.started_at} connected={connected} />}

      {!analyzing && (status === "failed" || status === "interrupted") && (
        <section role="alert" className="rounded-lg border border-semantic-error/40 bg-semantic-error/10 p-5">
          <h2 className="font-display text-lg font-medium text-text-primary">{describeStatus(status).label}</h2>
          <p className="mt-1 text-sm text-text-secondary">{run?.failure_message || describeStatus(status).description}</p>
          {hasResults && <p className="mt-1 text-sm text-text-muted">The results below are from the last analysis that finished.</p>}
          <button type="button" onClick={onRerun} className="mt-4 rounded-base bg-accent-brass px-4 py-2 text-sm font-medium text-shell-bg hover:bg-accent-brass-light focus-visible-ring">Retry analysis</button>
        </section>
      )}

      {!analyzing && status === "partial" && (
        <section className="rounded-lg border border-semantic-warning/30 bg-semantic-warning/5 p-5">
          <h2 className="font-display text-lg font-medium text-text-primary">Completed with gaps</h2>
          <ul className="mt-2 list-disc pl-5 text-sm text-text-secondary">
            {(caseState.degraded_stages ?? []).map((stage) => <li key={stage}>{DEGRADED_LABELS[stage] ?? stage}</li>)}
          </ul>
          {run?.failure_message && <p className="mt-2 text-sm text-text-muted">{run.failure_message}</p>}
          <button type="button" onClick={onRerun} className="mt-4 text-sm font-medium text-accent-brass hover:underline focus-visible-ring">Run the analysis again →</button>
        </section>
      )}

      {!analyzing && caseState.analysis_stale && hasResults && (
        <section className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-accent-brass/30 bg-accent-brass/5 px-5 py-4">
          <p className="text-sm text-text-secondary">You have added or corrected information since this analysis ran. Re-run it so the research reflects your updates.</p>
          <button type="button" onClick={onRerun} className="rounded-base bg-accent-brass px-3.5 py-1.5 text-sm font-medium text-shell-bg hover:bg-accent-brass-light focus-visible-ring">Re-run analysis</button>
        </section>
      )}

      {hasResults && <Assessment caseState={caseState} />}
      {hasResults && !analyzing && <Clarifications caseState={caseState} onUpdated={onUpdated} />}
      {hasResults && <KeyFindings caseState={caseState} />}

      {hasResults && (
        <Conversation caseState={caseState} onUpdated={onUpdated} onRerun={onRerun}
          disabledReason={analyzing ? "The analysis is running. You can ask questions as soon as it finishes." : null} />
      )}

      {caseState.raw_intake && (
        <details className="group rounded-lg border border-border-subtle bg-shell-secondary-alt">
          <summary className="flex cursor-pointer list-none items-center justify-between px-4 py-3 text-sm font-medium text-text-secondary hover:text-text-primary focus-visible-ring">
            Your original description
            <span className="text-text-muted transition-transform group-open:rotate-180" aria-hidden>▾</span>
          </summary>
          <p className="whitespace-pre-wrap border-t border-border-subtle px-4 pb-4 pt-3 text-sm leading-relaxed text-text-muted">{caseState.raw_intake}</p>
        </details>
      )}

      {!analyzing && events.length > 0 && <ActivityLog events={events} />}
    </div>
  );
}

function Assessment({ caseState }: { caseState: CaseState }) {
  const synthesis = caseState.preliminary_synthesis;
  const statusNote: Record<string, string> = {
    rejected: "The written assessment was withheld because it cited material the research did not support. The structured findings below are complete.",
    unavailable: "The written assessment could not be generated this time. The structured findings below are complete.",
    skipped: "No legal analysis was available to summarise.",
  };
  return (
    <section className="relative overflow-hidden rounded-lg border border-border-default bg-surface-raised p-5 md:p-6" aria-labelledby="assessment-heading">
      <div className="absolute left-0 top-0 h-full w-1 bg-accent-brass/60" aria-hidden />
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 id="assessment-heading" className="font-display text-xl font-medium text-text-primary">Preliminary assessment</h2>
        <span className="font-mono text-[10px] uppercase tracking-widest text-text-muted">Research support · not legal advice</span>
      </div>
      {synthesis ? (
        <p className="max-w-prose whitespace-pre-wrap text-[15px] leading-relaxed text-text-secondary" data-testid="preliminary-synthesis">{synthesis}</p>
      ) : (
        <>
          {caseState.case_summary && <p className="max-w-prose text-[15px] leading-relaxed text-text-secondary">{caseState.case_summary}</p>}
          {caseState.synthesis_status && statusNote[caseState.synthesis_status] && (
            <p className="mt-3 text-[13px] text-text-muted">{statusNote[caseState.synthesis_status]}</p>
          )}
        </>
      )}
    </section>
  );
}

const UNKNOWN_CHOICES = ["I don't know", "Prefer not to say"];

function Clarifications({ caseState, onUpdated }: { caseState: CaseState; onUpdated: (s: CaseState) => void }) {
  const open = (caseState.missing_facts ?? []).filter((q) => q.status === "missing");
  const unknown = (caseState.missing_facts ?? []).filter((q) => q.status === "unknown");
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!open.length && !unknown.length) return null;

  const filled = open.filter((q) => (answers[q.id] ?? "").trim().length > 0);
  const save = async () => {
    setSaving(true);
    setError(null);
    try {
      const updated = await submitClarifications(caseState.case_id!, filled.map((q) => ({ questionId: q.id, answer: answers[q.id].trim() })));
      setAnswers({});
      onUpdated(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Your answers could not be saved.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <section aria-labelledby="clarify-heading" className="rounded-lg border border-semantic-warning/25 bg-surface-raised p-5 md:p-6" data-testid="clarifications">
      <h2 id="clarify-heading" className="font-display text-xl font-medium text-text-primary">Questions that would sharpen the analysis</h2>
      <p className="mt-1 text-[13px] text-text-muted">Answer any you can. “I don’t know” is a fine answer: it is recorded as unknown and never treated as a fact.</p>
      <div className="mt-5 flex flex-col gap-5">
        {open.map((question) => (
          <div key={question.id} className="flex flex-col gap-2">
            <label htmlFor={`q-${question.id}`} className="text-[14px] font-medium text-text-primary">{question.question}</label>
            {question.reason && <p className="text-[12px] text-text-muted">{question.reason}</p>}
            <input id={`q-${question.id}`} value={answers[question.id] ?? ""} onChange={(e) => setAnswers((a) => ({ ...a, [question.id]: e.target.value }))}
              className="rounded-base border border-border-subtle bg-shell-bg px-3 py-2 text-[14px] text-text-primary focus:border-accent-brass/60 focus:outline-none" />
            <div className="flex flex-wrap gap-1.5">
              {UNKNOWN_CHOICES.map((choice) => (
                <button key={choice} type="button" onClick={() => setAnswers((a) => ({ ...a, [question.id]: choice }))}
                  className="rounded-full border border-border-subtle px-2.5 py-0.5 text-[12px] text-text-secondary hover:border-border-default hover:text-text-primary focus-visible-ring">{choice}</button>
              ))}
            </div>
          </div>
        ))}
      </div>
      {open.length > 0 && (
        <div className="mt-5 flex flex-wrap items-center gap-3">
          <button type="button" onClick={() => void save()} disabled={saving || filled.length === 0} data-testid="clarify-submit"
            className="rounded-base bg-accent-brass px-4 py-2 text-sm font-medium text-shell-bg hover:bg-accent-brass-light disabled:cursor-not-allowed disabled:opacity-50 focus-visible-ring">
            {saving ? "Saving…" : `Save ${filled.length || ""} answer${filled.length === 1 ? "" : "s"}`.replace("  ", " ")}
          </button>
          <span className="text-[12px] text-text-muted">Saved answers become your statements in the case. Re-run the analysis to use them.</span>
        </div>
      )}
      {error && <p role="alert" className="mt-2 text-[13px] text-[#E08A7A]">{error}</p>}
      {unknown.length > 0 && (
        <div className="mt-6 border-t border-border-subtle pt-4">
          <h3 className="text-[13px] font-medium text-text-secondary">Recorded as unknown</h3>
          <ul className="mt-2 flex flex-col gap-1">
            {unknown.map((q) => <li key={q.id} className="text-[13px] text-text-muted">{q.question}</li>)}
          </ul>
        </div>
      )}
    </section>
  );
}

function KeyFindings({ caseState }: { caseState: CaseState }) {
  const { inspectSource } = useSourceInspector();
  const args = caseState.legal_arguments ?? [];
  const supports = args.filter((a) => a.side === "primary");
  const weakens = args.filter((a) => a.side === "opposing");
  const byId = new Map((caseState.retrieved_authorities ?? []).map((a) => [a.id, a]));
  const relied: Authority[] = [];
  const seen = new Set<string>();
  for (const analysis of caseState.issue_analyses ?? []) {
    for (const support of analysis.authority_support ?? []) {
      for (const id of support.chunk_ids) {
        const authority = byId.get(id);
        if (authority && !seen.has(id)) { seen.add(id); relied.push(authority); }
      }
    }
  }
  const gaps = Array.from(new Set((caseState.issue_analyses ?? []).flatMap((a) => a.research_gaps ?? []))).slice(0, 6);

  return (
    <>
      <div className="grid gap-6 md:grid-cols-2">
        <ArgumentList title="What supports your position" tone="bg-semantic-success" items={supports.map((a) => a.claim)} empty="No supporting argument was identified." />
        <ArgumentList title="What weakens it or is uncertain" tone="bg-semantic-error" items={weakens.map((a) => a.claim)} empty="No opposing argument was identified." />
      </div>

      <section aria-labelledby="relied-heading">
        <h2 id="relied-heading" className="mb-3 border-b border-border-subtle pb-2 font-display text-lg font-medium text-text-primary">Sources the analysis relied on</h2>
        {relied.length ? (
          <div className="grid gap-2 md:grid-cols-2">
            {relied.slice(0, 10).map((authority) => (
              <button key={authority.id} type="button" onClick={() => inspectSource(authorityToSource(authority))} data-testid="relied-source"
                className="group rounded-lg border border-border-subtle p-3 text-left transition-colors hover:border-accent-brass/50 hover:bg-surface-raised focus-visible-ring">
                <span className="block text-[14px] font-medium text-text-primary group-hover:text-accent-brass">{authority.source_type === "case_law" ? authority.title : authority.citation || authority.title}</span>
                {authority.exact_text && <span className="mt-1 line-clamp-2 block text-[13px] leading-relaxed text-text-muted">{authority.exact_text}</span>}
              </button>
            ))}
          </div>
        ) : (
          <p className="text-[14px] text-text-muted">The analysis did not rely on a specific provision. See Sources for everything that was searched.</p>
        )}
      </section>

      {gaps.length > 0 && (
        <section aria-labelledby="gaps-heading">
          <h2 id="gaps-heading" className="mb-3 font-display text-lg font-medium text-text-primary">Research gaps</h2>
          <ul className="flex flex-col gap-2">
            {gaps.map((gap) => <li key={gap} className="border-l-2 border-semantic-warning/60 pl-3 text-[14px] text-text-secondary">{gap}</li>)}
          </ul>
        </section>
      )}
    </>
  );
}

function ArgumentList({ title, tone, items, empty }: { title: string; tone: string; items: string[]; empty: string }) {
  return (
    <section className="border-t-2 border-border-default pt-4">
      <h3 className="mb-3 flex items-center gap-2 font-display text-lg font-medium text-text-primary"><span className={`h-2 w-2 rounded-full ${tone}`} aria-hidden />{title}</h3>
      {items.length ? (
        <ul className="flex flex-col gap-3">{items.map((item, i) => <li key={i} className="text-[14px] leading-relaxed text-text-secondary">{item}</li>)}</ul>
      ) : <p className="text-[14px] text-text-muted">{empty}</p>}
    </section>
  );
}

function ActivityLog({ events }: { events: WorkspaceEvent[] }) {
  const visible = events.filter((e) => e.type !== "stage_status" && e.title);
  if (!visible.length) return null;
  return (
    <details className="rounded-lg border border-border-subtle">
      <summary className="cursor-pointer list-none px-4 py-3 text-sm font-medium text-text-secondary hover:text-text-primary focus-visible-ring">Research activity ({visible.length} steps)</summary>
      <ol className="flex max-h-64 flex-col gap-1.5 overflow-y-auto border-t border-border-subtle px-4 py-3 font-mono text-[12px] text-text-secondary">
        {visible.map((e, i) => (
          <li key={i} className="flex gap-3"><span className="shrink-0 text-text-muted">{parseServerTime(e.timestamp)?.toLocaleTimeString()}</span><span>{e.title}{e.summary ? `: ${e.summary}` : ""}</span></li>
        ))}
      </ol>
    </details>
  );
}
