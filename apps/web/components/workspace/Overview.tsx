import { useState } from "react";
import { ClarificationBatch } from "../clarification-batch";
import { CaseComposer } from "../case-composer";
import type { CaseState, StreamEvent } from "@/lib/api";
import { submitClarification } from "@/lib/api";
import { useSourceInspector } from "./SourceInspector";

export function Overview({ 
  caseId, caseState, analyzing, events, onReload, onRetry
}: { 
  caseId: string, caseState: CaseState, analyzing: boolean, events: StreamEvent[], onReload: () => void, onRetry: () => void
}) {
  const { inspectSource } = useSourceInspector();
  const [submitting, setSubmitting] = useState(false);
  if (!caseState) return null;

  const args = caseState.legal_arguments || [];
  const supports = args.filter(a => a.side === "primary");
  const weakens = args.filter(a => a.side === "opposing");
  
  const authorities = caseState.retrieved_authorities || [];
  const statutes = authorities.filter(a => a.source_type === "statute" || !a.judgment_id);
  const precedents = authorities.filter(a => a.judgment_id);

  const missingInfo = caseState.missing_facts || [];
  const caseTurns = caseState.case_turn_scenarios || [];

  return (
    <div className="flex flex-col gap-10 p-6 max-w-5xl mx-auto pb-32">
      
      {caseState.status === "failed" && (
        <section className="bg-semantic-error/10 border-l-4 border-semantic-error p-6 rounded-r-lg">
          <h2 className="font-display text-lg font-medium text-semantic-error mb-2">Research could not be completed</h2>
          <p className="text-sm text-text-secondary mb-4">
            The inference provider did not respond within the allowed time or experienced an error. Your case information is saved.
          </p>
          <button 
            onClick={onRetry}
            disabled={analyzing}
            className="px-4 py-2 bg-semantic-error text-white text-sm font-medium rounded hover:bg-semantic-error/90 disabled:opacity-50 transition-colors"
          >
            Retry analysis
          </button>
        </section>
      )}

      {caseState.status !== "failed" && ( <>
        {/* 1. Case Status / Next Action */}
      {(caseState.status === "needs_clarification" || caseState.status === "draft") && (
        <section className="scroll-mt-6">
          <h2 className="font-display text-xl font-medium mb-4 flex items-center gap-2">
            <span className="text-semantic-missing">?</span> Required Clarifications
          </h2>
          <ClarificationBatch 
            questions={caseState.research_questions?.map(q => ({
              ...q,
              reason: "Required for analysis",
              materiality: "high" as const
            })) || []}
            loading={submitting}
            onSubmitBatch={async (answers) => {
              setSubmitting(true);
              try {
                for (const ans of answers) {
                  await submitClarification(caseId, ans.questionId, ans.answer, ans.idempotencyKey);
                }
                onReload();
              } catch (err) {
                console.error(err);
              } finally {
                setSubmitting(false);
              }
            }}
          />
        </section>
      )}

      {/* Follow-up Composer */}
      {caseState.status === "analyzed" && (
        <section>
          <CaseComposer
            caseId={caseState.case_id!}
            loading={analyzing}
            activeQuestion={null}
            onSubmit={onReload}
            onClearActiveQuestion={() => {}}
          />
        </section>
      )}

      {/* 2. Preliminary Assessment */}
      {caseState.case_summary && (
        <section className="bg-surface-base border border-border-default rounded-lg p-6 relative overflow-hidden">
          <div className="absolute top-0 left-0 w-1 h-full bg-accent-brass opacity-50"></div>
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-display text-xl font-medium text-text-primary">Preliminary Assessment</h2>
            <span className="text-[11px] font-mono uppercase tracking-widest text-accent-brass/80 bg-accent-brass/10 px-2.5 py-1 rounded-sm border border-accent-brass/20">
              Source-Grounded
            </span>
          </div>
          <div className="prose prose-invert prose-p:text-text-secondary prose-p:leading-relaxed prose-p:text-[15px] prose-width">
            {caseState.case_summary}
          </div>
        </section>
      )}

      {/* Original Intake (Collapsed) */}
      {caseState.raw_intake && (
        <section className="border border-border-subtle rounded-lg bg-shell-secondary-alt overflow-hidden">
          <details className="group">
            <summary className="cursor-pointer px-4 py-3 text-sm font-medium text-text-secondary hover:text-text-primary flex items-center justify-between list-none">
              View Original Intake
              <span className="text-text-muted group-open:rotate-180 transition-transform">▼</span>
            </summary>
            <div className="px-4 pb-4 pt-1 text-sm text-text-muted leading-relaxed border-t border-border-subtle mt-2">
              {caseState.raw_intake}
            </div>
          </details>
        </section>
      )}

      {/* 3 & 4. Supports / Weakens */}
      <div className="grid md:grid-cols-2 gap-6">
        <section className="border-t-2 border-semantic-success/30 pt-4">
          <h3 className="font-display text-lg font-medium mb-4 text-text-primary flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-semantic-success"></span>
            Supports the Position
          </h3>
          {supports.length ? (
            <ul className="space-y-4">
              {supports.map(arg => (
                <li key={arg.id} className="text-[14px] leading-relaxed text-text-secondary">
                  {arg.claim}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-[14px] text-text-muted">No supporting arguments identified.</p>
          )}
        </section>

        <section className="border-t-2 border-semantic-error/30 pt-4">
          <h3 className="font-display text-lg font-medium mb-4 text-text-primary flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-semantic-error"></span>
            Weakens or Uncertain
          </h3>
          {weakens.length ? (
            <ul className="space-y-4">
              {weakens.map(arg => (
                <li key={arg.id} className="text-[14px] leading-relaxed text-text-secondary">
                  {arg.claim}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-[14px] text-text-muted">No weakening arguments identified.</p>
          )}
        </section>
      </div>

      {/* 5 & 6. Relevant Law / Precedent */}
      <div className="grid md:grid-cols-2 gap-6">
        <section>
          <h2 className="font-display text-lg font-medium mb-4 pb-2 border-b border-border-subtle">Relevant Law</h2>
          <div className="flex flex-col gap-2">
            {statutes.length ? (
              statutes.map(auth => (
                <button 
                  key={auth.id} 
                  className="w-full text-left p-3 rounded-lg hover:bg-surface-raised transition-colors focus-visible-ring group border border-transparent hover:border-border-subtle"
                  onClick={() => inspectSource({ type: "legal", id: auth.id, title: auth.title, citation: auth.citation, snippet: auth.provenance })}
                >
                  <div className="font-medium text-[14px] text-text-primary group-hover:text-accent-brass transition-colors">{auth.citation || auth.title}</div>
                  <div className="mt-1 text-[13px] text-text-secondary line-clamp-2 leading-relaxed">{auth.title !== auth.citation ? auth.title : ""}</div>
                </button>
              ))
            ) : (
              <div className="py-4 text-[14px] text-text-muted italic">No statutory law identified.</div>
            )}
          </div>
        </section>

        <section>
          <h2 className="font-display text-lg font-medium mb-4 pb-2 border-b border-border-subtle">Relevant Precedent</h2>
          <div className="flex flex-col gap-2">
            {precedents.length ? (
              precedents.map(auth => (
                <button 
                  key={auth.id} 
                  className="w-full text-left p-3 rounded-lg hover:bg-surface-raised transition-colors focus-visible-ring group border border-transparent hover:border-border-subtle"
                  onClick={() => inspectSource({ type: "legal", id: auth.id, title: auth.title, citation: auth.citation, snippet: auth.provenance })}
                >
                  <div className="font-medium text-[14px] text-text-primary group-hover:text-accent-brass transition-colors leading-snug">{auth.title}</div>
                  <div className="mt-1.5 text-[12px] text-text-muted font-mono">{auth.court || "Unknown Court"} {'\u2022'} {auth.decision_date || "Unknown Date"}</div>
                </button>
              ))
            ) : (
              <div className="py-4 text-[14px] text-text-muted italic">No precedent identified.</div>
            )}
          </div>
        </section>
      </div>

      {/* 7. Missing Information */}
      <section>
        <h2 className="font-display text-lg font-medium mb-4">Missing Information</h2>
        {missingInfo.length ? (
          <div className="grid gap-3">
            {missingInfo.map(info => (
              <div key={info.id} className="bg-surface-base border-l-2 border-semantic-warning p-4 rounded-r-lg flex flex-col md:flex-row md:items-start justify-between gap-4">
                <div>
                  <p className="text-[14px] font-medium text-text-primary mb-1">{info.question}</p>
                  <p className="text-[13px] text-text-muted leading-relaxed">{info.reason}</p>
                </div>
                <button 
                  className="shrink-0 text-[12px] font-medium text-semantic-warning hover:text-accent-brass-light transition-colors whitespace-nowrap self-start focus-visible-ring px-2 py-1 -mr-2"
                  onClick={() => document.querySelector('textarea')?.focus()}
                >
                  Provide Info →
                </button>
              </div>
            ))}
          </div>
        ) : (
          <div className="p-4 text-[14px] text-text-muted border border-border-subtle border-dashed rounded-lg">
            No critical missing information identified.
          </div>
        )}
      </section>

      {/* 8. What Could Change Assessment */}
      <section>
        <h2 className="font-display text-lg font-medium mb-4">What Could Change the Assessment</h2>
        {caseTurns.length ? (
          <div className="space-y-4">
            {caseTurns.map(turn => (
              <div key={turn.id} className="bg-surface-base border border-border-subtle p-5 rounded-lg">
                <h3 className="text-sm font-medium text-accent-brass mb-2">{turn.title}</h3>
                <p className="text-sm text-text-secondary">{turn.legal_impact}</p>
              </div>
            ))}
          </div>
        ) : (
          <div className="p-6 text-center text-sm text-text-muted border border-border-subtle rounded-lg">
            No scenario sensitivities identified.
          </div>
        )}
      </section>

              </>
      )}
      {/* 9. Research Status & 10. Research Activity */}
      {events.length > 0 && (
        <section>
          <div className="flex justify-between items-center mb-4">
            <h2 className="font-display text-lg font-medium">Research Activity</h2>
            <div className="text-xs text-text-muted uppercase tracking-wider bg-shell-secondary-alt px-3 py-1 rounded-full border border-border-subtle">
              Status: {analyzing ? "Analyzing" : (caseState.status as string) === "failed" ? "Failed" : (caseState.status as string) === "interrupted" ? "Interrupted" : (caseState.status as string) === "partial" ? "Partial" : caseState.status === "needs_clarification" ? "Needs Information" : "Complete"}
            </div>
          </div>
          <div className="bg-shell-bg border border-border-subtle rounded-lg p-4 font-mono text-xs text-text-secondary h-48 overflow-y-auto flex flex-col gap-2">
            {events
              // Deduplicate and filter out internal provider/CoT events
              .filter(e => e.type !== "internal" && !e.title.toLowerCase().includes("provider"))
              .map((e, idx) => (
              <div key={idx} className="flex gap-4">
                <span className="text-text-muted shrink-0">{new Date(e.timestamp).toLocaleTimeString()}</span>
                <span>{e.title}: {e.summary}</span>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

