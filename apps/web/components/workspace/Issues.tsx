import type { CaseState } from "@/lib/types";
import { Scales, ShieldCheck, WarningCircle, CheckCircle } from "@phosphor-icons/react";
import { useSourceInspector, authorityToSource } from "./SourceInspector";

export function Issues({ caseState }: { caseState: CaseState }) {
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
      <h2 className="font-display text-xl font-medium mb-6">Legal Issues</h2>

      {issues.length === 0 ? (
        <div className="p-12 text-center text-text-muted border border-border-subtle rounded-lg">
          <p>No legal issues have been analyzed yet.</p>
        </div>
      ) : (
        <div className="flex flex-col gap-8">
          {issues.map(issue => (
            <div key={issue.issue_id} className="border border-border-subtle rounded-lg bg-surface-base overflow-hidden">
              <div className="bg-surface-raised border-b border-border-subtle p-5">
                <div className="flex justify-between items-start mb-3">
                  <h3 className="text-lg font-medium text-text-primary flex items-center gap-2">
                    <Scales className="text-accent-brass" /> {issue.issue}
                  </h3>
                  <span className={`px-2.5 py-1 text-[11px] font-bold uppercase tracking-widest rounded-full ${
                    issue.preliminary_assessment.toLowerCase().includes("favorable") || issue.preliminary_assessment.toLowerCase().includes("strong")
                      ? "bg-semantic-success/10 text-semantic-success border border-semantic-success/20"
                      : "bg-surface-base text-text-secondary border border-border-subtle"
                  }`}>
                    Assessment state
                  </span>
                </div>
                <p className="text-sm text-text-secondary leading-relaxed">{issue.preliminary_assessment}</p>
              </div>

              <div className="p-5 grid md:grid-cols-2 gap-6">
                <div>
                  <h4 className="text-xs font-bold text-text-muted uppercase tracking-wider mb-3">Requirements / Principles</h4>
                  <ul className="space-y-2">
                    {issue.applicable_principles?.map((p, idx) => (
                      <li key={idx} className="text-sm text-text-secondary flex items-start gap-2">
                        <span className="text-border-default mt-1">•</span>
                        <span>{p}</span>
                      </li>
                    )) || <li className="text-sm text-text-muted italic">None identified</li>}
                  </ul>
                </div>

                <div>
                  <h4 className="text-xs font-bold text-text-muted uppercase tracking-wider mb-3">Factual Dependencies</h4>
                  <ul className="space-y-2">
                    {issue.supporting_facts?.map((f, idx) => (
                      <li key={idx} className="text-sm text-text-secondary flex items-start gap-2">
                        <CheckCircle className="text-semantic-success mt-0.5 shrink-0" />
                        <span>{f}</span>
                      </li>
                    ))}
                    {issue.adverse_facts?.map((f, idx) => (
                      <li key={idx} className="text-sm text-text-secondary flex items-start gap-2">
                        <ShieldCheck className="text-semantic-error mt-0.5 shrink-0" />
                        <span>{f}</span>
                      </li>
                    ))}
                    {issue.unresolved_facts?.map((f, idx) => (
                      <li key={idx} className="text-sm text-text-secondary flex items-start gap-2">
                        <WarningCircle className="text-semantic-warning mt-0.5 shrink-0" />
                        <span>{f}</span>
                      </li>
                    ))}
                    {(!issue.supporting_facts?.length && !issue.adverse_facts?.length && !issue.unresolved_facts?.length) && (
                      <li className="text-sm text-text-muted italic">No specific facts mapped</li>
                    )}
                  </ul>
                </div>
              </div>

              <div className="bg-shell-secondary-alt border-t border-border-subtle p-5 grid md:grid-cols-2 gap-6">
                <div>
                  <h4 className="text-xs font-bold text-text-muted uppercase tracking-wider mb-3">Authority Support</h4>
                  <ul className="space-y-3">
                    {issue.authority_support?.map((auth, idx) => (
                      <li key={idx} className="text-sm">
                        <button 
                          onClick={() => openSupport(auth)}
                          className="text-left hover:bg-surface-raised p-1 -ml-1 rounded transition-colors w-full group"
                        >
                          <div className="font-medium text-text-primary group-hover:text-accent-brass transition-colors">{auth.citation_labels.join(', ')}</div>
                          <div className="text-text-secondary mt-0.5 text-xs">{auth.proposition}</div>
                        </button>
                      </li>
                    )) || <li className="text-sm text-text-muted italic">No authorities retrieved</li>}
                  </ul>
                </div>

                <div>
                  <h4 className="text-xs font-bold text-text-muted uppercase tracking-wider mb-3">Research Gaps</h4>
                  <ul className="space-y-2">
                    {issue.research_gaps?.map((gap, idx) => (
                      <li key={idx} className="text-sm text-text-secondary flex items-start gap-2">
                        <span className="text-border-default mt-1">•</span>
                        <span>{gap}</span>
                      </li>
                    )) || (
                      <li className="text-sm text-text-muted italic">No gaps identified</li>
                    )}
                  </ul>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
