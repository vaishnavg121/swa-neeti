"use client";

import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { errorMessage, getIssueGraph } from "@/lib/api";
import type { CaseState, IssueGraph, ReasoningEdge, ReasoningNode } from "@/lib/api";
import { useInspector } from "../SourceInspector";

type NodeType = ReasoningNode["node_type"];
type Column = "facts" | "reasoning" | "law";

const NODE: Partial<Record<NodeType, { column: Column; name: string; tone: string }>> = {
  case_fact: { column: "facts", name: "Your statement", tone: "border-l-text-muted" },
  candidate_document_fact: { column: "facts", name: "From your document", tone: "border-l-accent-brass" },
  evidence_chunk: { column: "facts", name: "Document passage", tone: "border-l-accent-brass" },
  missing_fact: { column: "facts", name: "Not known yet", tone: "border-l-semantic-warning" },
  issue: { column: "reasoning", name: "Issue", tone: "border-l-text-primary" },
  legal_proposition: { column: "reasoning", name: "Requirement", tone: "border-l-semantic-success" },
  argument: { column: "reasoning", name: "Argument", tone: "border-l-semantic-info" },
  contradiction: { column: "reasoning", name: "Inconsistency", tone: "border-l-semantic-danger" },
  statute_provision: { column: "law", name: "Statute", tone: "border-l-semantic-success" },
  judgment: { column: "law", name: "Judgment", tone: "border-l-semantic-info" },
  research_gap: { column: "law", name: "Research gap", tone: "border-l-semantic-warning" },
};
const COLUMNS: { key: Column; title: string }[] = [{ key: "facts", title: "Facts and evidence" }, { key: "reasoning", title: "Reasoning" }, { key: "law", title: "Law" }];
const ORDER: NodeType[] = ["case_fact", "candidate_document_fact", "evidence_chunk", "missing_fact", "issue", "legal_proposition", "argument", "contradiction", "statute_provision", "judgment", "research_gap"];

/** Wording for each relationship, read from its source and from its target. */
const RELATION: Record<ReasoningEdge["edge_type"], [string, string]> = {
  contains: ["contains", "part of"],
  supported_by: ["supported by", "supports"],
  contradicted_by: ["weakened by", "counts against"],
  mentioned_by: ["mentioned in", "mentions"],
  derived_from: ["taken from", "source of"],
  raises_issue: ["bears on", "draws on"],
  relevant_to: ["relevant to", "involves"],
  governed_by: ["governed by", "governs"],
  supported_by_statute: ["rests on", "supports"],
  supported_by_precedent: ["rests on", "supports"],
  opposed_by_precedent: ["cites", "cited by"],
  cites: ["cites", "cited by"],
  argues_for: ["argues for you on", "argued for you by"],
  argues_against: ["argues against you on", "argued against you by"],
  depends_on: ["depends on", "affects"],
  blocked_by: ["blocked by", "blocks"],
  material_to: ["could change", "depends on"],
  changes_if: ["changes if", "would follow from"],
  leaves_unresolved: ["leaves open", "left open by"],
};
function relation(edge: ReasoningEdge, source: ReasoningNode, outgoing: boolean): string {
  if (source.node_type === "candidate_document_fact" && edge.edge_type === "supported_by") return outgoing ? "agrees with" : "agreed with by";
  if (source.node_type === "candidate_document_fact" && edge.edge_type === "contradicted_by") return outgoing ? "conflicts with" : "in conflict with";
  if (source.node_type === "issue" && edge.edge_type === "relevant_to") return outgoing ? "turns on" : "applies to";
  return RELATION[edge.edge_type][outgoing ? 0 : 1];
}

const label = (node: ReasoningNode) => (node.node_type === "issue" || node.node_type === "statute_provision" || node.node_type === "judgment" ? node.label : node.text || node.label);

