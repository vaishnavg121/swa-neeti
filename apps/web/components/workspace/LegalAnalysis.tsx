"use client";

import type { CaseState, IssueAnalysis } from "@/lib/api";
import { RichText } from "@/components/ui/RichText";
import { AuthorityChip, authorityLabel, useInspector } from "./SourceInspector";

const SYNTHESIS_NOTE: Record<string, string> = {
  rejected: "The written assessment was withheld because it cited material the research did not support. The findings below are complete.",
  unavailable: "The written assessment could not be generated this time. The findings below are complete.",
  skipped: "No legal analysis was available to summarise.",
};

const unique = (items: string[]) => Array.from(new Set(items.filter(Boolean)));

function Points({ title, items, tone }: { title: string; items: string[]; tone: string }) {
  if (!items.length) return null;
  return (
    <div>
      <h4 className="text-[14px] font-medium">{title}</h4>
      <ul className="mt-2 flex flex-col gap-2">{items.map((item, i) => <li key={i} className={`border-l-2 pl-3 text-[15px] leading-relaxed text-text-secondary ${tone}`}>{item}</li>)}</ul>
    </div>
  );
}

function Issue({ analysis, requirements }: { analysis: IssueAnalysis; requirements: boolean }) {
  const cited = unique((analysis.authority_support ?? []).flatMap((s) => s.chunk_ids));
  return (
    <article className="border-t border-border-subtle pt-6 first:border-t-0 first:pt-0">
      <h3 className="font-display text-xl font-medium leading-snug">{analysis.issue}</h3>
      <p className="mt-2 max-w-prose text-[16px] leading-relaxed text-text-secondary">{analysis.preliminary_assessment}</p>
      {requirements && (analysis.applicable_principles ?? []).length > 0 && (
        <div className="mt-4">
          <h4 className="text-[14px] font-medium">What the law requires</h4>
          <ul className="mt-2 flex max-w-prose list-disc flex-col gap-1.5 pl-5 text-[15px] leading-relaxed text-text-secondary marker:text-accent-brass">{analysis.applicable_principles?.map((p, i) => <li key={i}>{p}</li>)}</ul>
        </div>
      )}
      <div className="mt-5 grid gap-x-8 gap-y-5 md:grid-cols-2">
        <Points title="In your favour" items={analysis.supporting_facts ?? []} tone="border-semantic-success" />
        <Points title="Against you, or weak" items={analysis.adverse_facts ?? []} tone="border-semantic-danger" />
      </div>
      {cited.length > 0 && <div className="mt-4 flex flex-wrap items-center gap-1.5"><span className="mr-1 text-[13px] text-text-muted">Based on</span>{cited.map((id) => <AuthorityChip key={id} id={id} />)}</div>}
    </article>
  );
}

