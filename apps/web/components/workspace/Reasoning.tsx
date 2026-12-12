import type { CaseState } from "@/lib/types";
import { TreeStructure, ArrowRight, BookOpen, CheckCircle, WarningCircle } from "@phosphor-icons/react";
import { useSourceInspector, authorityToSource } from "./SourceInspector";

export function Reasoning({ caseState }: { caseState: CaseState }) {
  const issues = caseState.issue_analyses || [];
  const { inspectSource } = useSourceInspector();
  const authorityById = new Map((caseState.retrieved_authorities ?? []).map((a) => [a.id, a]));
  const openSupport = (auth: { chunk_ids: string[]; citation_labels: string[]; proposition: string }) => {
    const authority = auth.chunk_ids.map((id) => authorityById.get(id)).find(Boolean);
    if (authority) inspectSource(authorityToSource(authority));
    else inspectSource({ type: "legal", id: auth.citation_labels.join(", "), title: auth.citation_labels.join(", "), snippet: null });
  };

  return (
    <div className="p-6 max-w-5xl mx-auto pb-32">
      <h2 className="font-display text-xl font-medium mb-6">Reasoning Graph</h2>
      
      <div className="mb-6 bg-shell-secondary-alt border border-border-subtle p-4 rounded-lg flex items-center justify-between">
         <p className="text-sm text-text-muted">Issue-Centered Reasoning Chains derived deterministically from canonical state.</p>
         <div className="flex gap-4">
             <div className="flex items-center gap-1.5 text-xs text-text-muted"><CheckCircle className="text-semantic-success"/> Supports</div>
             <div className="flex items-center gap-1.5 text-xs text-text-muted"><WarningCircle className="text-semantic-error"/> Adversarial</div>
             <div className="flex items-center gap-1.5 text-xs text-text-muted"><BookOpen className="text-accent-brass"/> Authority</div>
         </div>
      </div>

      {issues.length === 0 ? (
        <div className="p-12 text-center text-text-muted border border-border-subtle rounded-lg">
          <p>No reasoning data available.</p>
        </div>
      ) : (
        <div className="flex flex-col gap-10">
          {issues.map(issue => (
            <div key={issue.issue_id} className="border border-border-subtle rounded-lg bg-surface-base overflow-hidden flex flex-col">
               <div className="bg-surface-raised border-b border-border-subtle p-5">
                 <h3 className="text-lg font-medium text-text-primary flex items-center gap-2">
                    <TreeStructure className="text-accent-brass" /> {issue.issue}
                 </h3>
                 <p className="text-sm text-text-secondary leading-relaxed mt-2">{issue.preliminary_assessment}</p>
               </div>
               
               <div className="p-5 flex flex-col gap-6">
                 
                 {/* Factual Chain */}
                 <div className="flex gap-4 items-start">
                    <div className="w-8 shrink-0 flex justify-center py-2"><div className="w-0.5 h-full bg-border-subtle"></div></div>
                    <div className="flex-1 space-y-3">
                       <h4 className="text-xs font-bold text-text-muted uppercase tracking-wider">Factual Dependencies</h4>
                       <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                          {issue.supporting_facts?.map((f, i) => (
                             <button key={`sup-${i}`} onClick={() => inspectSource({ type: "fact", id: `fact-${i}`, title: "Factual Support", snippet: f })} className="text-left bg-surface-raised border border-border-subtle p-3 rounded hover:border-semantic-success/50 transition-colors">
                               <div className="flex items-start gap-2">
                                  <CheckCircle className="text-semantic-success mt-0.5 shrink-0" />
                                  <span className="text-sm text-text-primary">{f}</span>
                               </div>
                             </button>
                          ))}
                          {issue.adverse_facts?.map((f, i) => (
                             <button key={`adv-${i}`} onClick={() => inspectSource({ type: "fact", id: `adv-fact-${i}`, title: "Adverse Fact", snippet: f })} className="text-left bg-surface-raised border border-border-subtle p-3 rounded hover:border-semantic-error/50 transition-colors">
                               <div className="flex items-start gap-2">
                                  <WarningCircle className="text-semantic-error mt-0.5 shrink-0" />
                                  <span className="text-sm text-text-primary">{f}</span>
                               </div>
                             </button>
                          ))}
                       </div>
                    </div>
                 </div>

                 {/* Argumentative Chain */}
                 <div className="flex gap-4 items-start">
                    <div className="w-8 shrink-0 flex justify-center py-2"><div className="w-0.5 h-full bg-border-subtle"></div></div>
                    <div className="flex-1 space-y-3">
                       <h4 className="text-xs font-bold text-text-muted uppercase tracking-wider">Applied Precedents</h4>
                       <div className="grid grid-cols-1 gap-3">
                          {issue.authority_support?.map((auth, i) => (
                             <button key={`auth-${i}`} onClick={() => openSupport(auth)} className="text-left bg-surface-raised border border-border-subtle p-3 rounded hover:border-accent-brass transition-colors flex items-center justify-between">
                               <div className="flex items-start gap-2">
                                  <BookOpen className="text-accent-brass mt-0.5 shrink-0" />
                                  <div>
                                    <div className="text-sm text-text-primary font-medium">{auth.citation_labels.join(', ')}</div>
                                    <div className="text-sm text-text-secondary mt-1">{auth.proposition}</div>
                                  </div>
                               </div>
                               <ArrowRight className="text-text-muted shrink-0 mx-2" />
                             </button>
                          ))}
                       </div>
                    </div>
                 </div>
                 
               </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