export function ReasoningMap({ caseState }: { caseState: CaseState }) {
  const issues = useMemo(() => {
    const analysed = new Set((caseState.issue_analyses ?? []).map((a) => a.issue_id));
    return (caseState.legal_issues ?? []).filter((i) => analysed.has(i.id));
  }, [caseState.issue_analyses, caseState.legal_issues]);
  const [chosen, setChosen] = useState<string | null>(null);
  const issueId = issues.some((i) => i.id === chosen) ? chosen! : issues[0]?.id;
  const [graph, setGraph] = useState<IssueGraph | null>(null);
  const [error, setError] = useState<string | null>(null);
  const version = `${caseState.case_revision}-${caseState.run?.run_id}`;

  useEffect(() => {
    if (!issueId) return;
    let current = true;
    setGraph(null);
    setError(null);
    getIssueGraph(caseState.case_id!, issueId).then((g) => { if (current) setGraph(g); }).catch((err) => { if (current) setError(errorMessage(err, "The relationships could not be loaded.")); });
    return () => { current = false; };
  }, [caseState.case_id, issueId, version]);

  if (!issueId) return <p className="text-[14px] text-text-muted">No issue has been analysed yet.</p>;
  return (
    <div>
      <p className="max-w-prose text-[14px] leading-relaxed text-text-muted">Every line is a relationship that passed validation. Select anything to see what it connects to.</p>
      {issues.length > 1 && (
        <div role="group" aria-label="Issue" className="mt-3 flex flex-wrap gap-1.5">
          {issues.map((issue) => (
            <button key={issue.id} type="button" aria-pressed={issue.id === issueId} onClick={() => setChosen(issue.id)}
              className={`rounded-full border px-3 py-1 text-left text-[13px] transition-colors focus-visible-ring ${issue.id === issueId ? "border-accent-brass text-accent-brass-light" : "border-border-default text-text-muted hover:text-text-primary"}`}>{issue.category}</button>
          ))}
        </div>
      )}
      {error ? <p role="alert" className="mt-4 text-[14px] text-semantic-danger">{error}</p>
        : !graph ? <p role="status" className="mt-4 text-[14px] text-text-muted">Loading relationships…</p>
        : <RelationshipMap key={`${issueId}-${version}`} graph={graph} />}
    </div>
  );
}

