"use client";

import type { CaseState } from "@/lib/api";
import { AuthorityChip, useInspector } from "./SourceInspector";

export function ActiveFindings({ caseState }: { caseState: CaseState }) {
  const { authorities } = useInspector();
  const facts = (caseState.established_facts ?? []).filter((fact) => fact.status !== "superseded");
  const run = caseState.run;
  if (!run || run.results_from_run_id !== run.run_id || run.input_revision !== caseState.case_revision || !facts.length) return null;

  const findings = caseState.reasoning_graph_summary?.valid === true
    ? (caseState.issue_analyses ?? []).flatMap((issue) =>
      (issue.authority_support ?? [])
        .filter((support) => support.proposition.trim() && support.chunk_ids.length && support.chunk_ids.every((id) => authorities.has(id)))
        .slice(0, 1)
        .map((support) => ({ issue, support })),
    ).slice(0, 3) : [];
  const concerns = (caseState.missing_facts ?? []).filter((fact) => fact.status === "missing").slice(0, 2);
  const interrupted = run.status === "INTERRUPTED";

  return (
    <section id="available-findings" data-testid="available-findings" aria-labelledby="available-findings-heading"
      className="scroll-mt-20 rounded-lg border border-accent-brass/40 bg-shell-secondary px-5 py-4">
      <h2 id="available-findings-heading" className="font-display text-xl font-medium">
        {findings.length ? "Preliminary findings" : "What we understood"}
      </h2>
      <p className="mt-1 text-sm text-text-muted">
        {interrupted ? "These findings were saved before research was interrupted." : findings.length
          ? "These findings are based on the sources checked so far. Research is continuing."
          : "We’re checking how the law applies to the facts you described."}
      </p>
      {findings.length ? (
        <ul className="mt-4 space-y-4">
          {findings.map(({ issue, support }) => (
            <li key={issue.issue_id}>
              <h3 className="text-sm font-medium">{issue.issue}</h3>
              <p className="mt-1 max-w-prose text-sm leading-relaxed text-text-secondary">{support.proposition}</p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {[...new Set(support.chunk_ids)].map((id) => <AuthorityChip key={id} id={id} />)}
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-text-secondary">
          {facts.slice(0, 3).map((fact) => <li key={fact.id}>{fact.statement}</li>)}
        </ul>
      )}
      {concerns.length > 0 && <div className="mt-4 border-t border-border-subtle pt-3 text-sm">
        <h3 className="font-medium">What’s still unclear</h3>
        <ul className="mt-1 list-disc space-y-1 pl-5 text-text-secondary">
          {concerns.map((fact) => <li key={fact.id}>{fact.question}</li>)}
        </ul>
      </div>}
    </section>
  );
}
