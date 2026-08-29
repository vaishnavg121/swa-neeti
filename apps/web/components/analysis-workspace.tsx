"use client";

import { useState } from "react";
import type { CaseState } from "@/lib/types";

const tabs = ["Facts", "Questions", "Issues", "Arguments", "Case turns", "Evidence", "Sources"] as const;
type Tab = (typeof tabs)[number];

export function AnalysisWorkspace({ caseState }: { caseState: CaseState | null }) {
  const [tab, setTab] = useState<Tab>("Facts");

  if (!caseState) {
    return (
      <section className="rounded-2xl border border-dashed border-slate-700 bg-slate-950/30 p-8 text-center">
        <p className="text-sm text-slate-500">Your structured case analysis will appear here after you begin.</p>
      </section>
    );
  }

  const isNeedsClarification = caseState.status === "needs_clarification" || caseState.research_status === "needs_clarification";
  const isAnalysisComplete = caseState.status === "analyzed" || caseState.research_status === "completed";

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
      <div className="min-h-64 p-5">
        <TabContent tab={tab} caseState={caseState} isNeedsClarification={isNeedsClarification} />
      </div>
    </section>
  );
}

function TabContent({
  tab,
  caseState,
  isNeedsClarification,
}: {
  tab: Tab;
  caseState: CaseState;
  isNeedsClarification: boolean;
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
    if (isNeedsClarification && caseState.missing_facts.length > 0) {
      return (
        <div className="space-y-3">
          <p className="text-sm font-medium text-amber-300">
            The analysis requires additional information to proceed. Please answer the following questions.
          </p>
          {caseState.missing_facts.map((fact) => (
            <article key={fact.id} className="rounded-xl border border-amber-900/50 bg-amber-950/15 p-4">
              <div className="flex items-start justify-between gap-4">
                <p className="text-sm font-medium leading-6 text-amber-100">{fact.question}</p>
                <span className="rounded-full border border-amber-700/60 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-amber-300">
                  {fact.materiality}
                </span>
              </div>
              <p className="mt-2 text-sm leading-6 text-slate-400">Why it matters: {fact.reason}</p>
            </article>
          ))}
        </div>
      );
    }

    return (
      <div className="space-y-3">
        {caseState.missing_facts.length ? (
          caseState.missing_facts.map((fact) => (
            <article key={fact.id} className="rounded-xl border border-amber-900/50 bg-amber-950/15 p-4">
              <div className="flex items-start justify-between gap-4">
                <p className="text-sm font-medium leading-6 text-amber-100">{fact.question}</p>
                <span className="rounded-full border border-amber-700/60 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-amber-300">
                  {fact.materiality}
                </span>
              </div>
              <p className="mt-2 text-sm leading-6 text-slate-400">Why it matters: {fact.reason}</p>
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