import { useState } from "react";
import { ClarificationBatch } from "../clarification-batch";
import { CaseComposer } from "../case-composer";
import type { CaseState, StreamEvent } from "@/lib/api";
import { submitClarification } from "@/lib/api";
import { useSourceInspector } from "./SourceInspector";

export function Overview({ 
  caseId, caseState, analyzing, events, onReload 
}: { 
  caseId: string, caseState: CaseState, analyzing: boolean, events: StreamEvent[], onReload: () => void 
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
      
      {/* 1. Required Clarifications */}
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
        <section className="bg-surface-raised border border-border-subtle rounded-xl p-6">
          <h2 className="font-display text-lg font-medium mb-3 text-accent-brass">Preliminary Assessment</h2>
          <div className="prose prose-invert max-w-none text-text-secondary leading-relaxed">
            {caseState.case_summary}
          </div>
        </section>
      )}

      {/* Original Intake */}
      {caseState.raw_intake && (
        <section>
          <h2 className="font-display text-xl font-medium mb-4">Original Intake</h2>
          <div className="text-text-secondary leading-relaxed bg-surface-base p-6 rounded-xl border border-border-subtle">
            {caseState.raw_intake}
          </div>
        </section>
      )}

      {/* 3 & 4. Supports / Weakens */}
      <div className="grid md:grid-cols-2 gap-6">
        <section className="border border-border-subtle rounded-xl p-5 bg-shell-secondary-alt">
          <h3 className="font-display text-md font-medium mb-4 text-semantic-success">Supports the Position</h3>
          {supports.length ? (
            <ul className="space-y-3">
              {supports.map(arg => (
                <li key={arg.id} className="text-sm">
                  <span className="font-medium text-text-primary">{arg.claim}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-text-muted">No supporting arguments identified.</p>
          )}
        </section>

        <section className="border border-border-subtle rounded-xl p-5 bg-shell-secondary-alt">
          <h3 className="font-display text-md font-medium mb-4 text-semantic-error">Weakens or Uncertain</h3>
          {weakens.length ? (
            <ul className="space-y-3">
              {weakens.map(arg => (
                <li key={arg.id} className="text-sm">
                  <span className="font-medium text-text-primary">{arg.claim}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-text-muted">No weakening arguments identified.</p>
          )}
        </section>
      </div>

      {/* 5 & 6. Relevant Law / Precedent */}
      <div className="grid md:grid-cols-2 gap-6">
        <section>
          <h2 className="font-display text-lg font-medium mb-4">Relevant Law</h2>
          <div className="rounded-xl border border-border-subtle divide-y divide-border-subtle bg-surface-base">
            {statutes.length ? (
              statutes.map(auth => (
                <button 
                  key={auth.id} 
                  className="w-full text-left p-4 hover:bg-surface-raised transition-colors focus:outline-none focus:bg-surface-raised"
                  onClick={() => inspectSource({ type: "legal", id: auth.id, title: auth.title, citation: auth.citation, snippet: auth.provenance })}
                >
                  <div className="font-medium text-sm text-text-primary">{auth.citation || auth.title}</div>
                  <div className="mt-1 text-xs text-text-secondary line-clamp-2">{auth.title !== auth.citation ? auth.title : ""}</div>
                </button>
              ))
            ) : (
              <div className="p-6 text-center text-sm text-text-muted">No statutory law identified.</div>
            )}
          </div>
        </section>

        <section>
          <h2 className="font-display text-lg font-medium mb-4">Relevant Precedent</h2>
          <div className="rounded-xl border border-border-subtle divide-y divide-border-subtle bg-surface-base">
            {precedents.length ? (
              precedents.map(auth => (
                <button 
                  key={auth.id} 
                  className="w-full text-left p-4 hover:bg-surface-raised transition-colors focus:outline-none focus:bg-surface-raised"
                  onClick={() => inspectSource({ type: "legal", id: auth.id, title: auth.title, citation: auth.citation, snippet: auth.provenance })}
                >
                  <div className="font-medium text-sm text-text-primary">{auth.title}</div>
                  <div className="mt-1 text-xs text-text-secondary">{auth.court || "Unknown Court"} {'\u2022'} {auth.decision_date || "Unknown Date"}</div>
                </button>
              ))
            ) : (
              <div className="p-6 text-center text-sm text-text-muted">No precedent identified.</div>
            )}
          </div>
        </section>
      </div>

      {/* 7. Missing Information */}
      <section>
        <h2 className="font-display text-lg font-medium mb-4">Missing Information</h2>
        {missingInfo.length ? (
          <div className="space-y-3">
            {missingInfo.map(info => (
              <div key={info.id} className="bg-surface-base border border-border-subtle border-dashed p-4 rounded-xl flex items-start gap-3">
                <span className="text-semantic-missing text-lg">?</span>
                <div>
                  <p className="text-sm font-medium text-text-primary">{info.question}</p>
                  <p className="text-xs text-text-muted mt-1">{info.reason}</p>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="p-6 text-center text-sm text-text-muted border border-border-subtle rounded-xl">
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
              <div key={turn.id} className="bg-surface-base border border-border-subtle p-5 rounded-xl">
                <h3 className="text-sm font-medium text-accent-brass mb-2">{turn.title}</h3>
                <p className="text-sm text-text-secondary">{turn.legal_impact}</p>
              </div>
            ))}
          </div>
        ) : (
          <div className="p-6 text-center text-sm text-text-muted border border-border-subtle rounded-xl">
            No scenario sensitivities identified.
          </div>
        )}
      </section>

      {/* 9. Research Status & 10. Research Activity */}
      {events.length > 0 && (
        <section>
          <div className="flex justify-between items-center mb-4">
            <h2 className="font-display text-lg font-medium">Research Activity</h2>
            <div className="text-xs text-text-muted uppercase tracking-wider bg-shell-secondary-alt px-3 py-1 rounded-full border border-border-subtle">
              Status: {analyzing ? "Analyzing" : "Complete"}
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
