"use client";

import { useState, useMemo } from "react";
import { Scales, FileText, Question, Flag, ChatCircle, Gavel, MagnifyingGlass, ArrowCounterClockwise } from "@phosphor-icons/react";
import type { CaseState, MissingFact } from "@/lib/types";

const tabs = [
  { id: "Facts", label: "Facts", icon: FileText },
  { id: "Questions", label: "Questions", icon: Question },
  { id: "Issues", label: "Issues", icon: Flag },
  { id: "Arguments", label: "Arguments", icon: ChatCircle },
  { id: "Case turns", label: "Case turns", icon: ArrowCounterClockwise },
  { id: "Evidence", label: "Evidence", icon: MagnifyingGlass },
  { id: "Sources", label: "Sources", icon: Gavel },
] as const;
type Tab = (typeof tabs)[number]["id"];

interface ActiveQuestion extends MissingFact {
  quickReplies?: { label: string; value: string; icon?: React.ReactNode }[];
}

interface AnalysisWorkspaceProps {
  caseState: CaseState | null;
  activeQuestion: ActiveQuestion | null;
  onAnswerQuestion: (questionId: string, answer: string) => void;
  onDismissQuestion: () => void;
  onSetActiveQuestion: (question: ActiveQuestion | null) => void;
}

export function AnalysisWorkspace({
  caseState,
  activeQuestion,
  onAnswerQuestion,
  onDismissQuestion,
  onSetActiveQuestion,
}: AnalysisWorkspaceProps) {
  const [tab, setTab] = useState<Tab>("Facts");

  const isNeedsClarification = caseState?.status === "needs_clarification" || caseState?.research_status === "needs_clarification";
  const isAnalysisComplete = caseState?.status === "analyzed" || caseState?.research_status === "completed";

  const missingFactsForDisplay = useMemo(() => {
    if (!caseState) return [];
    if (!activeQuestion) return caseState.missing_facts;
    return caseState.missing_facts.filter((f) => f.id !== activeQuestion.id);
  }, [caseState, activeQuestion]);

  if (!caseState) {
    return (
      <section className="rounded-xl border border-border-subtle bg-surface-base/50 p-10 text-center">
        <Scales className="mx-auto h-10 w-10 text-text-muted/30 mb-3" aria-hidden="true" />
        <p className="text-sm text-text-muted">Your structured case analysis will appear here after you begin.</p>
      </section>
    );
  }

  return (
    <section className="rounded-xl border border-border-default bg-surface-base">
      <div className="border-b border-border-subtle px-5 pt-5 pb-4">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-accent-brass">Case analysis</p>
            <h2 className="mt-1.5 text-xl font-display font-semibold text-text-primary">Based on the facts currently provided</h2>
            <p className="mt-2 text-sm leading-6 text-text-secondary">{caseState.case_summary}</p>
          </div>
          <div className="flex items-center gap-2 flex-shrink-0">
            {isNeedsClarification && (
              <span className="rounded-full border border-semantic-missing/40 bg-semantic-missing/10 px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-semantic-missing">
                Clarification needed
              </span>
            )}
            {isAnalysisComplete && !isNeedsClarification && (
              <span className="rounded-full border border-semantic-success/40 bg-semantic-success/10 px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-semantic-success">
                Analysis complete
              </span>
            )}
            {!isAnalysisComplete && !isNeedsClarification && (
              <span className="rounded-full border border-semantic-analysis/40 bg-semantic-analysis/10 px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-semantic-analysis">
                Research in progress
              </span>
            )}
          </div>
        </div>
        <div className="mt-4 -mb-px flex gap-1 overflow-auto">
          {tabs.map((item) => (
            <button
              key={item.id}
              onClick={() => setTab(item.id as Tab)}
              className={`border-b-2 px-3 py-2.5 text-sm font-medium transition whitespace-nowrap ${
                tab === item.id
                  ? "border-accent-brass text-text-primary"
                  : "border-transparent text-text-muted hover:text-text-secondary"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {activeQuestion && (
        <ClarificationBanner
          question={activeQuestion}
          onAnswer={onAnswerQuestion}
          onDismiss={onDismissQuestion}
        />
      )}

      <div className="p-5">
        <TabContent
          tab={tab}
          caseState={caseState}
          isNeedsClarification={isNeedsClarification}
          missingFactsForDisplay={missingFactsForDisplay}
          onSetActiveQuestion={onSetActiveQuestion}
        />
      </div>
    </section>
  );
}

function ClarificationBanner({
  question,
  onAnswer,
  onDismiss,
}: {
  question: ActiveQuestion;
  onAnswer: (questionId: string, answer: string) => void;
  onDismiss: () => void;
}) {
  return (
    <div className="border-b border-semantic-missing/30 bg-semantic-missing/5 px-5 py-4">
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-2">
            <span className="text-xs font-semibold uppercase tracking-[0.18em] text-semantic-missing">Clarification needed</span>
            <span className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
              question.materiality === "high"
                ? "border-semantic-error/50 bg-semantic-error/10 text-semantic-error"
                : question.materiality === "medium"
                ? "border-semantic-missing/50 bg-semantic-missing/10 text-semantic-missing"
                : "border-border-subtle bg-surface-base text-text-muted"
            }`}>
              {question.materiality}
            </span>
          </div>
          <p className="text-sm font-medium text-text-primary">{question.question}</p>
          <p className="mt-1 text-xs text-text-muted">Why it matters: {question.reason}</p>
        </div>
        <button
          onClick={onDismiss}
          className="flex-shrink-0 p-1.5 rounded-base hover:bg-surface-raised transition text-text-muted"
          aria-label="Dismiss question"
        >
          <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <line x1="18" y1="6" x2="6" y2="18" />
            <line x1="6" y1="6" x2="18" y2="18" />
          </svg>
        </button>
      </div>
      {question.quickReplies && question.quickReplies.length > 0 ? (
        <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Quick replies">
          {question.quickReplies.map((option, index) => (
            <button
              key={`${option.value}-${index}`}
              type="button"
              onClick={() => onAnswer(question.id, option.value)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-base border border-border-subtle bg-surface-raised text-sm font-medium text-text-secondary hover:border-accent-brass/50 hover:bg-accent-brass/5 hover:text-accent-brass transition"
            >
              {option.icon && <span className="flex-shrink-0 text-accent-brass" aria-hidden="true">{option.icon}</span>}
              {option.label}
            </button>
          ))}
        </div>
      ) : (
        <div className="mt-3 flex gap-2">
          <input
            type="text"
            placeholder="Type your answer…"
            className="flex-1 rounded-base border border-border-subtle bg-surface-base px-3 py-2 text-sm text-text-primary outline-none transition placeholder:text-text-muted focus:border-accent-brass focus:ring-2 focus:ring-accent-brass/20"
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                const target = e.target as HTMLInputElement;
                if (target.value.trim()) {
                  onAnswer(question.id, target.value.trim());
                  target.value = "";
                }
              }
            }}
          />
          <button
            type="button"
            onClick={(e) => {
              const input = (e.currentTarget.parentElement?.querySelector("input") as HTMLInputElement);
              if (input?.value.trim()) {
                onAnswer(question.id, input.value.trim());
                input.value = "";
              }
            }}
            className="px-4 py-2 rounded-base bg-accent-brass text-shell-bg text-sm font-medium hover:bg-accent-brass-light transition"
          >
            Send
          </button>
        </div>
      )}
    </div>
  );
}

function TabContent({
  tab,
  caseState,
  isNeedsClarification,
  missingFactsForDisplay,
  onSetActiveQuestion,
}: {
  tab: Tab;
  caseState: CaseState;
  isNeedsClarification: boolean;
  missingFactsForDisplay: MissingFact[];
  onSetActiveQuestion: (question: ActiveQuestion | null) => void;
}) {
  if (tab === "Facts") {
    return (
      <div className="space-y-3">
        {caseState.established_facts.map((fact, index) => (
          <article key={fact.id} className="border-l-2 border-semantic-fact/30 pl-4 py-3 bg-surface-raised/50">
            <div className="flex items-start gap-3">
              <span className="flex-shrink-0 text-xs font-semibold text-semantic-fact/60 w-8 text-right">{String(index + 1).padStart(2, "0")}</span>
              <div className="flex-1 min-w-0">
                <p className="text-sm leading-6 text-text-primary">{fact.statement}</p>
                <p className="mt-1.5 text-xs text-text-muted">Stated in the case description</p>
              </div>
            </div>
          </article>
        ))}
        {caseState.disputed_facts.length > 0 && (
          <p className="text-sm text-text-muted">Disputed facts are shown separately when identified.</p>
        )}
        {caseState.established_facts.length === 0 && (
          <Empty text="No facts have been extracted yet." />
        )}
      </div>
    );
  }

  if (tab === "Questions") {
    const hasActiveQuestion = missingFactsForDisplay.length < caseState.missing_facts.length;

    return (
      <div className="space-y-3">
        {hasActiveQuestion && (
          <p className="text-xs text-semantic-analysis">One question is shown above. Answer it there or dismiss to see it here.</p>
        )}
        {isNeedsClarification && missingFactsForDisplay.length === 0 && caseState.missing_facts.length > 0 && (
          <p className="text-sm font-medium text-semantic-missing">
            The analysis requires additional information to proceed. Answer the question above to continue.
          </p>
        )}
        {missingFactsForDisplay.length ? (
          missingFactsForDisplay.map((fact) => (
            <article
              key={fact.id}
              className="border-l-2 border-semantic-missing/30 pl-4 py-3 bg-semantic-missing/5 cursor-pointer transition hover:bg-semantic-missing/10"
              onClick={() =>
                onSetActiveQuestion({
                  ...fact,
                  quickReplies: getQuickRepliesForFact(fact),
                })
              }
            >
              <div className="flex items-start justify-between gap-4">
                <p className="text-sm font-medium text-text-primary">{fact.question}</p>
                <span className="rounded-full border border-semantic-missing/40 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-semantic-missing">
                  {fact.materiality}
                </span>
              </div>
              <p className="mt-2 text-sm leading-6 text-text-secondary">Why it matters: {fact.reason}</p>
              <p className="mt-2 text-xs text-semantic-analysis">Click to answer</p>
            </article>
          ))
        ) : (
          <Empty text="No material follow-up questions were identified from the current description." />
        )}
      </div>
    );
  }

  if (tab === "Issues") {
    return (
      <div className="space-y-3">
        {caseState.legal_issues.length ? (
          caseState.legal_issues.map((issue) => {
            const analysis = caseState.issue_analyses?.find((item) => item.issue_id === issue.id);
            return (
              <article key={issue.id} className="border-l-2 border-semantic-precedent/30 pl-4 py-3 bg-semantic-precedent/5">
                <p className="text-sm font-semibold text-semantic-precedent">Potential {issue.category}</p>
                <p className="mt-2 text-sm leading-6 text-text-secondary">{analysis?.preliminary_assessment ?? issue.explanation}</p>
                <p className="mt-3 text-xs text-text-muted">Preliminary only · {analysis?.uncertainty ?? issue.confidence}</p>
              </article>
            );
          })
        ) : (
          <Empty text="No preliminary issue category was identified from the current description." />
        )}
      </div>
    );
  }

  if (tab === "Arguments") {
    return (
      <div className="space-y-4">
        {caseState.legal_issues.map((issue) => {
          const argumentsForIssue = caseState.legal_arguments?.filter((item) => item.issue_id === issue.id) ?? [];
          return (
            <article key={issue.id} className="border border-border-subtle bg-surface-raised/50 rounded-xl p-4">
              <p className="text-sm font-semibold text-text-primary">{issue.category}</p>
              {argumentsForIssue.map((item) => (
                <div key={item.id} className="mt-3 border-l-2 border-border-subtle pl-3">
                  <p className="text-xs font-semibold uppercase tracking-wide text-accent-brass">
                    {item.side === "primary" ? "Primary interpretation" : "Opposing interpretation"}
                  </p>
                  <p className="mt-1 text-sm leading-6 text-text-secondary">{item.claim}</p>
                  {item.unresolved_dependencies.length > 0 && (
                    <p className="mt-2 text-xs text-semantic-missing">Current uncertainty: {item.unresolved_dependencies.join(" · ")}</p>
                  )}
                </div>
              ))}
            </article>
          );
        })}
        {(caseState.material_fact_analyses?.length ?? 0) > 0 && (
          <article className="border border-semantic-missing/30 bg-semantic-missing/5 rounded-xl p-4">
            <p className="text-sm font-semibold text-semantic-missing">Key uncertainties</p>
            {caseState.material_fact_analyses.map((item) => (
              <p key={item.id} className="mt-2 text-sm text-text-secondary">
                {item.description} <span className="text-xs text-semantic-missing">· {item.materiality}</span>
              </p>
            ))}
          </article>
        )}
        {caseState.contradictions?.map((item) => (
          <article key={item.id} className="border border-semantic-contradiction/30 bg-semantic-contradiction/5 rounded-xl p-4">
            <p className="text-sm font-medium text-semantic-contradiction">Potential inconsistency</p>
            <p className="mt-1 text-sm text-text-secondary">{item.description}</p>
            <p className="mt-1 text-xs text-text-muted">{item.explanation}</p>
          </article>
        ))}
      </div>
    );
  }

  if (tab === "Case turns") {
    return (
      <div className="space-y-3">
        {caseState.case_turn_scenarios?.length ? (
          caseState.case_turn_scenarios.map((item) => (
            <article key={item.id} className="border-l-2 border-semantic-analysis/30 pl-4 py-3 bg-semantic-analysis/5">
              <p className="text-sm font-semibold text-semantic-analysis">{item.title}</p>
              <div className="mt-3 space-y-3 text-sm">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-text-muted">If</p>
                  <p className="mt-0.5 text-text-secondary">{item.assumption}</p>
                </div>
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-text-muted">Then</p>
                  <p className="mt-0.5 text-text-secondary">{item.legal_impact}</p>
                </div>
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-text-muted">What would establish this</p>
                  <p className="mt-0.5 text-text-secondary">{item.new_questions.join(" ")}</p>
                </div>
                <p className="text-xs text-semantic-analysis">Authority: {item.authority_ids.join(", ")}</p>
              </div>
            </article>
          ))
        ) : (
          <Empty text="No authority-linked conditional scenarios are available yet." />
        )}
      </div>
    );
  }

  if (tab === "Evidence") {
    return (
      <div className="space-y-3">
        {caseState.evidence.length ? (
          caseState.evidence.map((item) => (
            <article key={item.id} className="border-l-2 border-semantic-evidence/30 pl-4 py-3 bg-semantic-evidence/5">
              <p className="text-sm font-medium text-text-primary">{item.description}</p>
              <p className="mt-2 text-sm leading-6 text-text-secondary">Mentioned: &ldquo;{item.source_text}&rdquo;</p>
            </article>
          ))
        ) : (
          <Empty text="No evidence was specifically mentioned in the case description." />
        )}
      </div>
    );
  }

  if (!caseState.retrieved_authorities?.length) {
    return (
      <div className="rounded-xl border border-dashed border-border-subtle bg-surface-base/50 p-8">
        <Scales className="mx-auto h-10 w-10 text-text-muted/30 mb-3" aria-hidden="true" />
        <p className="text-sm font-medium text-text-secondary">Authoritative legal research has not yet been run.</p>
        <p className="mt-2 text-sm leading-6 text-text-muted">This workspace never fabricates statutes, cases, or citations.</p>
        {isNeedsClarification && (
          <p className="mt-3 text-sm text-semantic-missing">Clarification is needed before authoritative research can proceed.</p>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {caseState.retrieved_authorities.map((source) => (
        <article key={source.id} className="border-l-2 border-semantic-statute/30 pl-4 py-3 bg-surface-raised/50" style={{ borderLeftColor: source.source_type === "case_law" ? "var(--color-semantic-precedent)" : "var(--color-semantic-statute)" }}>
          <p className="text-sm font-medium text-text-primary">{source.citation ?? source.title}</p>
          <p className="mt-2 text-xs text-text-muted">Authoritative source · {source.provenance}</p>
          <a className="mt-3 inline-block text-xs font-medium text-accent-brass hover:text-accent-brass-light" href={source.provenance} target="_blank" rel="noreferrer">
            View official source
          </a>
        </article>
      ))}
      {caseState.research_gaps?.map((gap) => (
        <article key={gap.id} className="border-l-2 border-semantic-uncertainty/30 pl-4 py-3 bg-semantic-uncertainty/5">
          <p className="text-sm font-medium text-semantic-uncertainty">Research incomplete</p>
          <p className="mt-1 text-sm text-text-secondary">{gap.description}</p>
          <p className="mt-1 text-xs text-text-muted">{gap.reason}</p>
        </article>
      ))}
    </div>
  );
}

function Empty({ text }: { text: string }) {
  return (
    <div className="rounded-xl border border-dashed border-border-subtle bg-surface-base/50 p-8 text-center">
      <Scales className="mx-auto h-8 w-8 text-text-muted/30 mb-2" aria-hidden="true" />
      <p className="text-sm text-text-muted">{text}</p>
    </div>
  );
}

function getQuickRepliesForFact(fact: MissingFact): { label: string; value: string; icon?: React.ReactNode }[] {
  const q = fact.question.toLowerCase();
  if (q.includes("yes") || q.includes("no") || q.includes("agreed") || q.includes("confirmed")) {
    return [
      { label: "Yes", value: "Yes", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="20 6 9 17 4 12" /></svg> },
      { label: "No", value: "No", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" /></svg> },
      { label: "Not sure", value: "Not sure / I don't know", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><line x1="12" y1="16" x2="12" y2="12" /><line x1="12" y1="8" x2="12.01" y2="8" /></svg> },
    ];
  }
  if (q.includes("date") || q.includes("when")) {
    return [
      { label: "Specific date", value: "A specific date was agreed", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="4" width="18" height="18" rx="2" ry="2" /><line x1="16" y1="2" x2="16" y2="6" /><line x1="8" y1="2" x2="8" y2="6" /><line x1="3" y1="10" x2="21" y2="10" /></svg> },
      { label: "Approximate", value: "Approximate timeframe only", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><polyline points="12 6 12 12 16 14" /></svg> },
      { label: "Never discussed", value: "No specific date was discussed", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" /></svg> },
    ];
  }
  if (q.includes("amount") || q.includes("how much") || q.includes("₹") || q.includes("money")) {
    return [
      { label: "Exact amount", value: "Exact amount was specified", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="12" y1="1" x2="12" y2="23" /><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" /></svg> },
      { label: "Approximate", value: "Approximate amount discussed", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><polyline points="12 6 12 12 16 14" /></svg> },
      { label: "Not specified", value: "No specific amount was discussed", icon: <svg className="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" /></svg> },
    ];
  }
  return [
    { label: "Yes", value: "Yes" },
    { label: "No", value: "No" },
    { label: "Other", value: "Other (I'll type below)" },
  ];
}