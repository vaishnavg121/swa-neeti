"use client";

import type { CaseState, RetrievalRecord, RetrievalTrace, TraceCandidate } from "@/lib/api";
import { plural } from "@/lib/status";
import { useInspector } from "../SourceInspector";

export type RetrievalView = "keyword" | "semantic" | "ranking";

const number = (value: number | null | undefined, digits = 3) => (value === null || value === undefined ? "–" : value.toFixed(digits));
const rank = (value: number | null | undefined) => value ?? "–";

const ABOUT: Record<RetrievalView, string> = {
  keyword: "Keyword search scores a passage by the share of your search terms that appear in it. It is a plain coverage score, not BM25.",
  semantic: "Semantic search compares the meaning of the query with each passage using embeddings. The score is cosine similarity.",
  ranking: "The final order combines the signals. Passages marked as kept were handed to the analysis, which can still decide not to rely on them.",
};

type Column = { label: string; hint?: string; value: (c: TraceCandidate) => React.ReactNode };
const COLUMNS: Record<RetrievalView, Column[]> = {
  keyword: [{ label: "Rank", value: (c) => rank(c.keyword_rank) }, { label: "Term coverage", value: (c) => number(c.keyword_score) }],
  semantic: [{ label: "Rank", value: (c) => rank(c.semantic_rank) }, { label: "Similarity", value: (c) => number(c.semantic_score) }],
  ranking: [
    { label: "Final rank", value: (c) => rank(c.final_rank) },
    { label: "Keyword rank", value: (c) => rank(c.keyword_rank) },
    { label: "Semantic rank", value: (c) => rank(c.semantic_rank) },
    { label: "Fusion", hint: "Reciprocal rank fusion score", value: (c) => number(c.fusion_score, 4) },
    { label: "Final score", value: (c) => number(c.final_score) },
    { label: "Kept", value: (c) => (c.retained ? "Yes" : "No") },
  ],
};

function inView(view: RetrievalView, c: TraceCandidate) {
  if (view === "keyword") return c.keyword_rank != null || c.keyword_score != null;
  if (view === "semantic") return c.semantic_rank != null || c.semantic_score != null;
  return c.final_rank != null || c.retained;
}
const order = (view: RetrievalView) => (c: TraceCandidate) => (view === "keyword" ? c.keyword_rank : view === "semantic" ? c.semantic_rank : c.final_rank) ?? Number.MAX_SAFE_INTEGER;

export function retrievalSummary(view: RetrievalView, record: RetrievalRecord | null): string {
  if (!record) return "";
  if (!record.recorded) return "Not recorded";
  const searches = record.searches.filter((s) => !s.reused);
  if (view === "semantic") {
    const ran = searches.filter((s) => s.semantic_model);
    return ran.length ? plural(ran.reduce((sum, s) => sum + s.semantic_matches, 0), "match", "matches") : "Did not run";
  }
  if (view === "keyword") return plural(searches.reduce((sum, s) => sum + s.keyword_matches, 0), "match", "matches");
  const kept = new Set(searches.flatMap((s) => (s.candidates ?? []).filter((c) => c.retained).map((c) => c.authority_id)));
  return `${plural(searches.length, "search", "searches")}, ${plural(kept.size, "passage")} kept`;
}

export function Retrieval({ view, record, error, caseState }: { view: RetrievalView; record: RetrievalRecord | null; error: string | null; caseState: CaseState }) {
  if (error) return <p role="alert" className="text-[14px] text-semantic-danger">{error}</p>;
  if (!record) return <p role="status" className="text-[14px] text-text-muted">Loading the search record…</p>;
  if (!record.recorded) return <p className="text-[14px] text-text-muted">This analysis ran before searches were recorded. Run it again to see them.</p>;
  if (!record.searches.length) return <p className="text-[14px] text-text-muted">No search was made in this analysis.</p>;
  return (
    <div className="flex flex-col gap-5">
      <p className="max-w-prose text-[14px] leading-relaxed text-text-muted">{ABOUT[view]} A high score is not proof that a provision applies to you.</p>
      {record.searches.map((search, i) => <Search key={i} index={i + 1} view={view} search={search} caseState={caseState} />)}
    </div>
  );
}

