import type { CaseState } from "@/lib/types";
import { Scales, Lightning, Shield } from "@phosphor-icons/react";

export function Arguments({ caseState }: { caseState: CaseState }) {
  const balanced = caseState.balanced_assessments || [];
  const args = caseState.legal_arguments || [];

  return (
    <div className="p-6 max-w-5xl mx-auto pb-32">
      <h2 className="font-display text-xl font-medium mb-6">Argument Mapping</h2>

      {balanced.length === 0 ? (
        <div className="p-12 text-center text-text-muted border border-border-subtle rounded-xl">
          <p>No balanced arguments have been developed yet.</p>
        </div>
      ) : (
        <div className="flex flex-col gap-8">
          {balanced.map(assessment => {
            const issueArgs = args.filter(a => a.issue_id === assessment.issue_id);
            const primaryArgs = issueArgs.filter(a => a.side === "primary");
            const opposingArgs = issueArgs.filter(a => a.side === "opposing");
            
            return (
              <div key={assessment.issue_id} className="border border-border-subtle rounded-xl bg-surface-base overflow-hidden">
                <div className="bg-surface-raised border-b border-border-subtle p-5">
                  <h3 className="text-lg font-medium text-text-primary mb-3">Issue Assessment</h3>
                  <p className="text-sm text-text-secondary leading-relaxed">{assessment.preliminary_assessment}</p>
                </div>
                
                <div className="grid md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-border-subtle">
                  {/* Primary Side */}
                  <div className="p-6 bg-semantic-success/5">
                    <h4 className="flex items-center gap-2 text-sm font-bold text-semantic-success uppercase tracking-wider mb-4">
                      <Shield weight="fill" /> Primary Position
                    </h4>
                    <p className="text-sm font-medium text-text-primary mb-5">{assessment.primary_theory}</p>
                    
                    {primaryArgs.length > 0 && (
                      <div className="space-y-4">
                        <h5 className="text-xs font-semibold text-text-muted">Specific Claims:</h5>
                        {primaryArgs.map(arg => (
                          <div key={arg.id} className="bg-surface-base border border-semantic-success/20 p-3 rounded-lg">
                            <p className="text-sm text-text-primary">{arg.claim}</p>
                            {arg.unresolved_dependencies && arg.unresolved_dependencies.length > 0 && (
                              <div className="mt-2 text-xs text-semantic-missing bg-semantic-missing/10 px-2 py-1 rounded inline-block">
                                Conditional: {arg.unresolved_dependencies[0]}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                  
                  {/* Opposing Side */}
                  <div className="p-6 bg-semantic-error/5">
                    <h4 className="flex items-center gap-2 text-sm font-bold text-semantic-error uppercase tracking-wider mb-4">
                      <Lightning weight="fill" /> Counterargument
                    </h4>
                    <p className="text-sm font-medium text-text-primary mb-5">{assessment.opposing_theory}</p>
                    
                    {opposingArgs.length > 0 && (
                      <div className="space-y-4">
                        <h5 className="text-xs font-semibold text-text-muted">Specific Claims:</h5>
                        {opposingArgs.map(arg => (
                          <div key={arg.id} className="bg-surface-base border border-semantic-error/20 p-3 rounded-lg">
                            <p className="text-sm text-text-primary">{arg.claim}</p>
                            {arg.unresolved_dependencies && arg.unresolved_dependencies.length > 0 && (
                              <div className="mt-2 text-xs text-semantic-missing bg-semantic-missing/10 px-2 py-1 rounded inline-block">
                                Conditional: {arg.unresolved_dependencies[0]}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
                
                {/* Rebuttals / Weakening Points */}
                {(assessment.strongest_weakening_points?.length || 0) > 0 && (
                  <div className="p-5 border-t border-border-subtle bg-shell-secondary-alt">
                    <h4 className="text-xs font-bold text-text-muted uppercase tracking-wider mb-3">Key Vulnerabilities & Rebuttals</h4>
                    <ul className="space-y-2">
                      {assessment.strongest_weakening_points?.map((pt, idx) => (
                        <li key={idx} className="text-sm text-text-secondary flex items-start gap-2">
                          <span className="text-semantic-error mt-1">•</span>
                          <span>{pt}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
