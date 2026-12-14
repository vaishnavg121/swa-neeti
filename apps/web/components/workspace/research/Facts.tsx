import type { CaseState } from "@/lib/api";

const ORIGIN: Record<string, string> = {
  intake: "From your description",
  clarification: "Your answer to a question",
  follow_up: "Added in conversation",
  correction: "Your correction",
};

function Group({ title, children }: { title: string; children: React.ReactNode }) {
  return <div><h4 className="text-[14px] font-medium text-text-muted">{title}</h4><ul className="mt-1 divide-y divide-border-subtle">{children}</ul></div>;
}

export function Facts({ caseState }: { caseState: CaseState }) {
  const all = caseState.established_facts ?? [];
  const byId = new Map(all.map((f) => [f.id, f]));
  const current = all.filter((f) => f.status !== "superseded");
  const superseded = all.filter((f) => f.status === "superseded");
  const disputed = caseState.disputed_facts ?? [];
  return (
    <div className="flex flex-col gap-6">
      <p className="text-[14px] text-text-muted">These are your statements. A statement is not verified evidence, and a missing document is not proof against you.</p>
      <Group title={`Your statements (${current.length})`}>
        {current.map((fact) => {
          const replaces = fact.supersedes_fact_id ? byId.get(fact.supersedes_fact_id) : undefined;
          return (
            <li key={fact.id} className="py-2.5" data-testid="fact-row">
              <p className="text-[15px]">{fact.statement}</p>
              <p className="text-[13px] text-text-muted">{ORIGIN[fact.origin] ?? "Your statement"}{replaces && `, replaces “${replaces.statement}”`}</p>
            </li>
          );
        })}
      </Group>
      {disputed.length > 0 && (
        <Group title={`Disputed (${disputed.length})`}>
          {disputed.map((fact) => <li key={fact.id} className="py-2.5" data-testid="disputed-fact"><p className="text-[15px]">{fact.statement}</p>{fact.source_text && fact.source_text !== fact.statement && <p className="text-[13px] text-text-muted">You wrote: “{fact.source_text}”</p>}</li>)}
        </Group>
      )}
      {(caseState.contradictions ?? []).length > 0 && (
        <Group title="Possible inconsistencies">
          {caseState.contradictions?.map((item) => <li key={item.id} className="py-2.5"><p className="text-[15px]">{item.description}</p>{item.explanation && <p className="text-[13px] text-text-muted">{item.explanation}</p>}</li>)}
        </Group>
      )}
      {superseded.length > 0 && (
        <Group title={`Corrected, no longer used (${superseded.length})`}>
          {superseded.map((fact) => {
            const replacement = fact.superseded_by_fact_id ? byId.get(fact.superseded_by_fact_id) : undefined;
            return <li key={fact.id} className="py-2.5" data-testid="superseded-fact"><p className="text-[15px] text-text-muted line-through">{fact.statement}</p>{replacement && <p className="text-[13px] text-text-secondary">Replaced by: {replacement.statement}</p>}</li>;
          })}
        </Group>
      )}
    </div>
  );
}
