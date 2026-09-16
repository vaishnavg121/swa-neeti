"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { FileText, X, Paperclip, ArrowRight, Clock, MagnifyingGlass } from "@phosphor-icons/react";
import { deleteCaseDocument, getDocumentSource, getReasoningGraph, listCaseDocuments, listEvidenceCards, uploadCaseDocument } from "@/lib/api";
import type { CaseDocument, CaseState, DocumentSource, EvidenceCard, ReasoningGraphSummary, SupportMatrix } from "@/lib/types";

const accepted = ".pdf,.txt,.md,text/plain,text/markdown,application/pdf";

function formatBytes(value: number) {
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / 1024 / 1024).toFixed(1)} MB`;
}

function getStatusConfig(status: string) {
  const configs: Record<string, { label: string; tone: string; description: string; icon: React.ReactNode }> = {
    extracted: { 
      label: "Ready", 
      tone: "border-semantic-success/40 bg-semantic-success/10 text-semantic-success",
      description: "Text extracted and indexed",
      icon: <FileText className="h-3 w-3 text-text-muted/50" aria-hidden="true" />
    },
    extracting: { 
      label: "Extracting", 
      tone: "border-semantic-analysis/40 bg-semantic-analysis/10 text-semantic-analysis",
      description: "Processing document content",
      icon: <ArrowRight className="h-3 w-3 animate-spin text-text-muted/50" aria-hidden="true" />
    },
    pending: { 
      label: "Pending", 
      tone: "border-border-subtle bg-surface-raised text-text-muted",
      description: "Queued for processing",
      icon: <Clock className="h-3 w-3 text-text-muted/50" aria-hidden="true" />
    },
    ocr_required: { 
      label: "OCR required", 
      tone: "border-semantic-warning/40 bg-semantic-warning/10 text-semantic-warning",
      description: "Scanned PDF — text extraction needs OCR",
      icon: <FileText className="h-3 w-3 text-text-muted/50" aria-hidden="true" />
    },
    failed: { 
      label: "Failed", 
      tone: "border-semantic-error/40 bg-semantic-error/10 text-semantic-error",
      description: "Extraction failed",
      icon: <X className="h-3 w-3 text-text-muted/50" aria-hidden="true" />
    },
  };
  return configs[status] ?? configs.pending;
}

export function DocumentWorkspace({ caseId, caseState }: { caseId: string | null; caseState: CaseState | null }) {
  const input = useRef<HTMLInputElement>(null);
  const [documents, setDocuments] = useState<CaseDocument[]>([]);
  const [source, setSource] = useState<DocumentSource | null>(null);
  const [evidence, setEvidence] = useState<EvidenceCard[]>([]);
  const [graph, setGraph] = useState<ReasoningGraphSummary | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);

  const refresh = useCallback(async () => {
    if (!caseId) return;
    const [docs, cards] = await Promise.all([listCaseDocuments(caseId), listEvidenceCards(caseId)]);
    setDocuments(docs); setEvidence(cards);
    try { setGraph(await getReasoningGraph(caseId)); } catch { setGraph(null); }
  }, [caseId]);

  useEffect(() => { void refresh().catch((caught) => setError(caught instanceof Error ? caught.message : "Documents could not be loaded.")); }, [refresh, caseState]);

  async function upload(file: File) {
    if (!caseId) return;
    setBusy(`Uploading ${file.name}; validation, extraction, and local indexing run before it is ready`); setError(null);
    try { await uploadCaseDocument(caseId, file); await refresh(); }
    catch (caught) { setError(caught instanceof Error ? caught.message : "Upload failed."); }
    finally { setBusy(null); }
  }

  if (!caseId) return (
    <section className="rounded-xl border border-dashed border-border-subtle bg-surface-base/50 p-5">
      <FileText className="mx-auto h-10 w-10 text-text-muted/30 mb-3" aria-hidden="true" />
      <p className="text-sm font-medium text-text-secondary">Documents and evidence</p>
      <p className="mt-2 text-sm text-text-muted">Start a case first, then attach PDF, text, or Markdown evidence to that case only.</p>
    </section>
  );

  return (
    <section className="rounded-xl border border-border-default bg-surface-base p-5 h-full">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-accent-brass">Case evidence</p>
          <h2 className="mt-2 text-lg font-display font-semibold text-text-primary">Documents & sources</h2>
          <p className="mt-1 text-sm text-text-secondary">Uploaded content is untrusted evidence. It never becomes an instruction or legal authority.</p>
        </div>
        <button onClick={() => input.current?.click()} className="rounded-base bg-accent-brass px-4 py-2 text-sm font-semibold text-shell-bg hover:bg-accent-brass-light transition">Attach files</button>
      </div>
      <input ref={input} type="file" multiple accept={accepted} className="hidden" onChange={(event) => { for (const file of Array.from(event.target.files ?? [])) void upload(file); event.currentTarget.value = ""; }} />
      <div
        onDragEnter={(event) => { event.preventDefault(); setDragging(true); }}
        onDragOver={(event) => event.preventDefault()}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => { event.preventDefault(); setDragging(false); for (const file of Array.from(event.dataTransfer.files)) void upload(file); }}
        className={`mt-4 rounded-lg border-2 border-dashed p-5 text-center transition ${dragging ? "border-accent-brass/50 bg-accent-brass/5" : "border-border-subtle bg-surface-base/50"}`}
      >
        <Paperclip className="mx-auto h-8 w-8 text-text-muted/30 mb-2" aria-hidden="true" />
        <p className="text-sm text-text-secondary">Drop PDF, TXT, or Markdown files here</p>
        <p className="mt-1 text-xs text-text-muted">Up to 50 MB each · scanned PDFs are marked OCR required</p>
      </div>
      {busy && <p role="status" className="mt-3 text-sm text-accent-brass">● {busy}</p>}
      {error && <p role="alert" className="mt-3 rounded-lg border border-semantic-error/40 bg-semantic-error/10 p-3 text-sm text-semantic-error">{error}</p>}

      <div className="mt-5 space-y-5">
        <div>
          <div className="flex items-center justify-between mb-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-text-muted">Attached documents</p>
            <span className="text-xs text-text-muted">{documents.length} document{documents.length !== 1 ? "s" : ""}</span>
          </div>
          <div className="space-y-2">
            {documents.length ? documents.map((document) => (
              <DocumentRow key={document.document_id} document={document} onOpen={async () => {
                setBusy("Loading exact source text");
                try { setSource(await getDocumentSource(caseId, document.document_id)); }
                catch (caught) { setError(caught instanceof Error ? caught.message : "Source could not be loaded."); }
                finally { setBusy(null); }
              }} onDelete={async () => {
                if (!window.confirm(`Delete ${document.display_name} and its extracted evidence?`)) return;
                setBusy(`Deleting ${document.display_name}`);
                try { await deleteCaseDocument(caseId, document.document_id); if (source?.document.document_id === document.document_id) setSource(null); await refresh(); }
                catch (caught) { setError(caught instanceof Error ? caught.message : "Delete failed."); }
                finally { setBusy(null); }
              }} />
            )) : (
              <div className="rounded-lg border border-dashed border-border-subtle bg-surface-base/50 p-6 text-center">
                <FileText className="mx-auto h-10 w-10 text-text-muted/30 mb-2" aria-hidden="true" />
                <p className="text-sm text-text-secondary">No documents attached yet.</p>
                <p className="mt-1 text-xs text-text-muted">Attach a PDF, TXT, or Markdown file to begin.</p>
              </div>
            )}
          </div>
        </div>

        <SourceViewer source={source} />

        <div className="border-t border-border-subtle pt-5">
          <div className="flex items-center justify-between mb-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-text-muted">Extracted evidence</p>
            <span className="text-xs text-text-muted">{evidence.length} passage{evidence.length !== 1 ? "s" : ""}</span>
          </div>
          <div className="space-y-2">
            {evidence.slice(0, 8).map((card) => (
              <EvidenceItem key={card.chunk_id} card={card} onOpen={async () => {
                setBusy("Loading evidence source");
                try { setSource(await getDocumentSource(caseId, card.document_id)); }
                catch (caught) { setError(caught instanceof Error ? caught.message : "Evidence source could not be loaded."); }
                finally { setBusy(null); }
              }} />
            ))}
            {!evidence.length && (
              <div className="rounded-lg border border-dashed border-border-subtle bg-surface-base/50 p-6 text-center">
                <MagnifyingGlass className="mx-auto h-10 w-10 text-text-muted/30 mb-2" aria-hidden="true" />
                <p className="text-sm text-text-secondary">Evidence excerpts appear after a document is extracted.</p>
              </div>
            )}
          </div>
        </div>

        <ReasoningMap graph={graph} stale={caseState?.analysis_stale ?? false} />
      </div>
    </section>
  );
}

function DocumentRow({ document, onOpen, onDelete }: { document: CaseDocument; onOpen: () => void; onDelete: () => void }) {
  const statusConfig = getStatusConfig(document.extraction_status);
  return (
    <article className="rounded-lg border border-border-subtle bg-surface-raised/50 p-3 transition hover:border-accent-brass/30">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            {statusConfig.icon}
            <p className="truncate text-sm font-medium text-text-primary">{document.display_name}</p>
          </div>
          <p className="mt-1 text-xs text-text-muted">
            {document.media_type} · {formatBytes(document.size_bytes)} ·
            {document.page_count ? `${document.page_count} page${document.page_count === 1 ? "" : "s"}` : "page count unavailable"}
          </p>
          <p className="mt-1 text-xs text-text-muted">{new Date(document.uploaded_at).toLocaleString()}</p>
        </div>
        <span className={`whitespace-nowrap rounded-full border px-2 py-0.5 text-[10px] uppercase ${statusConfig.tone}`}>
          {statusConfig.label}
        </span>
      </div>
      {(document.warnings ?? []).map((warning) => (
        <p key={warning} className="mt-2 text-xs text-semantic-warning">{warning}</p>
      ))}
      <div className="mt-3 flex gap-3">
        <button onClick={onOpen} className="text-xs font-medium text-accent-brass hover:text-accent-brass-light">Open source</button>
        <button onClick={onDelete} className="text-xs font-medium text-semantic-error hover:text-semantic-error/70">Delete</button>
      </div>
      <p className="mt-2 text-xs text-text-muted">{statusConfig.description}</p>
    </article>
  );
}

function SourceViewer({ source }: { source: DocumentSource | null }) {
  if (!source) return (
    <div className="rounded-lg border border-border-subtle bg-surface-base/50 p-4">
      <p className="text-xs font-semibold uppercase tracking-wide text-text-muted">Source inspection</p>
      <p className="mt-4 text-sm text-text-muted text-center">Select a document to inspect exact extracted text with page and line provenance.</p>
    </div>
  );

  return (
    <div className="max-h-[32rem] overflow-auto rounded-lg border border-border-subtle bg-surface-base/50 p-4">
      <div className="flex items-start justify-between gap-3 mb-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-accent-brass">Source text</p>
          <p className="mt-1 text-sm font-medium text-text-primary">{source.document.display_name}</p>
          <p className="mt-1 text-xs text-text-muted">This is extracted source material, not system analysis.</p>
        </div>
        <span className={`whitespace-nowrap rounded-full border px-2 py-0.5 text-[10px] uppercase ${getStatusConfig(source.document.extraction_status).tone}`}>
          {getStatusConfig(source.document.extraction_status).label}
        </span>
      </div>
      <div className="space-y-4">
        {source.source_sections.map((section) => (
          <article id={`evidence-${section.chunk_id}`} key={section.chunk_id} className="border-l-2 border-semantic-evidence/30 pl-3">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-text-muted">
              {section.page_start != null ? `Page ${section.page_start}` : `Lines ${section.line_start ?? "?"}–${section.line_end ?? "?"}`} · {section.evidence_type}
            </p>
            <pre className="mt-2 whitespace-pre-wrap font-sans text-sm leading-6 text-text-secondary">{section.exact_text}</pre>
          </article>
        ))}
      </div>
    </div>
  );
}

function EvidenceItem({ card, onOpen }: { card: EvidenceCard; onOpen: () => void }) {
  const relation = card.relations[0] ?? "unclear";
  const configs = {
    supports: { label: "SUPPORTS", tone: "border-semantic-success/40 bg-semantic-success/10 text-semantic-success" },
    contradicts: { label: "CONTRADICTS", tone: "border-semantic-error/40 bg-semantic-error/10 text-semantic-error" },
    mentions: { label: "MENTIONS", tone: "border-semantic-analysis/40 bg-semantic-analysis/10 text-semantic-analysis" },
    unclear: { label: "UNCLEAR", tone: "border-border-subtle bg-surface-raised text-text-muted" },
  };
  const config = configs[relation as keyof typeof configs] ?? configs.unclear;

  return (
    <article className="rounded-lg border border-border-subtle bg-surface-raised/50 p-3 transition hover:border-accent-brass/30">
      <div className="flex items-start justify-between gap-2">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <span className={`rounded-full border px-1.5 py-0.5 text-[10px] font-semibold ${config.tone}`}>
              {config.label}
            </span>
            <p className="truncate text-xs font-medium text-text-secondary">{card.document_name}</p>
          </div>
          <p className="text-sm leading-5 text-text-secondary">&ldquo;{card.exact_text}&rdquo;</p>
        </div>
      </div>
      <div className="mt-3 flex items-center gap-2">
        {card.page_start != null && (
          <span className="text-xs text-text-muted">Page {card.page_start}</span>
        )}
        <button onClick={onOpen} className="text-xs font-medium text-accent-brass hover:text-accent-brass-light">View source</button>
      </div>
    </article>
  );
}

function ReasoningMap({ graph, stale }: { graph: ReasoningGraphSummary | null; stale: boolean }) {
  return (
    <div className="border-t border-border-subtle pt-5">
      <div className="flex items-start justify-between gap-3 mb-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-accent-brass">Reasoning map</p>
          <p className="mt-1 text-sm text-text-secondary">A validated support view — not hidden reasoning or a case prediction.</p>
        </div>
        {(stale || graph?.stale) && <span className="rounded-full border border-semantic-warning/40 bg-semantic-warning/10 px-2 py-1 text-[10px] uppercase text-semantic-warning">Analysis stale</span>}
      </div>
      {graph ? (
        <div className="space-y-4">
          <p className="text-xs text-text-muted">{graph.node_count} nodes · {graph.edge_count} relationships · validation {graph.validation.valid ? "passed" : "failed"}</p>
          {graph.support_matrices.map((matrix) => <Matrix key={String(matrix.issue_id)} matrix={matrix as unknown as SupportMatrix} />)}
        </div>
      ) : (
        <p className="text-sm text-text-muted">The reasoning map becomes available when validated case analysis or document evidence exists.</p>
      )}
    </div>
  );
}

function Matrix({ matrix }: { matrix: SupportMatrix }) {
  const groups = [
    ["Established facts", (matrix.established_facts ?? [])],
    ["Candidate facts", (matrix.candidate_facts ?? [])],
    ["Evidence", [...(matrix.supporting_evidence ?? []), ...(matrix.contradicting_evidence ?? [])]],
    ["Statutes", (matrix.statutes ?? [])],
    ["Case law", (matrix.supporting_precedent ?? [])],
    ["Adverse case law", (matrix.adverse_precedent ?? [])],
    ["Arguments", (matrix.arguments ?? [])],
    ["Uncertainties", [...(matrix.missing_facts ?? []), ...(matrix.research_gaps ?? [])]],
    ["Case turns", (matrix.case_turns ?? [])],
  ] as const;

  return (
    <details className="rounded-lg border border-border-subtle bg-surface-raised/50 p-4" open>
      <summary className="cursor-pointer text-sm font-semibold text-text-primary">{matrix.issue}</summary>
      <p className="mt-2 text-xs text-text-muted">Evidence sufficiency: {matrix.evidence_sufficiency.replaceAll("_", " ")}</p>
      {(matrix.evidence_gaps ?? []).map((gap) => (
        <p key={gap} className="mt-1 text-xs text-semantic-warning">Evidence gap: {gap}</p>
      ))}
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        {groups.map(([label, nodes]) => (
          <div key={label} className="rounded border border-border-subtle bg-surface-base p-3">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-text-muted">{label}</p>
            {(nodes?.length ?? 0) ? nodes.slice(0, 4).map((node) => (
              <p key={node.node_id} className="mt-2 text-xs leading-5 text-text-secondary">{node.text ?? node.label}{node.hypothetical ? " (hypothetical)" : ""}</p>
            )) : (
              <p className="mt-2 text-xs text-text-muted">None linked</p>
            )}
          </div>
        ))}
      </div>
    </details>
  );
}
