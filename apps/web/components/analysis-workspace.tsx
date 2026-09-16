"use client";

import { useState } from "react";
import { Scales, FileText, Flag, ChatCircle, Gavel, MagnifyingGlass, ArrowCounterClockwise, CheckCircle, Warning, MagnifyingGlassMinus, ChartBar, Info } from "@phosphor-icons/react";
import type { CaseState } from "@/lib/types";

const tabs = [
  { id: "Overview", label: "Overview", icon: ChartBar },
  { id: "Facts", label: "Facts", icon: FileText },
  { id: "Issues", label: "Issues", icon: Flag },
  { id: "Arguments", label: "Arguments", icon: ChatCircle },
  { id: "Case turns", label: "Case turns", icon: ArrowCounterClockwise },
  { id: "Evidence", label: "Evidence", icon: MagnifyingGlass },
  { id: "Sources", label: "Sources", icon: Gavel },
] as const;
type Tab = (typeof tabs)[number]["id"];

interface AnalysisWorkspaceProps {
  caseState: CaseState | null;
  activeQuestion: unknown; // retained for signature compatibility if needed, but unused
  onAnswerQuestion: (questionId: string, answer: string) => void;
  onDismissQuestion: () => void;
  onSetActiveQuestion: (question: unknown) => void;
}

export function AnalysisWorkspace({ caseState }: AnalysisWorkspaceProps) {
  const [tab, setTab] = useState<Tab>("Overview");

  if (!caseState) {
    return (
      <section className="rounded-xl border border-border-subtle bg-surface-base/50 p-10 text-center">
        <Scales className="mx-auto h-10 w-10 text-text-muted/30 mb-3" aria-hidden="true" />
        <p className="text-sm text-text-muted">Your structured case analysis will appear here after you begin.</p>
      </section>
    );
  }

  return (
    <section className="rounded-xl border border-border-default bg-surface-base overflow-hidden">
      <div className="border-b border-border-subtle px-5 pt-5 pb-0 bg-surface-raised/30">
        <div className="mt-2 -mb-px flex gap-4 overflow-auto scrollbar-hide">
          {tabs.map((item) => (
            <button
              key={item.id}
              onClick={() => setTab(item.id as Tab)}
              className={`border-b-2 px-1 py-3 text-sm font-medium transition whitespace-nowrap flex items-center gap-2 ${
                tab === item.id
                  ? "border-accent-brass text-accent-brass"
                  : "border-transparent text-text-muted hover:text-text-primary"
              }`}
            >
              <item.icon weight={tab === item.id ? "fill" : "regular"} />
              {item.label}
            </button>
          ))}
        </div>
      </div>

      <div className="p-6">
        <TabContent tab={tab} caseState={caseState} />
      </div>
    </section>
  );
}