function RelationshipMap({ graph }: { graph: IssueGraph }) {
  const { openAuthority } = useInspector();
  const nodes = useMemo(() => graph.nodes.filter((n) => NODE[n.node_type] && (n.node_type !== "issue" || n.node_id === graph.origin_node_id)).sort((a, b) => ORDER.indexOf(a.node_type) - ORDER.indexOf(b.node_type) || a.node_id.localeCompare(b.node_id)), [graph]);
  const byId = useMemo(() => Object.fromEntries(nodes.map((n) => [n.node_id, n])), [nodes]);
  const edges = useMemo(() => graph.edges.filter((e) => byId[e.source_node_id] && byId[e.target_node_id]), [graph, byId]);
  const [selected, setSelected] = useState<string>(graph.origin_node_id);
  const root = useRef<HTMLDivElement>(null);
  const [lines, setLines] = useState<{ id: string; d: string; active: boolean }[]>([]);

  const touching = edges.filter((e) => e.source_node_id === selected || e.target_node_id === selected);
  const neighbours = new Set(touching.flatMap((e) => [e.source_node_id, e.target_node_id]));

  useLayoutEffect(() => {
    const element = root.current;
    if (!element) return;
    const draw = () => {
      const frame = element.getBoundingClientRect();
      const box = (id: string) => element.querySelector(`[data-node="${CSS.escape(id)}"]`)?.getBoundingClientRect();
      setLines(edges.flatMap((e) => {
        const active = e.source_node_id === selected || e.target_node_id === selected;
        // The resting map shows only the main path; a selection adds that item's own relationships.
        const mainPath = e.edge_type === "raises_issue" || (byId[e.source_node_id].node_type === "legal_proposition");
        if (!active && !mainPath) return [];
        const a = box(e.source_node_id), b = box(e.target_node_id);
        if (!a || !b) return [];
        const [left, right] = a.left <= b.left ? [a, b] : [b, a];
        const y1 = left.top + left.height / 2 - frame.top, y2 = right.top + right.height / 2 - frame.top;
        if (Math.abs(a.left - b.left) < 4) {
          const x = a.left - frame.left;
          return [{ id: e.edge_id, active, d: `M ${x} ${y1} C ${x - 22} ${y1}, ${x - 22} ${y2}, ${x} ${y2}` }];
        }
        const x1 = left.right - frame.left, x2 = right.left - frame.left, mid = (x1 + x2) / 2;
        return [{ id: e.edge_id, active, d: `M ${x1} ${y1} C ${mid} ${y1}, ${mid} ${y2}, ${x2} ${y2}` }];
      }));
    };
    draw();
    const observer = new ResizeObserver(draw);
    observer.observe(element);
    return () => observer.disconnect();
  }, [edges, selected, byId]);

  const node = byId[selected];
  const authorityId = node && (node.node_type === "statute_provision" || node.node_type === "judgment")
    ? edges.filter((e) => e.target_node_id === node.node_id).flatMap((e) => e.provenance.authority_ids ?? [])[0] : undefined;

  return (
    <div className="mt-5">
      <div ref={root} className="relative grid gap-x-12 gap-y-6 md:grid-cols-3" data-testid="reasoning-map">
        <svg className="pointer-events-none absolute inset-0 hidden h-full w-full overflow-visible md:block" aria-hidden>
          {lines.filter((l) => !l.active).map((l) => <path key={l.id} d={l.d} fill="none" stroke="#244D40" strokeWidth="1" />)}
          {lines.filter((l) => l.active).map((l) => <path key={l.id} d={l.d} fill="none" stroke="#C5A15B" strokeWidth="1.5" />)}
        </svg>
        {COLUMNS.map((column) => (
          <div key={column.key} className="relative min-w-0">
            <h4 className="mb-2 text-[13px] font-medium text-text-muted">{column.title}</h4>
            <ul className="flex flex-col gap-2">
              {nodes.filter((n) => NODE[n.node_type]?.column === column.key).map((n) => (
                <li key={n.node_id}>
                  <button type="button" data-node={n.node_id} aria-pressed={n.node_id === selected} onClick={() => setSelected(n.node_id)}
                    className={`w-full rounded-sm border border-l-[3px] bg-shell-bg px-2.5 py-1.5 text-left transition-colors focus-visible-ring ${NODE[n.node_type]?.tone} ${n.node_id === selected ? "border-y-accent-brass border-r-accent-brass bg-shell-secondary-alt" : neighbours.has(n.node_id) ? "border-y-border-default border-r-border-default" : "border-y-border-subtle border-r-border-subtle text-text-secondary"}`}>
                    <span className="block text-[12px] text-text-muted">{n.node_type === "argument" ? (n.metadata?.side === "opposing" ? "Argument against you" : "Argument for you") : NODE[n.node_type]?.name}</span>
                    <span className="line-clamp-3 break-words text-[13px] leading-snug">{label(n)}</span>
                  </button>
                </li>
              ))}
              {!nodes.some((n) => NODE[n.node_type]?.column === column.key) && <li className="text-[13px] text-text-muted">Nothing linked</li>}
            </ul>
          </div>
        ))}
      </div>
      {node && (
        <div className="mt-6 border-t border-border-default pt-4" aria-live="polite" data-testid="reasoning-detail">
          <p className="max-w-prose text-[15px] leading-relaxed">{label(node)}</p>
          {node.node_type === "issue" && node.text && <p className="mt-1 max-w-prose text-[14px] text-text-muted">{node.text}</p>}
          {authorityId && <button type="button" className="btn-text mt-1.5" onClick={() => openAuthority(authorityId, node.label)}>Read the exact text</button>}
          <ul className="mt-3 flex flex-col gap-1.5">
            {touching.map((e) => {
              const outgoing = e.source_node_id === selected;
              const other = byId[outgoing ? e.target_node_id : e.source_node_id];
              return (
                <li key={e.edge_id} className="flex gap-2 text-[14px] leading-snug">
                  <span className="w-32 shrink-0 text-text-muted first-letter:uppercase">{relation(e, byId[e.source_node_id], outgoing)}</span>
                  <button type="button" onClick={() => setSelected(other.node_id)} className="min-w-0 rounded-sm text-left text-text-secondary hover:text-accent-brass focus-visible-ring"><span className="line-clamp-2">{label(other)}</span></button>
                </li>
              );
            })}
          </ul>
        </div>
      )}
      {graph.truncated && <p className="mt-3 text-[13px] text-text-muted">This issue has more connections than fit here. The closest ones are shown.</p>}
    </div>
  );
}
