"use client";

import { useState, useMemo } from "react";
import type { CaseState, MissingFact } from "@/lib/types";

const tabs = ["Facts", "Questions", "Issues", "Arguments", "Case turns", "Evidence", "Sources"] as const;
type Tab = (typeof tabs)[number];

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
      <section className="rounded-2xl border border-dashed border-slate-700 bg-slate-950/30 p-8 text-center">
        <p className="text-sm text-slate-500">Your structured case analysis will appear here after you begin.</p>
      </section>
    );
  }

  return (
    <section className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-950/50">
      <div className="border-b border-slate-800 px-5 pt-5">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-sky-300">Case analysis</p>
            <h2 className="mt-2 text-xl font-semibold text-white">Based on the facts currently provided</h2>
            <p className="mt-2 pb-5 text-sm leading-6 text-slate-400">{caseState.case_summary}</p>
          </div>
          <div className="flex items-center gap-2 flex-shrink-0">
            {isNeedsClarification && (
              <span className="rounded-full border border-amber-700/60 bg-amber-950/20 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-amber-300">
                Clarification needed
              </span>
            )}
            {isAnalysisComplete && !isNeedsClarification && (
              <span className="rounded-full border border-emerald-900/60 bg-emerald-950/20 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-emerald-300">
                Analysis complete
              </span>
            )}
            {!isAnalysisComplete && !isNeedsClarification && (
              <span className="rounded-full border border-sky-700/60 bg-sky-950/20 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-sky-300">
                Research in progress
              </span>
            )}
          </div>
        </div>
        <div className="-mb-px flex gap-5 overflow-auto">
          {tabs.map((item) => (
            <button
              key={item}
              onClick={() => setTab(item)}
              className={`border-b-2 px-0.5 py-3 text-sm font-medium transition ${
                tab === item ? "border-sky-400 text-sky-300" : "border-transparent text-slate-500 hover:text-slate-300"
              }`}
            >
              {item}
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

      <div className="min-h-64 p-5">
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
    <div className="border-b border-amber-900/50 bg-amber-950/10 px-5 py-4">
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-2">
            <span className="text-xs font-semibold uppercase tracking-[0.18em] text-amber-300">Clarification needed</span>
            <span className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${
              question.materiality === "high"
                ? "border-rose-900/60 bg-rose-950/20 text-rose-300"
                : question.materiality === "medium"
                ? "border-amber-700/60 bg-amber-950/20 text-amber-300"
                : "border-slate-700 bg-slate-800 text-slate-400"
            }`}>
              {question.materiality}
            </span>
          </div>
          <p className="text-sm font-medium text-amber-100">{question.question}</p>
          <p className="mt-1 text-xs text-slate-400">Why it matters: {question.reason}</p>
        </div>
        <button
          onClick={onDismiss}
          className="flex-shrink-0 p-1.5 rounded-base hover:bg-slate-800 transition text-slate-500"
          aria-label="Dismiss question"
        >
          <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <line x1="18" y1="6" x2="6" y2="18" />
            <line x1="6" y1="6" x2="18" y2="18" />
          </svg>
        </button>
      </div>
      {question.quickReplies?.length ? (
        <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Quick replies">
          {question.quickReplies.map((option, index) => (
            <button
              key={`${option.value}-${index}`}
              type="button"
              onClick={() => onAnswer(question.id, option.value)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-base border border-slate-700 bg-slate-900/50 text-sm font-medium text-slate-300 hover:border-sky-400 hover:bg-sky-950/20 hover:text-sky-300 transition"
            >
              {option.icon && <span className="flex-shrink-0" aria-hidden="true">{option.icon}</span>}
              {option.label}
            </button>
          ))}
        </div>
      ) : (
        <div className="mt-3 flex gap-2">
          <input
            type="text"
            placeholder="Type your answer…"
            className="flex-1 rounded-base border border-slate-700 bg-slate-900/80 px-3 py-2 text-sm text-slate-100 outline-none transition placeholder:text-slate-500 focus:border-sky-500 focus:ring-2 focus:ring-sky-500/20"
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
            className="px-4 py-2 rounded-base bg-sky-400 text-shell-bg text-sm font-medium hover:bg-sky-300 transition"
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
        {caseState.established_facts.map((fact) => (
          <article key={fact.id} className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
            <p className="text-sm leading-6 text-slate-200">{fact.statement}</p>
            <p className="mt-2 text-xs text-slate-500">Stated in the case description</p>
          </article>
        ))}
        {caseState.disputed_facts.length > 0 && (
          <p className="text-sm text-slate-400">Disputed facts are shown separately when identified.</p>
        )}
      </div>
    );
  }

  if (tab === "Questions") {
    const hasActiveQuestion = missingFactsForDisplay.length < caseState.missing_facts.length;

    return (
      <div className="space-y-3">
        {hasActiveQuestion && (
          <p className="text-xs text-sky-300">One question is shown above. Answer it there or dismiss to see it here.</p>
        )}
        {isNeedsClarification && missingFactsForDisplay.length === 0 && caseState.missing_facts.length > 0 && (
          <p className="text-sm font-medium text-amber-300">
            The analysis requires additional information to proceed. Answer the question above to continue.
          </p>
        )}
        {missingFactsForDisplay.length ? (
          missingFactsForDisplay.map((fact) => (
            <article
              key={fact.id}
              className="rounded-xl border border-amber-900/50 bg-amber-950/15 p-4"
              onClick={() =>
                onSetActiveQuestion({
                  ...fact,
                  quickReplies: getQuickRepliesForFact(fact),
                })
              }
              style={{ cursor: "pointer" }}
            >
              <div className="flex items-start justify-between gap-4">
                <p className="text-sm font-medium leading-6 text-amber-100">{fact.question}</p>
                <span className="rounded-full border border-amber-700/60 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-amber-300">
                  {fact.materiality}
                </span>
              </div>
              <p className="mt-2 text-sm leading-6 text-slate-400">Why it matters: {fact.reason}</p>
              <p className="mt-2 text-xs text-sky-300">Click to answer</p>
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
              <article key={issue.id} className="rounded-xl border border-violet-900/50 bg-violet-950/15 p-4">
                <p className="text-sm font-semibold text-violet-100">Potential {issue.category}</p>
                <p className="mt-2 text-sm leading-6 text-slate-300">{analysis?.preliminary_assessment ?? issue.explanation}</p>
                <p className="mt-3 text-xs text-violet-300">Preliminary only · {analysis?.uncertainty ?? issue.confidence}</p>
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
            <article key={issue.id} className="rounded-xl border border-slate-800 bg-slate-900/40 p-4">
              <p className="text-sm font-semibold text-white">{issue.category}</p>
              {argumentsForIssue.map((item) => (
                <div key={item.id} className="mt-3 rounded-lg border border-slate-800 p-3">
                  <p className="text-xs font-semibold uppercase tracking-wide text-sky-300">
                    {item.side === "primary" ? "Primary interpretation" : "Opposing interpretation"}
                  </p>
                  <p className="mt-1 text-sm leading-6 text-slate-200">{item.claim}</p>
                  {item.unresolved_dependencies.length > 0 && (
                    <p className="mt-2 text-xs text-amber-200">Current uncertainty: {item.unresolved_dependencies.join(" · ")}</p>
                  )}
                </div>
              ))}
            </article>
          );
        })}
        {(caseState.material_fact_analyses?.length ?? 0) > 0 && (
          <article className="rounded-xl border border-amber-900/50 bg-amber-950/15 p-4">
            <p className="text-sm font-semibold text-amber-100">Key uncertainties</p>
            {caseState.material_fact_analyses.map((item) => (
              <p key={item.id} className="mt-2 text-sm text-slate-300">
                {item.description} <span className="text-xs text-amber-300">· {item.materiality}</span>
              </p>
            ))}
          </article>
        )}
        {caseState.contradictions?.map((item) => (
          <article key={item.id} className="rounded-xl border border-rose-900/50 bg-rose-950/15 p-4">
            <p className="text-sm font-medium text-rose-100">Potential inconsistency</p>
            <p className="mt-1 text-sm text-slate-300">{item.description}</p>
            <p className="mt-1 text-xs text-slate-400">{item.explanation}</p>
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
            <article key={item.id} className="rounded-xl border border-sky-900/50 bg-sky-950/15 p-4">
              <p className="text-sm font-semibold text-sky-100">{item.title}</p>
              <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-slate-400">If</p>
              <p className="mt-1 text-sm text-slate-200">{item.assumption}</p>
              <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-slate-400">Then</p>
              <p className="mt-1 text-sm text-slate-200">{item.legal_impact}</p>
              <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-slate-400">What would establish this</p>
              <p className="mt-1 text-sm text-slate-300">{item.new_questions.join(" ")}</p>
              <p className="mt-3 text-xs text-sky-300">Authority: {item.authority_ids.join(", ")}</p>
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
            <article key={item.id} className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
              <p className="text-sm font-medium text-slate-200">{item.description}</p>
              <p className="mt-2 text-sm leading-6 text-slate-400">Mentioned: “{item.source_text}”</p>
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
      <div className="rounded-xl border border-dashed border-slate-700 bg-slate-900/30 p-6">
        <p className="text-sm font-medium text-slate-200">Authoritative legal research has not yet been run.</p>
        <p className="mt-2 text-sm leading-6 text-slate-500">This workspace never fabricates statutes, cases, or citations.</p>
        {isNeedsClarification && (
          <p className="mt-3 text-sm text-amber-300">Clarification is needed before authoritative research can proceed.</p>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {caseState.retrieved_authorities.map((source) => (
        <article key={source.id} className="rounded-xl border border-sky-900/50 bg-sky-950/15 p-4">
          <p className="text-sm font-medium text-sky-100">{source.citation ?? source.title}</p>
          <p className="mt-2 text-xs text-slate-400">Authoritative source · {source.provenance}</p>
          <a className="mt-3 inline-block text-xs font-medium text-sky-300 hover:text-sky-200" href={source.provenance} target="_blank" rel="noreferrer">
            View official source
          </a>
        </article>
      ))}
      {caseState.research_gaps?.map((gap) => (
        <article key={gap.id} className="rounded-xl border border-amber-900/50 bg-amber-950/15 p-4">
          <p className="text-sm font-medium text-amber-100">Research incomplete</p>
          <p className="mt-1 text-sm text-slate-300">{gap.description}</p>
          <p className="mt-1 text-xs text-slate-500">{gap.reason}</p>
        </article>
      ))}
    </div>
  );
}

function Empty({ text }: { text: string }) {
  return <p className="py-8 text-center text-sm text-slate-500">{text}</p>;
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