/** The readable result: everything a person needs without opening a research section. */
export function LegalAnalysis({ caseState, documentCount }: { caseState: CaseState; documentCount: number }) {
  const { authorities, openAuthority } = useInspector();
  const analyses = caseState.issue_analyses ?? [];
  const disputed = caseState.disputed_facts ?? [];
  const open = (caseState.missing_facts ?? []).filter((q) => q.status === "missing" || q.status === "unknown");
  const unresolved = unique(open.length ? open.map((q) => q.question) : analyses.flatMap((a) => a.unresolved_facts ?? [])).slice(0, 8);
  const support = new Map<string, string>();
  for (const s of analyses.flatMap((a) => a.authority_support ?? [])) for (const id of s.chunk_ids) if (authorities.has(id) && !support.has(id)) support.set(id, s.proposition);
  const retrievalGaps = unique((caseState.research_gaps ?? []).filter((gap) => gap.status === "open" && gap.gap_type !== "fact_gap").map((gap) => caseState.research_plan?.questions?.find((q) => q.id === gap.research_question_id)?.question ?? gap.description));
  const warnings = caseState.research_warnings ?? [];
  // Which model did the work comes first, so a long list of gaps cannot push it out.
  const limits = unique([...warnings.filter((text) => text.startsWith("Your NVIDIA key")), ...analyses.flatMap((a) => a.research_gaps ?? []), ...warnings]).slice(0, 4);
  const mentioned = documentCount ? [] : caseState.evidence ?? [];
  const steps = [
    open.length ? `Answer ${open.length === 1 ? "the open question" : `the ${open.length} open questions`} above, then update the analysis.` : null,
    mentioned.length ? `Attach the documents you mentioned so their text can be checked against your account: ${mentioned.slice(0, 4).map((item) => item.description.replace(/\.$/, "")).join("; ")}.` : null,
    "Keep originals of agreements, payment records and messages, with their dates.",
    "Take this analysis and your documents to a lawyer or a legal aid clinic before you act, especially if a time limit may apply.",
  ].filter((step): step is string => !!step);

  return (
    <section id="analysis" aria-labelledby="analysis-heading" className="scroll-mt-20">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <h2 id="analysis-heading" className="font-display text-2xl font-medium">Legal analysis</h2>
        <p className="text-[13px] text-text-muted">Research support, not legal advice</p>
      </div>

      <section aria-labelledby="assessment-heading" className="mt-5 border-l-2 border-accent-brass pl-5">
        <h3 id="assessment-heading" className="text-[15px] font-medium text-accent-brass">Preliminary assessment</h3>
        {caseState.preliminary_synthesis
          ? <div data-testid="preliminary-synthesis" className="mt-2 max-w-prose"><RichText text={caseState.preliminary_synthesis} className="font-display text-[19px] leading-relaxed" /></div>
          : (
            <>
              {caseState.case_summary && <p className="mt-2 max-w-prose font-display text-[19px] leading-relaxed">{caseState.case_summary}</p>}
              {SYNTHESIS_NOTE[caseState.synthesis_status] && <p className="mt-2 text-[14px] text-text-muted">{SYNTHESIS_NOTE[caseState.synthesis_status]}</p>}
            </>
          )}
      </section>

      {analyses.length > 0 ? (
        <div className="mt-9 flex flex-col gap-7">{analyses.map((analysis) => <Issue key={analysis.issue_id} analysis={analysis} requirements />)}</div>
      ) : (caseState.legal_issues ?? []).length > 0 && (
        <div className="mt-8">
          <h3 className="font-display text-xl font-medium">Legal issues</h3>
          <ul className="mt-3 flex flex-col gap-3">{caseState.legal_issues?.map((issue) => <li key={issue.id} className="text-[15px] text-text-secondary"><span className="block font-medium text-text-primary">{issue.category}</span>{issue.explanation}</li>)}</ul>
        </div>
      )}

      {disputed.length > 0 && (
        <div className="mt-9 border-t border-border-subtle pt-6">
          <h3 className="font-display text-xl font-medium">What is disputed</h3>
          <ul className="mt-3 flex max-w-prose list-disc flex-col gap-1.5 pl-5 text-[15px] text-text-secondary">{disputed.map((fact) => <li key={fact.id}>{fact.statement}</li>)}</ul>
        </div>
      )}

      {support.size > 0 && (
        <div className="mt-9 border-t border-border-subtle pt-6">
          <h3 className="font-display text-xl font-medium">The law this rests on</h3>
          <ul className="mt-2 divide-y divide-border-subtle">
            {Array.from(support).slice(0, 8).map(([id, proposition]) => {
              const authority = authorities.get(id)!;
              return (
                <li key={id}>
                  <button type="button" data-testid="relied-source" onClick={() => openAuthority(id)} className="group w-full rounded-sm py-3 text-left focus-visible-ring">
                    <span className="block text-[15px] font-medium leading-snug group-hover:text-accent-brass">{authorityLabel(authority)}</span>
                    <span className="mt-0.5 block text-[14px] leading-relaxed text-text-muted">{proposition}</span>
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      )}

      <div className="mt-9 grid gap-x-10 gap-y-8 border-t border-border-subtle pt-6 md:grid-cols-2">
        {unresolved.length > 0 && (
          <div>
            <h3 className="font-display text-xl font-medium">What is still missing</h3>
            <ul className="mt-3 flex list-disc flex-col gap-1.5 pl-5 text-[15px] leading-relaxed text-text-secondary marker:text-semantic-warning">{unresolved.map((item) => <li key={item}>{item}</li>)}</ul>
          </div>
        )}
        <div>
          <h3 className="font-display text-xl font-medium">Possible next steps</h3>
          <ol className="mt-3 flex list-decimal flex-col gap-1.5 pl-5 text-[15px] leading-relaxed text-text-secondary marker:text-text-muted">{steps.map((step) => <li key={step}>{step}</li>)}</ol>
        </div>
      </div>

      <div className="mt-8 border-t border-border-subtle pt-5 text-[14px] leading-relaxed text-text-muted">
        <h3 className="font-medium text-text-secondary">Limits of this research</h3>
        <ul className="mt-2 flex max-w-prose list-disc flex-col gap-1 pl-5">
          <li>The search covers a fixed library of central statutes and selected Supreme Court judgments. State laws, such as rent control Acts, and High Court decisions may not be in it.</li>
          {retrievalGaps.slice(0, 4).map((item) => <li key={item}>No sufficient source was found for: {item}</li>)}
          {limits.map((item) => <li key={item}>{item}</li>)}
        </ul>
      </div>
    </section>
  );
}
