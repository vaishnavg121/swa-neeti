"use client";

import { useState } from "react";
import { CaretDown, X, FileText, Scales, Building, Gavel, Link, FolderOpen, Shield, WarningCircle, Clock } from "@phosphor-icons/react";
import { Button } from "@/components/ui/Button";
import type { CaseState, CaseDocument } from "@/lib/types";

interface CaseInspectorProps {
  caseId: string;
  caseState: CaseState | null;
  documents: CaseDocument[];
  activeTab: "sources" | "evidence" | "law" | "reasoning";
  onTabChange: (tab: "sources" | "evidence" | "law" | "reasoning") => void;
  onClose: () => void;
}

const tabs = [
  { id: "sources", label: "Sources", icon: FileText, count: 0 },
  { id: "evidence", label: "Evidence", icon: Shield, count: 0 },
  { id: "law", label: "Law", icon: Building, count: 0 },
  { id: "reasoning", label: "Reasoning", icon: Scales, count: 0 },
] as const;

export function CaseInspector({ caseId: _caseId, caseState, documents, activeTab, onTabChange, onClose }: CaseInspectorProps) {
  const [expandedSource, setExpandedSource] = useState<string | null>(null);

  const tabsWithCounts = tabs.map(tab => ({
    ...tab,
    count: tab.id === "sources" ? (caseState?.retrieved_authorities?.length ?? 0) + documents.length :
           tab.id === "evidence" ? (caseState?.evidence?.length ?? 0) :
           tab.id === "law" ? (caseState?.retrieved_authorities?.length ?? 0) :
           (caseState?.legal_arguments?.length ?? 0) + (caseState?.contradictions?.length ?? 0) + (caseState?.research_gaps?.length ?? 0),
  }));

  return (
    <aside className="flex flex-col h-full bg-surface-base border-l border-border-subtle">
      <div className="flex items-center justify-between px-4 py-3 border-b border-border-subtle">
        <h2 className="text-sm font-semibold text-text-primary">Case Inspector</h2>
        <button onClick={onClose} className="p-1.5 rounded-base hover:bg-surface-elevated transition text-text-muted" aria-label="Close inspector">
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="flex border-b border-border-subtle px-2 overflow-x-auto">
        {tabsWithCounts.map(tab => (
          <button
            key={tab.id}
            onClick={() => onTabChange(tab.id as "sources" | "evidence" | "law" | "reasoning")}
            className={`flex items-center gap-1.5 px-3 py-2 text-sm font-medium transition rounded-t-base -mb-px ${activeTab === tab.id
              ? "border-b-2 border-accent text-accent bg-surface-base"
              : "text-text-muted hover:text-text-primary hover:bg-surface-elevated/50"
            }`}
            aria-selected={activeTab === tab.id}
          >
            <tab.icon className="h-4 w-4" aria-hidden="true" />
            {tab.label}
            {tab.count > 0 && (
              <span className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${activeTab === tab.id ? "bg-accent text-shell-bg" : "bg-surface-elevated text-text-muted"}`}>
                {tab.count}
              </span>
            )}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto p-4">
        {activeTab === "sources" && <SourcesTab caseState={caseState} documents={documents} expandedSource={expandedSource} onExpand={setExpandedSource} />}
        {activeTab === "evidence" && <EvidenceTab caseState={caseState} />}
        {activeTab === "law" && <LawTab caseState={caseState} />}
        {activeTab === "reasoning" && <ReasoningTab caseState={caseState} />}
      </div>
    </aside>
  );
}

interface SourceCardProps {
  type: "statute" | "precedent";
  title: string;
  citation?: string | null;
  provenance?: string;
  excerpt?: string;
  metadata?: { court?: string | null; date?: string | null; binding_status?: string | null };
  onExpand: () => void;
  expanded: boolean;
}

function SourceCard({ type, title, citation, provenance, excerpt, metadata, onExpand, expanded }: SourceCardProps) {
  return (
    <article className="rounded-xl border border-border-default bg-surface-base p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <span className={`text-xs font-semibold uppercase tracking-[0.18em] ${type === "statute" ? "text-semantic-statute" : "text-semantic-precedent"}`}>
              {type === "statute" ? "STATUTE" : "PRECEDENT"}
            </span>
            <h4 className="text-sm font-semibold text-text-primary truncate">{title}</h4>
            {citation && <span className="text-xs font-mono text-text-muted">{citation}</span>}
          </div>
          {metadata && (metadata.court || metadata.date || metadata.binding_status) && (
            <div className="text-xs text-text-muted flex flex-wrap gap-3">
              {metadata.court && <span><strong>Court:</strong> {metadata.court}</span>}
              {metadata.date && <span><strong>Date:</strong> {metadata.date}</span>}
              {metadata.binding_status && (
                <span className="rounded-full border border-semantic-precedent/30 bg-semantic-precedent/10 px-1.5 py-0.5 text-[10px] font-semibold text-semantic-precedent">
                  {metadata.binding_status}
                </span>
              )}
            </div>
          )}
          {excerpt && (
            <p className="mt-2 text-sm text-text-secondary line-clamp-3">{excerpt}{excerpt.length >= 200 ? "…" : ""}</p>
          )}
        </div>
        <button
          onClick={onExpand}
          className="flex-shrink-0 p-1.5 rounded-base hover:bg-surface-elevated transition text-text-muted"
          aria-label={expanded ? "Collapse" : "Expand"}
          aria-expanded={expanded}
        >
          <CaretDown className={`h-4 w-4 transition-transform ${expanded ? "rotate-180" : ""}`} />
        </button>
      </div>
      {expanded && provenance && (
        <div className="mt-3 pt-3 border-t border-border-subtle">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-semibold uppercase tracking-[0.18em] text-text-muted">Full source</span>
            <a href={provenance} target="_blank" rel="noreferrer" className="text-xs text-accent hover:underline flex items-center gap-1">
              <Link className="h-3 w-3" />
              Open official source
            </a>
          </div>
        </div>
      )}
    </article>
  );
}

interface DocumentSourceCardProps {
  document: CaseDocument;
  onExpand: (id: string) => void;
  expanded: boolean;
}

function DocumentSourceCard({ document, onExpand, expanded }: DocumentSourceCardProps) {
  const formatBytes = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  };

  const statusColors: Record<string, string> = {
    extracted: "border-emerald-900/30 bg-emerald-950/10 text-emerald-300",
    extracting: "border-sky-900/30 bg-sky-950/10 text-sky-300",
    pending: "border-border-subtle bg-surface-base text-text-muted",
    ocr_required: "border-amber-900/30 bg-amber-950/10 text-amber-300",
    failed: "border-rose-900/30 bg-rose-950/10 text-rose-300",
  };

  return (
    <article className="rounded-xl border border-border-default bg-surface-base p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <span className="text-xs font-semibold uppercase tracking-[0.18em] text-text-muted">DOCUMENT</span>
            <h4 className="text-sm font-semibold text-text-primary truncate">{document.display_name}</h4>
          </div>
          <p className="text-xs text-text-muted flex flex-wrap gap-3">
            <span>{document.media_type}</span>
            <span>{formatBytes(document.size_bytes)}</span>
            <span>{document.page_count ? `${document.page_count} page${document.page_count !== 1 ? "s" : ""}` : "page count unavailable"}</span>
            <span className={`rounded-full border px-1.5 py-0.5 text-[10px] font-semibold uppercase ${statusColors[document.extraction_status] || statusColors.pending}`}>
              {document.extraction_status.replace("_", " ")}
            </span>
          </p>
          <p className="text-xs text-text-muted mt-1">{new Date(document.uploaded_at).toLocaleString()}</p>
          {document.warnings.map((w: string, i: number) => (
            <p key={i} className="mt-1 text-xs text-amber-200 flex items-center gap-1">
              <WarningCircle className="h-3 w-3" /> {w}
            </p>
          ))}
        </div>
        <button
          onClick={() => onExpand(document.document_id)}
          className="flex-shrink-0 p-1.5 rounded-base hover:bg-surface-elevated transition text-text-muted"
          aria-label={expanded ? "Collapse" : "Expand"}
          aria-expanded={expanded}
        >
          <CaretDown className={`h-4 w-4 transition-transform ${expanded ? "rotate-180" : ""}`} />
        </button>
      </div>
      {expanded && (
        <div className="mt-3 pt-3 border-t border-border-subtle">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-semibold uppercase tracking-[0.18em] text-text-muted">Actions</span>
          </div>
          <div className="flex gap-2">
            <Button variant="secondary" size="sm" onClick={() => {}}>Open source</Button>
            <Button variant="ghost" size="sm" onClick={() => {}}>View evidence</Button>
          </div>
        </div>
      )}
    </article>
  );
}

interface SourcesTabProps {
  caseState: CaseState | null;
  documents: CaseDocument[];
  expandedSource: string | null;
  onExpand: (id: string) => void;
}

function SourcesTab({ caseState, documents, expandedSource, onExpand }: SourcesTabProps) {
  if (!caseState) return <EmptyState message="No case loaded" />;

  return (
    <div className="space-y-4">
      {caseState.retrieved_authorities?.length > 0 && (
        <section className="space-y-3">
          <h3 className="text-xs font-semibold uppercase tracking-[0.18em] text-text-muted mb-2 flex items-center gap-2">
            <Building className="h-3 w-3 text-semantic-statute" />
            Statutes ({caseState.retrieved_authorities.filter((a) => a.source_type === "statute").length})
          </h3>
          {caseState.retrieved_authorities
            .filter((a) => a.source_type === "statute")
            .map((auth) => (
              <SourceCard
                key={auth.id}
                type="statute"
                title={auth.title ?? auth.citation ?? "Statute"}
                citation={auth.citation}
                provenance={auth.provenance}
                excerpt={auth.exact_text?.slice(0, 200)}
                onExpand={() => onExpand(auth.id)}
                expanded={expandedSource === auth.id}
              />
            ))}
        </section>
      )}

      {caseState.retrieved_authorities?.length > 0 && (
        <section className="space-y-3">
          <h3 className="text-xs font-semibold uppercase tracking-[0.18em] text-text-muted mb-2 flex items-center gap-2">
            <Gavel className="h-3 w-3 text-semantic-precedent" />
            Precedents ({caseState.retrieved_authorities.filter((a) => a.source_type === "case_law").length})
          </h3>
          {caseState.retrieved_authorities
            .filter((a) => a.source_type === "case_law")
            .map((auth) => (
              <SourceCard
                key={auth.id}
                type="precedent"
                title={auth.title}
                citation={auth.citation}
                provenance={auth.provenance}
                excerpt={auth.exact_text?.slice(0, 200)}
                metadata={{ court: auth.court, date: auth.decision_date, binding_status: auth.binding_status }}
                onExpand={() => onExpand(auth.id)}
                expanded={expandedSource === auth.id}
              />
            ))}
        </section>
      )}

      {documents.length > 0 && (
        <section className="space-y-3">
          <h3 className="text-xs font-semibold uppercase tracking-[0.18em] text-text-muted mb-2 flex items-center gap-2">
            <FolderOpen className="h-3 w-3 text-text-muted" />
            Documents ({documents.length})
          </h3>
          {documents.map((doc) => (
            <DocumentSourceCard key={doc.document_id} document={doc} onExpand={onExpand} expanded={expandedSource === doc.document_id} />
          ))}
        </section>
      )}

      {!caseState?.retrieved_authorities?.length && documents.length === 0 && (
        <EmptyState message="No sources yet. Run analysis or attach documents." />
      )}
    </div>
  );
}

interface EvidenceItem {
  id: string;
  description: string;
  exact_text?: string;
  source_text?: string;
  relations?: string[];
}

interface EvidenceTabProps {
  caseState: Pick<CaseState, "evidence"> | null;
}

function EvidenceTab({ caseState }: EvidenceTabProps) {
  if (!caseState?.evidence?.length) return <EmptyState message="No evidence extracted yet. Attach documents and run analysis." />;

  return (
    <div className="space-y-3">
      {caseState.evidence.map((evidence: EvidenceItem) => (
        <article key={evidence.id} className="rounded-xl border border-border-default bg-surface-base p-4">
          <div className="flex items-start justify-between gap-3">
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 mb-1">
                <span className="text-xs font-semibold uppercase tracking-[0.18em] text-semantic-evidence">EVIDENCE</span>
                <h4 className="text-sm font-semibold text-text-primary">{evidence.description}</h4>
              </div>
              <p className="text-sm text-text-secondary line-clamp-3">{"\""}{evidence.exact_text || evidence.source_text}{"\""}</p>
              <div className="mt-2 flex flex-wrap gap-2">
                <span className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${evidence.relations?.includes("supports") ? "border-emerald-900/30 bg-emerald-950/10 text-emerald-300" : evidence.relations?.includes("contradicts") ? "border-rose-900/30 bg-rose-950/10 text-rose-300" : "border-border-subtle text-text-muted"}`}>
                  {evidence.relations?.[0] || "unclear"}
                </span>
              </div>
            </div>
            <button className="flex-shrink-0 p-1.5 rounded-base hover:bg-surface-elevated transition text-text-muted" aria-label="Open evidence">
              <FileText className="h-4 w-4" />
            </button>
          </div>
        </article>
      ))}
    </div>
  );
}

interface AuthorityItem {
  id: string;
  title: string;
  citation?: string | null;
  source_type: "statute" | "case_law";
  exact_text?: string | null;
  court?: string | null;
  decision_date?: string | null;
  binding_status?: string | null;
  provenance?: string;
}

interface LawTabProps {
  caseState: Pick<CaseState, "retrieved_authorities"> | null;
}

function LawTab({ caseState }: LawTabProps) {
  if (!caseState?.retrieved_authorities?.length) return <EmptyState message="No legal authorities retrieved yet. Run analysis to search statutes and precedent." />;

  return (
    <div className="space-y-4">
      <section>
        <h3 className="text-xs font-semibold uppercase tracking-[0.18em] text-text-muted mb-3 flex items-center gap-2">
          <Building className="h-3 w-3 text-semantic-statute" />
          Statutes
        </h3>
        {caseState.retrieved_authorities
          .filter((a: AuthorityItem) => a.source_type === "statute")
          .map((auth: AuthorityItem) => (
            <article key={auth.id} className="rounded-xl border border-border-default bg-surface-base p-3">
              <div className="flex items-center gap-2 mb-1">
                <span className="text-xs font-semibold uppercase tracking-[0.18em] text-semantic-statute">STATUTE</span>
                <span className="text-sm font-semibold text-text-primary">{auth.title}</span>
                {auth.citation && <span className="text-xs font-mono text-text-muted">{auth.citation}</span>}
              </div>
              {auth.exact_text && <p className="text-sm text-text-secondary line-clamp-2">{auth.exact_text.slice(0, 300)}</p>}
              <div className="mt-2 flex gap-2">
                <Button variant="ghost" size="sm">Open section</Button>
                <Button variant="ghost" size="sm">View full Act</Button>
              </div>
            </article>
          ))}
      </section>

      <section>
        <h3 className="text-xs font-semibold uppercase tracking-[0.18em] text-text-muted mb-3 flex items-center gap-2">
          <Gavel className="h-3 w-3 text-semantic-precedent" />
          Precedent
        </h3>
        {caseState.retrieved_authorities
          .filter((a: AuthorityItem) => a.source_type === "case_law")
          .map((auth: AuthorityItem) => (
            <article key={auth.id} className="rounded-xl border border-border-default bg-surface-base p-3">
              <div className="flex items-center gap-2 mb-1">
                <span className="text-xs font-semibold uppercase tracking-[0.18em] text-semantic-precedent">PRECEDENT</span>
                <span className="text-sm font-semibold text-text-primary">{auth.title}</span>
                {auth.citation && <span className="text-xs font-mono text-text-muted">{auth.citation}</span>}
              </div>
              <p className="text-xs text-text-muted flex flex-wrap gap-3">
                {auth.court && <span>Court: {auth.court}</span>}
                {auth.decision_date && <span>Date: {auth.decision_date}</span>}
                {auth.binding_status && <span className="rounded-full border border-semantic-precedent/30 bg-semantic-precedent/10 px-1.5 py-0.5 text-[10px] font-semibold text-semantic-precedent">{auth.binding_status}</span>}
              </p>
              <div className="mt-2 flex gap-2">
                <Button variant="ghost" size="sm">Open judgment</Button>
                <Button variant="ghost" size="sm">View paragraphs</Button>
              </div>
            </article>
          ))}
      </section>
    </div>
  );
}

interface SupportMatrixItem {
  issue: string;
  established_facts?: unknown[];
  candidate_facts?: unknown[];
  supporting_evidence?: unknown[];
  contradicting_evidence?: unknown[];
  statutes?: unknown[];
  supporting_precedent?: unknown[];
  adverse_precedent?: unknown[];
  arguments?: unknown[];
  case_turns?: unknown[];
  missing_facts?: unknown[];
  research_gaps?: unknown[];
  evidence_sufficiency?: string;
}

interface ReasoningTabProps {
  caseState: Pick<CaseState, "support_matrices" | "contradictions" | "research_gaps"> | null;
}

function ReasoningTab({ caseState }: ReasoningTabProps) {
  if (!caseState) return <EmptyState message="No case loaded" />;

  return (
    <div className="space-y-4">
      <section>
        <h3 className="text-xs font-semibold uppercase tracking-[0.18em] text-text-muted mb-3 flex items-center gap-2">
          <Scales className="h-3 w-3 text-semantic-analysis" />
          Support Matrices
        </h3>
        {caseState.support_matrices?.length > 0 ? (
          <div className="space-y-3">
            {caseState.support_matrices.map((matrix: SupportMatrixItem, i: number) => (
              <details key={i} className="rounded-xl border border-border-default bg-surface-base p-3" open>
                <summary className="cursor-pointer flex items-center justify-between text-sm font-semibold text-text-primary">
                  <span>{matrix.issue}</span>
                  <CaretDown className="h-4 w-4 text-text-muted" />
                </summary>
                <div className="mt-3 grid gap-2 sm:grid-cols-2">
                  {[
                    ["Established facts", matrix.established_facts?.length ?? 0, "semantic-fact"],
                    ["Candidate facts", matrix.candidate_facts?.length ?? 0, "semantic-evidence"],
                    ["Supporting evidence", matrix.supporting_evidence?.length ?? 0, "semantic-evidence"],
                    ["Contradicting evidence", matrix.contradicting_evidence?.length ?? 0, "semantic-contradiction"],
                    ["Statutes", matrix.statutes?.length ?? 0, "semantic-statute"],
                    ["Supporting precedent", matrix.supporting_precedent?.length ?? 0, "semantic-precedent"],
                    ["Adverse precedent", matrix.adverse_precedent?.length ?? 0, "semantic-contradiction"],
                    ["Arguments", matrix.arguments?.length ?? 0, "semantic-analysis"],
                    ["Case turns", matrix.case_turns?.length ?? 0, "accent"],
                    ["Missing facts", matrix.missing_facts?.length ?? 0, "semantic-missing"],
                    ["Research gaps", matrix.research_gaps?.length ?? 0, "semantic-uncertainty"],
                  ].map(([label, count]) => (
                    <div key={label} className="rounded-lg border border-border-default bg-surface-base p-3">
                      <p className="text-[10px] font-semibold uppercase tracking-wide text-text-muted">{label}</p>
                      <p className="text-lg font-semibold text-text-primary">{count}</p>
                    </div>
                  ))}
                </div>
                <p className="mt-2 text-xs text-text-muted">Evidence sufficiency: {matrix.evidence_sufficiency?.replaceAll("_", " ")}</p>
              </details>
            ))}
          </div>
        ) : (
          <p className="text-sm text-text-muted">No support matrices generated yet. Run analysis to generate grounded issue views.</p>
        )}
      </section>

      {caseState.contradictions?.length > 0 && (
        <section>
          <h3 className="text-xs font-semibold uppercase tracking-[0.18em] text-text-muted mb-3 flex items-center gap-2">
            <WarningCircle className="h-3 w-3 text-semantic-contradiction" />
            Contradictions
          </h3>
          <div className="space-y-2">
            {caseState.contradictions.map((c: { id: string; description: string; explanation?: string; materiality: string }, i: number) => (
              <article key={i} className="rounded-xl border border-semantic-contradiction/30 bg-semantic-contradiction/5 p-3">
                <div className="flex items-center gap-2 mb-1">
                  <WarningCircle className="h-3 w-3 text-semantic-contradiction" />
                  <span className="text-sm font-semibold text-semantic-contradiction">Contradiction</span>
                  <span className="rounded-full border border-semantic-contradiction/30 bg-semantic-contradiction/10 px-1.5 py-0.5 text-[10px] font-semibold text-semantic-contradiction">{c.materiality}</span>
                </div>
                <p className="text-sm text-text-secondary">{c.description}</p>
                {c.explanation && <p className="mt-1 text-xs text-text-muted">{c.explanation}</p>}
              </article>
            ))}
          </div>
        </section>
      )}

      {caseState.research_gaps?.length > 0 && (
        <section>
          <h3 className="text-xs font-semibold uppercase tracking-[0.18em] text-text-muted mb-3 flex items-center gap-2">
            <Clock className="h-3 w-3 text-semantic-uncertainty" />
            Research Gaps
          </h3>
          <div className="space-y-2">
            {caseState.research_gaps.map((gap: { description: string; reason: string }, i: number) => (
              <article key={i} className="rounded-xl border border-semantic-uncertainty/30 bg-semantic-uncertainty/5 p-3">
                <p className="text-sm font-medium text-semantic-uncertainty">{gap.description}</p>
                <p className="mt-1 text-xs text-text-muted">{gap.reason}</p>
              </article>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

function EmptyState({ message }: { message: string }) {
  return (
    <div className="rounded-xl border border-dashed border-border-subtle bg-surface-base/50 p-8 text-center">
      <p className="text-sm font-medium text-text-secondary">{message}</p>
    </div>
  );
}