function TabContent({ tab, caseState }: { tab: Tab; caseState: CaseState }) {
  if (tab === "Overview") {
    // Generate derived summaries for the overview
    const supports = (caseState.legal_arguments ?? []).filter(a => a.side === "primary");
    const weakens = (caseState.legal_arguments ?? []).filter(a => a.side === "opposing");
    const laws = (caseState.retrieved_authorities ?? []).slice(0, 3);
    
    return (
      <div className="space-y-10">
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-[0.2em] text-text-muted mb-2">Preliminary Case View</h3>
          <p className="text-lg leading-relaxed text-text-primary">{caseState.case_summary}</p>
        </div>

        <div className="grid md:grid-cols-2 gap-6">
          <div className="bg-semantic-success/5 border border-semantic-success/20 rounded-xl p-5">
            <h4 className="flex items-center gap-2 text-sm font-semibold text-semantic-success mb-4">
              <CheckCircle weight="fill" /> What supports your position
            </h4>
            <ul className="space-y-3">
              {supports.length > 0 ? supports.slice(0, 3).map(a => (
                <li key={a.id} className="text-sm text-text-secondary leading-relaxed border-l-2 border-semantic-success/30 pl-3">{a.claim}</li>
              )) : (
                <li className="text-sm text-text-muted">No supporting arguments established yet.</li>
              )}
            </ul>
          </div>

          <div className="bg-semantic-missing/5 border border-semantic-missing/20 rounded-xl p-5">
            <h4 className="flex items-center gap-2 text-sm font-semibold text-semantic-missing mb-4">
              <Warning weight="fill" /> What weakens it / is unclear
            </h4>
            <ul className="space-y-3">
              {weakens.length > 0 ? weakens.slice(0, 3).map(a => (
                <li key={a.id} className="text-sm text-text-secondary leading-relaxed border-l-2 border-semantic-missing/30 pl-3">{a.claim}</li>
              )) : (
                <li className="text-sm text-text-muted">No opposing arguments established yet.</li>
              )}
              {(caseState.material_fact_analyses ?? []).map(m => (
                <li key={m.id} className="text-sm text-text-secondary leading-relaxed border-l-2 border-semantic-missing/30 pl-3">{m.description}</li>
              ))}
            </ul>
          </div>
        </div>

        <div>
          <h4 className="flex items-center gap-2 text-sm font-semibold text-semantic-info mb-4">
            <Gavel weight="fill" /> Relevant Law
          </h4>
          <div className="space-y-3">
            {laws.length > 0 ? laws.map(l => (
              <div key={l.id} className="bg-surface-raised/50 border border-border-subtle rounded-lg p-4">
                <p className="text-sm font-medium text-text-primary">{l.citation ?? l.title}</p>
                <p className="text-xs text-text-muted mt-1">{l.provenance}</p>
              </div>
            )) : (
              <p className="text-sm text-text-muted">Legal research is pending or incomplete.</p>
            )}
          </div>
        </div>
        
        <div>
           <h4 className="flex items-center gap-2 text-sm font-semibold text-text-primary mb-4">
             <MagnifyingGlassMinus weight="fill" /> Still needs research (Gaps)
           </h4>
           <div className="space-y-3">
             {caseState.research_gaps && caseState.research_gaps.length > 0 ? caseState.research_gaps.map(g => (
               <div key={g.id} className="border-l-2 border-border-default pl-3">
                 <p className="text-sm text-text-secondary">{g.description}</p>
               </div>
             )) : (
               <p className="text-sm text-text-muted">No identified research gaps.</p>
             )}
           </div>
        </div>
      </div>
    );
  }

  if (tab === "Facts") {
    return (
      <div className="space-y-3">
        {(caseState.established_facts ?? []).map((fact, index) => (
          <article key={fact.id} className="border-l-2 border-border-default pl-4 py-3 bg-surface-raised/50">
            <div className="flex items-start gap-3">
              <span className="flex-shrink-0 text-xs font-semibold text-text-muted w-8 text-right">{String(index + 1).padStart(2, "0")}</span>
              <div className="flex-1 min-w-0">
                <p className="text-sm leading-6 text-text-primary">{fact.statement}</p>
                <p className="mt-1.5 text-xs text-text-muted">Stated in the case description</p>
              </div>
            </div>
          </article>
        ))}
        {(caseState.disputed_facts ?? []).length > 0 && (
          <p className="text-sm text-text-muted">Disputed facts are shown separately when identified.</p>
        )}
        {(caseState.established_facts ?? []).length === 0 && (
          <Empty text="No facts have been extracted yet." />
        )}
      </div>
    );
  }

  if (tab === "Issues") {
    return (
      <div className="space-y-3">
        {(caseState.legal_issues ?? []).length ? (
          (caseState.legal_issues ?? []).map((issue) => {
            const analysis = caseState.issue_analyses?.find((item) => item.issue_id === issue.id);
            return (
              <article key={issue.id} className="border-l-2 border-semantic-info/30 pl-4 py-3 bg-semantic-info/5">
                <p className="text-sm font-semibold text-semantic-info">Potential {issue.category}</p>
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
        {(caseState.legal_issues ?? []).map((issue) => {
          const argumentsForIssue = (caseState.legal_arguments ?? [])?.filter((item) => item.issue_id === issue.id) ?? [];
          return (
            <article key={issue.id} className="border border-border-subtle bg-surface-raised/50 rounded-xl p-4">
              <p className="text-sm font-semibold text-text-primary">{issue.category}</p>
              {argumentsForIssue.map((item) => (
                <div key={item.id} className="mt-3 border-l-2 border-border-subtle pl-3">
                  <p className="text-xs font-semibold uppercase tracking-wide text-accent-brass">
                    {item.side === "primary" ? "Primary interpretation" : "Opposing interpretation"}
                  </p>
                  <p className="mt-1 text-sm leading-6 text-text-secondary">{item.claim}</p>
                  {((item.unresolved_dependencies ?? [])?.length ?? 0) > 0 && (
                    <p className="mt-2 text-xs text-semantic-missing">Fact that could change the assessment: {(item.unresolved_dependencies ?? []).join(" · ")}</p>
                  )}
                </div>
              ))}
            </article>
          );
        })}
        {((caseState.material_fact_analyses ?? [])?.length ?? 0) > 0 && (
          <article className="border border-semantic-missing/30 bg-semantic-missing/5 rounded-xl p-4">
            <p className="text-sm font-semibold text-semantic-missing">Key uncertainties</p>
            {(caseState.material_fact_analyses ?? []).map((item) => (
              <p key={item.id} className="mt-2 text-sm text-text-secondary">
                {item.description} <span className="text-xs text-semantic-missing">· {item.materiality}</span>
              </p>
            ))}
          </article>
        )}
        {caseState.contradictions?.map((item) => (
          <article key={item.id} className="border border-semantic-error/30 bg-semantic-error/5 rounded-xl p-4">
            <p className="text-sm font-medium text-semantic-error">Potential inconsistency</p>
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
            <article key={item.id} className="border-l-2 border-semantic-info/30 pl-4 py-3 bg-semantic-info/5">
              <p className="text-sm font-semibold text-semantic-info">{item.title}</p>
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
                  <p className="mt-0.5 text-text-secondary">{(item.new_questions ?? []).join(" ")}</p>
                </div>
                <p className="text-xs text-semantic-info">Authority: {(item.authority_ids ?? []).join(", ")}</p>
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
        {(caseState.evidence ?? []).length ? (
          (caseState.evidence ?? []).map((item) => (
            <article key={item.id} className="border-l-2 border-accent-brass/30 pl-4 py-3 bg-accent-brass/5">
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

  if (tab === "Sources") {
    if (!(caseState.retrieved_authorities ?? [])?.length) {
      return (
        <div className="rounded-xl border border-dashed border-border-subtle bg-surface-base/50 p-8">
          <Scales className="mx-auto h-10 w-10 text-text-muted/30 mb-3" aria-hidden="true" />
          <p className="text-sm font-medium text-text-secondary">Authoritative legal research has not yet been run.</p>
          <p className="mt-2 text-sm leading-6 text-text-muted">This workspace never fabricates statutes, cases, or citations.</p>
        </div>
      );
    }
  
    return (
      <div className="space-y-3">
        {(caseState.retrieved_authorities ?? []).map((source) => (
          <article key={source.id} className="border-l-2 border-semantic-statute/30 pl-4 py-3 bg-surface-raised/50" style={{ borderLeftColor: source.source_type === "case_law" ? "var(--color-semantic-info)" : "var(--color-semantic-success)" }}>
            <p className="text-sm font-medium text-text-primary">{source.citation ?? source.title}</p>
            <p className="mt-2 text-xs text-text-muted">Authoritative source · {source.provenance}</p>
            <a className="mt-3 inline-block text-xs font-medium text-accent-brass hover:text-accent-brass-light" href={source.provenance} target="_blank" rel="noreferrer">
              View official source
            </a>
          </article>
        ))}
      </div>
    );
  }
  
  return null;
}

function Empty({ text }: { text: string }) {
  return (
    <div className="rounded-xl border border-dashed border-border-subtle bg-surface-base/50 p-8 text-center">
      <Info className="mx-auto h-8 w-8 text-text-muted/30 mb-2" aria-hidden="true" />
      <p className="text-sm text-text-muted">{text}</p>
    </div>
  );
}
