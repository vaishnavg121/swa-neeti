"use client";

import type { CaseState, LegalAuthority } from "@/lib/api";
import { AuthorityChip, authorityLabel, useInspector } from "../SourceInspector";

export function Requirements({ caseState }: { caseState: CaseState }) {
  return (
    <div className="flex flex-col gap-7">
      {(caseState.issue_analyses ?? []).map((analysis) => (
        <div key={analysis.issue_id}>
          <h4 className="text-[15px] font-medium">{analysis.issue}</h4>
          {(analysis.authority_support ?? []).length ? (
            <ul className="mt-1 divide-y divide-border-subtle">
              {analysis.authority_support?.map((support, i) => (
                <li key={i} className="py-3">
                  <p className="text-[15px] leading-relaxed text-text-secondary">{support.proposition}</p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-1.5">{support.chunk_ids.map((id, k) => <AuthorityChip key={id} id={id} label={support.citation_labels[k]} />)}</div>
                  {support.support_strength && <p className="mt-1.5 text-[13px] text-text-muted">{support.support_strength}</p>}
                </li>
              ))}
            </ul>
          ) : <p className="mt-1 text-[14px] text-text-muted">No retrieved passage supports a requirement for this issue.</p>}
          {(analysis.unresolved_facts ?? []).length > 0 && <p className="mt-2 text-[14px] text-text-muted">Depends on: {analysis.unresolved_facts?.join(" ")}</p>}
          <p className="mt-1 text-[14px] text-text-muted">What could change this: {analysis.uncertainty}</p>
        </div>
      ))}
    </div>
  );
}

export function Arguments({ caseState }: { caseState: CaseState }) {
  const issues = new Map((caseState.legal_issues ?? []).map((i) => [i.id, i.category]));
  return (
    <div className="flex flex-col gap-8">
      {(caseState.balanced_assessments ?? []).map((item) => (
        <div key={item.issue_id}>
          <h4 className="text-[15px] font-medium">{issues.get(item.issue_id) ?? "Issue"}</h4>
          <div className="mt-3 grid gap-x-8 gap-y-5 md:grid-cols-2">
            {([["For you", item.primary_theory, item.strongest_supporting_points, "border-semantic-success"], ["Against you", item.opposing_theory, item.strongest_weakening_points, "border-semantic-danger"]] as const).map(([title, theory, points, tone]) => (
              <div key={title} className={`border-l-2 pl-4 ${tone}`}>
                <h5 className="text-[14px] font-medium text-text-muted">{title}</h5>
                <p className="mt-1 text-[15px] leading-relaxed">{theory}</p>
                {(points ?? []).length > 0 && <ul className="mt-2 flex list-disc flex-col gap-1 pl-4 text-[14px] leading-relaxed text-text-secondary">{points?.map((p, i) => <li key={i}>{p}</li>)}</ul>}
              </div>
            ))}
          </div>
          {(item.unresolved_questions ?? []).length > 0 && <p className="mt-3 text-[14px] text-text-muted">Turns on: {item.unresolved_questions?.join(" ")}</p>}
        </div>
      ))}
    </div>
  );
}

export function Scenarios({ caseState }: { caseState: CaseState }) {
  return (
    <ul className="divide-y divide-border-subtle">
      {(caseState.case_turn_scenarios ?? []).map((item) => (
        <li key={item.id} className="py-3">
          <p className="text-[15px] font-medium">{item.title}</p>
          <p className="mt-0.5 text-[14px] leading-relaxed text-text-secondary">{item.assumption.replace(/^IF\b/, "If")} {item.legal_impact}</p>
          <p className="mt-0.5 text-[13px] text-text-muted">{item.uncertainty}</p>
        </li>
      ))}
    </ul>
  );
}

export function Authorities({ caseState, kind }: { caseState: CaseState; kind: "statutes" | "judgments" }) {
  const { openAuthority } = useInspector();
  const relied = new Set<string>();
  for (const a of caseState.issue_analyses ?? []) for (const s of a.authority_support ?? []) s.chunk_ids.forEach((id) => relied.add(id));
  for (const e of caseState.follow_ups ?? []) (e.authority_ids ?? []).forEach((id) => relied.add(id));
  const items = (caseState.retrieved_authorities ?? []).filter((a) => (a.source_type === "case_law") === (kind === "judgments"));
  const group = (title: string, list: LegalAuthority[]) => list.length > 0 && (
    <div>
      <h4 className="text-[14px] font-medium text-text-muted">{title} ({list.length})</h4>
      <ul className="mt-1 divide-y divide-border-subtle">
        {list.map((a) => (
          <li key={a.id}>
            <button type="button" data-testid="source-item" onClick={() => openAuthority(a.id)} className="group w-full rounded-sm py-2.5 text-left focus-visible-ring">
              <span className="block text-[15px] leading-snug group-hover:text-accent-brass">{authorityLabel(a)}</span>
              {kind === "judgments" && <span className="block text-[13px] text-text-muted">{[a.court, a.decision_date, a.citation].filter(Boolean).join(" · ")}</span>}
              {a.exact_text && <span className="mt-0.5 line-clamp-2 text-[14px] leading-relaxed text-text-muted">{a.exact_text}</span>}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
  return <div className="flex flex-col gap-6">{group("Relied on", items.filter((a) => relied.has(a.id)))}{group("Found, not relied on", items.filter((a) => !relied.has(a.id)))}</div>;
}
