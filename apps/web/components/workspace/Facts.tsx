import type { CaseState, MaterialFact } from "@/lib/api";

type Fact = MaterialFact;

const ORIGIN_LABELS: Record<string, string> = {
  intake: "From your description",
  clarification: "Your answer to a question",
  follow_up: "Added in conversation",
  correction: "Your correction",
};

const BADGES = {
  stated: { label: "User stated", className: "border-border-default text-text-secondary" },
  disputed: { label: "Disputed", className: "border-semantic-error/50 text-[#E08A7A]" },
  unknown: { label: "Unknown", className: "border-semantic-warning/40 text-semantic-warning" },
  open: { label: "Open question", className: "border-semantic-warning/40 text-semantic-warning" },
  superseded: { label: "Superseded", className: "border-border-subtle text-text-muted" },
};

function Badge({ kind }: { kind: keyof typeof BADGES }) {
  const badge = BADGES[kind];
  return <span className={`shrink-0 rounded-sm border px-2 py-0.5 font-mono text-[10px] uppercase tracking-widest ${badge.className}`}>{badge.label}</span>;
}

export function Facts({ caseState }: { caseState: CaseState }) {
  const all = caseState.established_facts ?? [];
  const byId = new Map(all.map((f) => [f.id, f]));
  const current = all.filter((f) => f.status !== "superseded");
  const superseded = all.filter((f) => f.status === "superseded");
  const disputed = caseState.disputed_facts ?? [];
  const questions = caseState.missing_facts ?? [];

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-8 px-4 pb-32 pt-6 md:px-6">
      <div>
        <h2 className="font-display text-xl font-medium text-text-primary">Facts</h2>
        <p className="mt-1 text-[13px] text-text-muted">Everything here is your account unless a document supports it. A statement is not verified evidence, and a missing document is not proof against you.</p>
      </div>

      <section aria-labelledby="current-facts" className="flex flex-col gap-3">
        <h3 id="current-facts" className="font-mono text-[11px] uppercase tracking-widest text-text-muted">Current ({current.length})</h3>
        {current.map((fact) => <FactRow key={fact.id} fact={fact} replaces={fact.supersedes_fact_id ? byId.get(fact.supersedes_fact_id) : undefined} />)}
        {current.length === 0 && <p className="rounded-lg border border-dashed border-border-subtle p-6 text-center text-sm text-text-muted">No facts yet. They appear after the analysis reads your description.</p>}
      </section>

      {disputed.length > 0 && (
        <section aria-labelledby="disputed-facts" className="flex flex-col gap-3">
          <h3 id="disputed-facts" className="font-mono text-[11px] uppercase tracking-widest text-text-muted">Disputed ({disputed.length})</h3>
          {disputed.map((fact) => (
            <div key={fact.id} className="flex items-start gap-3 rounded-lg border border-semantic-error/30 bg-surface-base p-4" data-testid="fact-row">
              <Badge kind="disputed" />
              <div><p className="text-[14px] text-text-primary">{fact.statement}</p>{fact.source_text && <p className="mt-1 text-[12px] text-text-muted">“{fact.source_text}”</p>}</div>
            </div>
          ))}
        </section>
      )}

      {questions.length > 0 && (
        <section aria-labelledby="open-facts" className="flex flex-col gap-3">
          <h3 id="open-facts" className="font-mono text-[11px] uppercase tracking-widest text-text-muted">Not yet known ({questions.length})</h3>
          {questions.map((q) => (
            <div key={q.id} className="flex items-start gap-3 rounded-lg border border-dashed border-border-subtle p-4">
              <Badge kind={q.status === "unknown" ? "unknown" : "open"} />
              <div><p className="text-[14px] text-text-primary">{q.question}</p>{q.reason && <p className="mt-1 text-[12px] text-text-muted">{q.reason}</p>}</div>
            </div>
          ))}
        </section>
      )}

      {superseded.length > 0 && (
        <section aria-labelledby="history-facts" className="flex flex-col gap-3">
          <h3 id="history-facts" className="font-mono text-[11px] uppercase tracking-widest text-text-muted">Correction history ({superseded.length})</h3>
          {superseded.map((fact) => {
            const replacement = fact.superseded_by_fact_id ? byId.get(fact.superseded_by_fact_id) : undefined;
            return (
              <div key={fact.id} className="flex items-start gap-3 rounded-lg border border-border-subtle bg-shell-secondary-alt/50 p-4 opacity-80" data-testid="superseded-fact">
                <Badge kind="superseded" />
                <div>
                  <p className="text-[14px] text-text-muted line-through">{fact.statement}</p>
                  {replacement && <p className="mt-1 text-[12px] text-text-secondary">Replaced by: {replacement.statement}</p>}
                </div>
              </div>
            );
          })}
        </section>
      )}
    </div>
  );
}

function FactRow({ fact, replaces }: { fact: Fact; replaces?: Fact }) {
  return (
    <div className="flex items-start gap-3 rounded-lg border border-border-subtle bg-surface-base p-4" data-testid="fact-row">
      <Badge kind={fact.status === "disputed" ? "disputed" : fact.status === "unknown" ? "unknown" : "stated"} />
      <div className="min-w-0">
        <p className="text-[14px] text-text-primary">{fact.statement}</p>
        <p className="mt-1 text-[12px] text-text-muted">{ORIGIN_LABELS[fact.origin ?? "intake"] ?? "Your statement"}{replaces ? ` · replaces “${replaces.statement}”` : ""}</p>
      </div>
    </div>
  );
}