function Search({ index, view, search, caseState }: { index: number; view: RetrievalView; search: RetrievalTrace; caseState: CaseState }) {
  const { authorities, openAuthority } = useInspector();
  const rows = (search.candidates ?? []).filter((c) => inView(view, c)).sort((a, b) => order(view)(a) - order(view)(b));
  const columns = COLUMNS[view].filter((column) => column.label !== "Fusion" || rows.some((c) => c.fusion_score != null));
  const issue = caseState.legal_issues?.find((item) => item.id === search.issue_id)?.category;
  const skipped = view === "semantic" && !search.semantic_model;
  const facts = [
    search.corpus === "statutes" ? "Statutes" : "Judgments",
    `${search.passages_searched.toLocaleString("en-IN")} passages searched`,
    view === "keyword" ? plural(search.keyword_matches, "match", "matches") : view === "semantic" ? plural(search.semantic_matches, "match", "matches") : null,
    search.latency_ms != null ? `${Math.round(search.latency_ms)} ms` : null,
    search.reused ? "same query as before, result reused" : null,
  ].filter(Boolean);
  return (
    <div className="border-t border-border-subtle pt-4" data-testid="retrieval-search">
      <h4 className="break-words text-[15px]"><span className="text-text-muted">{index}.</span> {search.query}</h4>
      <p className="mt-0.5 text-[13px] text-text-muted">{facts.join(" · ")}</p>
      {(search.question || issue) && <p className="mt-0.5 text-[13px] text-text-muted">{search.purpose === "follow_up" ? "For your question" : issue ?? "For"}{search.question ? `: ${search.question}` : ""}</p>}
      {view === "keyword" && (search.terms ?? []).length > 0 && <p className="mt-0.5 text-[13px] text-text-muted">Terms: {search.terms?.join(", ")}</p>}
      {view === "semantic" && search.semantic_model && <p className="mt-0.5 text-[13px] text-text-muted">Embedding model: {search.semantic_model}</p>}
      {view === "ranking" && <p className="mt-0.5 text-[13px] text-text-muted">Method: {search.ranking_method}</p>}
      {(search.filters ?? []).length > 0 && <p className="mt-0.5 text-[13px] text-text-muted">Limited to: {search.filters?.join(", ")}</p>}
      {(search.warnings ?? []).map((warning) => <p key={warning} className="mt-0.5 text-[13px] text-semantic-warning">{warning}</p>)}
      {skipped ? <p className="mt-2 text-[14px] text-text-secondary">Semantic search did not run for this query. Only keywords were used.</p>
        : rows.length === 0 ? <p className="mt-2 text-[14px] text-text-secondary">No passage matched.</p> : (
          <div className="mt-2 max-h-80 overflow-auto" tabIndex={0} role="group" aria-label={`Results for search ${index}`}>
            <table className="w-full min-w-[26rem] border-collapse text-[13px]">
              <thead className="sticky top-0 bg-shell-bg text-left text-text-muted">
                <tr><th scope="col" className="py-1.5 pr-4 font-medium">Passage</th>{columns.map((c) => <th key={c.label} scope="col" title={c.hint} className="whitespace-nowrap px-2 py-1.5 text-right font-medium">{c.label}</th>)}</tr>
              </thead>
              <tbody>
                {rows.map((c) => (
                  <tr key={c.authority_id} className="border-t border-border-subtle align-top">
                    <th scope="row" className="py-1.5 pr-4 text-left font-normal">
                      {authorities.has(c.authority_id) ? <button type="button" className="rounded-sm text-left text-accent-brass hover:underline focus-visible-ring" onClick={() => openAuthority(c.authority_id)}>{c.label}</button> : <span className="text-text-secondary">{c.label}</span>}
                      {c.exact_reference && <span className="ml-1.5 text-text-muted">named in the query</span>}
                    </th>
                    {columns.map((column) => <td key={column.label} className="whitespace-nowrap px-2 py-1.5 text-right font-mono tabular-nums text-text-secondary">{column.value(c)}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
    </div>
  );
}
