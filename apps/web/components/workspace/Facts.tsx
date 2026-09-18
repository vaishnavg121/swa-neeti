import { useState } from "react";
import type { CaseState } from "@/lib/types";
import type { components } from "@/lib/api/generated";

type MaterialFact = components["schemas"]["MaterialFact"];
type FactVersion = components["schemas"]["FactVersion"];

export function Facts({ caseState }: { caseState: CaseState }) {
  const [expandedFacts, setExpandedFacts] = useState<Set<string>>(new Set());

  const toggleExpand = (id: string) => {
    setExpandedFacts(prev => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const getPresentationState = (fact: MaterialFact | FactVersion, isHistorical: boolean) => {
    if (isHistorical) return { label: "SUPERSEDED", color: "bg-border-subtle text-text-muted" };
    if ("status" in fact && fact.status === "disputed") return { label: "DISPUTED", color: "bg-semantic-error/10 text-semantic-error" };
    if ("status" in fact && fact.status === "missing") return { label: "UNKNOWN", color: "bg-semantic-warning/10 text-semantic-warning" };
    
    // Check if source looks like user intake or evidence
    const sourceLower = ("source_type" in fact ? fact.source_type : fact.source_text).toLowerCase();
    if (sourceLower.includes("intake") || sourceLower.includes("clarification") || sourceLower.includes("user")) {
      return { label: "USER_STATED", color: "bg-surface-raised text-text-secondary border border-border-subtle" };
    }
    
    return { label: "EVIDENCE_SUPPORTED", color: "bg-semantic-success/10 text-semantic-success" };
  };

  const facts = [
    ...(caseState.established_facts || []),
    ...(caseState.disputed_facts || []),
  ];

  // Also show missing facts as UNKNOWN
  const missing = caseState.missing_facts || [];

  return (
    <div className="p-6 max-w-4xl mx-auto pb-32">
      <h2 className="font-display text-xl font-medium mb-6">Factual Matrix</h2>
      
      <div className="flex flex-col gap-4">
        {facts.map(fact => {
          const versions = (caseState.fact_versions || []).filter(v => v.fact_id === fact.id);
          const isExpanded = expandedFacts.has(fact.id);
          const state = getPresentationState(fact, false);
          
          return (
            <div key={fact.id} className="border border-border-subtle rounded-lg bg-surface-base overflow-hidden">
              <div className="p-4 flex gap-4 items-start">
                <span className={`px-2 py-1 rounded text-[11px] font-bold tracking-widest shrink-0 ${state.color}`}>
                  {state.label}
                </span>
                <div className="flex-1">
                  <p className="text-[14px] font-medium text-text-primary mb-1">{fact.statement}</p>
                  <p className="text-[13px] text-text-muted">Source: {fact.source_text}</p>
                </div>
                {versions.length > 0 && (
                  <button 
                    onClick={() => toggleExpand(fact.id)}
                    className="text-xs text-accent-brass hover:underline shrink-0"
                  >
                    {isExpanded ? "Hide History" : `${versions.length} Previous Version${versions.length > 1 ? 's' : ''}`}
                  </button>
                )}
              </div>
              
              {isExpanded && versions.length > 0 && (
                <div className="bg-shell-secondary-alt border-t border-border-subtle p-4 flex flex-col gap-3">
                  <h4 className="text-xs font-semibold text-text-secondary uppercase tracking-wider mb-2">Revision History</h4>
                  {versions.map((v, idx) => (
                    <div key={v.version_id || idx} className="flex gap-4 items-start opacity-70">
                      <span className={`px-2 py-1 rounded text-[11px] font-bold tracking-widest shrink-0 ${getPresentationState(v, true).color}`}>
                        SUPERSEDED
                      </span>
                      <div>
                        <p className="text-sm text-text-secondary strike-through mb-1 line-through">{v.statement}</p>
                        <p className="text-[13px] text-text-muted">Source: {v.source_type}</p>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          );
        })}

        {missing.map(fact => {
          const state = { label: "UNKNOWN", color: "bg-semantic-warning/10 text-semantic-warning" };
          return (
            <div key={fact.id} className="border border-border-subtle border-dashed rounded-lg bg-surface-base/50 p-4 flex gap-4 items-start">
              <span className={`px-2 py-1 rounded text-[11px] font-bold tracking-widest shrink-0 ${state.color}`}>
                {state.label}
              </span>
              <div className="flex-1">
                <p className="text-[14px] font-medium text-text-primary mb-1">
                  {fact.question}
                </p>
                <p className="text-[13px] text-text-muted">Reason: {fact.reason}</p>
              </div>
            </div>
          );
        })}

        {facts.length === 0 && missing.length === 0 && (
          <div className="p-12 text-center text-text-muted border border-border-subtle rounded-lg">
            <p>No facts have been established or identified as missing yet.</p>
          </div>
        )}
      </div>
    </div>
  );
}
