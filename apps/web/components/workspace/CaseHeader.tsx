import type { CaseState } from "@/lib/types";

export function CaseHeader({ caseState, analyzing }: { caseState: CaseState, analyzing: boolean }) {
  // If we are actively analyzing, we should show "Analyzing..." instead of just the static state.
  // We can look at the raw state.status but also override it visually if analyzing=true.
  const isNeedsClarification = caseState.status === "needs_clarification" || caseState.research_status === "incomplete";
  
  let badgeText = "Analysis Ready";
  let badgeClasses = "bg-semantic-success/10 text-semantic-success border-semantic-success/20";
  
  if (analyzing) {
    badgeText = "Analyzing...";
    badgeClasses = "bg-accent-brass/10 text-accent-brass border-accent-brass/20 animate-pulse";
  } else if (caseState.status === "failed") {
    badgeText = "Analysis Failed";
    badgeClasses = "bg-semantic-error/10 text-semantic-error border-semantic-error/20";
  } else if (caseState.status === "draft") {
    badgeText = "Draft";
    badgeClasses = "bg-border-subtle/50 text-text-muted border-border-subtle";
  } else if (isNeedsClarification) {
    badgeText = "Needs Information";
    badgeClasses = "bg-semantic-warning/10 text-semantic-warning border-semantic-warning/20";
  }

  return (
    <header className="flex items-center justify-between px-6 py-4 border-b border-border-subtle bg-shell-bg/90 backdrop-blur-md sticky top-0 z-20">
      <div className="flex flex-col gap-1">
        <div className="flex items-center gap-3">
          <h1 className="font-display text-2xl font-medium tracking-tight">Case Workspace</h1>
          <span className={`text-[11px] font-semibold uppercase tracking-widest px-2.5 py-1 rounded-full border ${badgeClasses}`}>
            {badgeText}
          </span>
        </div>
        <div className="text-xs text-text-muted flex items-center gap-2">
          <span>{caseState.established_facts?.length || 0} Facts</span>
          <span className="w-1 h-1 rounded-full bg-border-default"></span>
          <span>{caseState.evidence?.length || 0} Documents</span>
          <span className="w-1 h-1 rounded-full bg-border-default"></span>
          <span>Last Updated {new Date().toLocaleTimeString()}</span>
        </div>
      </div>
      
      <div className="flex items-center gap-3">
        <button className="text-sm font-medium text-text-secondary hover:text-text-primary px-3 py-1.5 transition-colors">
          Share
        </button>
        <button className="text-sm font-medium bg-surface-raised border border-border-subtle text-text-primary px-4 py-1.5 rounded-base hover:border-accent-brass transition-colors">
          Export Report
        </button>
      </div>
    </header>
  );
}
