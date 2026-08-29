"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { deleteCaseDocument, getDocumentSource, getReasoningGraph, listCaseDocuments, listEvidenceCards, uploadCaseDocument } from "@/lib/api";
import type { CaseDocument, CaseState, DocumentSource, EvidenceCard, ReasoningGraphSummary, SupportMatrix } from "@/lib/types";

const accepted = ".pdf,.txt,.md,text/plain,text/markdown,application/pdf";

function formatBytes(value: number) {
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / 1024 / 1024).toFixed(1)} MB`;
}

function getStatusConfig(status: string) {
  const configs: Record<string, { label: string; tone: string; description: string }> = {
    extracted: { label: "Ready", tone: "text-emerald-300 border-emerald-900", description: "Text extracted and indexed" },
    extracting: { label: "Extracting", tone: "text-sky-300 border-sky-900", description: "Processing document content" },
    pending: { label: "Pending", tone: "text-slate-400 border-slate-700", description: "Queued for processing" },
    ocr_required: { label: "OCR required", tone: "text-amber-300 border-amber-900", description: "Scanned PDF — text extraction needs OCR" },
    failed: { label: "Failed", tone: "text-rose-300 border-rose-900", description: "Extraction failed" },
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
    <section className="rounded-2xl border border-dashed border-slate-800 bg-slate-950/30 p-5">
      <p className="text-sm font-medium text-slate-300">Documents and evidence</p>
      <p className="mt-2 text-sm text-slate-500">Start a case first, then attach PDF, text, or Markdown evidence to that case only.</p>
    </section>
  );

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-950/50 p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-emerald-300">Case evidence</p>
          <h2 className="mt-2 text-xl font-semibold text-white">Documents, source text, and reasoning map</h2>
          <p className="mt-1 text-sm text-slate-400">Uploaded content is untrusted evidence. It never becomes an instruction or legal authority.</p>
        </div>
        <button onClick={() => input.current?.click()} className="rounded-lg bg-emerald-400 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-emerald-300">Choose files</button>
      </div>
      <input ref={input} type="file" multiple accept={accepted} className="hidden" onChange={(event) => { for (const file of Array.from(event.target.files ?? [])) void upload(file); event.currentTarget.value = ""; }} />
      <div
        onDragEnter={(event) => { event.preventDefault(); setDragging(true); }}
        onDragOver={(event) => event.preventDefault()}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => { event.preventDefault(); setDragging(false); for (const file of Array.from(event.dataTransfer.files)) void upload(file); }}
        className={`mt-4 rounded-xl border border-dashed p-5 text-center transition ${dragging ? "border-emerald-400 bg-emerald-950/30" : "border-slate-700 bg-slate-900/30"}`}
      >
        <p className="text-sm text-slate-300">Drop PDF, TXT, or Markdown files here</p>
        <p className="mt-1 text-xs text-slate-500">Up to 50 MB each · scanned PDFs are marked OCR required</p>
      </div>
      {busy && <p role="status" className="mt-3 text-sm text-sky-300">● {busy}</p>}
      {error && <p role="alert" className="mt-3 rounded-lg border border-rose-900/60 bg-rose-950/20 p-3 text-sm text-rose-200">{error}</p>}

      <div className="mt-5 grid gap-4 xl:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Attached documents</p>
          <div className="mt-2 space-y-2">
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
              <p className="rounded-lg border border-dashed border-slate-800 p-4 text-sm text-slate-500">No documents attached yet.</p>
            )}
          </div>
        </div>
        <SourceViewer source={source} />
      </div>

      <div className="mt-6 border-t border-slate-800 pt-5">
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Relevant evidence</p>
        <div className="mt-3 grid gap-3 md:grid-cols-2">
          {evidence.slice(0, 8).map((card) => (
            <EvidenceItem key={card.chunk_id} card={card} onOpen={async () => {
              setBusy("Loading evidence source");
              try { setSource(await getDocumentSource(caseId, card.document_id)); }
              catch (caught) { setError(caught instanceof Error ? caught.message : "Evidence source could not be loaded."); }
              finally { setBusy(null); }
            }} />
          ))}
          {!evidence.length && <p className="text-sm text-slate-500">Evidence excerpts appear after a document is extracted.</p>}
        </div>
      </div>

      <ReasoningMap graph={graph} stale={caseState?.analysis_stale ?? false} />
    </section>
  );
}

function DocumentRow({ document, onOpen, onDelete }: { document: CaseDocument; onOpen: () => void; onDelete: () => void }) {
  const statusConfig = getStatusConfig(document.extraction_status);
  return (
    <article className="rounded-xl border border-slate-800 bg-slate-900/50 p-3">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-sm font-medium text-slate-100">{document.display_name}</p>
          <p className="mt-1 text-xs text-slate-500">
            {document.media_type} · {formatBytes(document.size_bytes)} ·
            {document.page_count ? `${document.page_count} page${document.page_count === 1 ? "" : "s"}` : "page count unavailable"}
          </p>
          <p className="mt-1 text-xs text-slate-600">{new Date(document.uploaded_at).toLocaleString()}</p>
        </div>
        <span className={`whitespace-nowrap rounded-full border px-2 py-0.5 text-[10px] uppercase ${statusConfig.tone}`}>
          {statusConfig.label}
        </span>
      </div>
      {document.warnings.map((warning) => (
        <p key={warning} className="mt-2 text-xs text-amber-200">{warning}</p>
      ))}
      <div className="mt-3 flex gap-3">
        <button onClick={onOpen} className="text-xs font-medium text-sky-300 hover:text-sky-200">Open source</button>
        <button onClick={onDelete} className="text-xs font-medium text-rose-300 hover:text-rose-200">Delete</button>
      </div>
      <p className="mt-2 text-xs text-slate-500">{statusConfig.description}</p>
    </article>
  );
}

function SourceViewer({ source }: { source: DocumentSource | null }) {
  if (!source) return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/30 p-4">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Source inspection</p>
      <p className="mt-6 text-sm text-slate-500">Open a document to inspect exact extracted text with page and line provenance.</p>
    </div>
  );

  return (
    <div className="max-h-[32rem] overflow-auto rounded-xl border border-slate-800 bg-slate-900/30 p-4">
      <div className="flex items-start justify-between gap-3 mb-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-emerald-300">Source text</p>
          <p className="mt-1 text-sm font-medium text-white">{source.document.display_name}</p>
          <p className="mt-1 text-xs text-slate-500">This is extracted source material, not system analysis.</p>
        </div>
        <span className={`whitespace-nowrap rounded-full border px-2 py-0.5 text-[10px] uppercase ${getStatusConfig(source.document.extraction_status).tone}`}>
          {getStatusConfig(source.document.extraction_status).label}
        </span>
      </div>
      <div className="space-y-4">
        {source.source_sections.map((section) => (
          <article id={`evidence-${section.chunk_id}`} key={section.chunk_id} className="border-l-2 border-emerald-900 pl-3">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">
              {section.page_start != null ? `Page ${section.page_start}` : `Lines ${section.line_start ?? "?"}–${section.line_end ?? "?"}`} · {section.evidence_type}
            </p>
            <pre className="mt-2 whitespace-pre-wrap font-sans text-sm leading-6 text-slate-200">{section.exact_text}</pre>
          </article>
        ))}
      </div>
    </div>
  );
}

function EvidenceItem({ card, onOpen }: { card: EvidenceCard; onOpen: () => void }) {
  const relation = card.relations[0] ?? "unclear";
  const tone = relation === "supports" ? "text-emerald-300" : relation === "contradicts" ? "text-rose-300" : relation === "mentions" ? "text-sky-300" : "text-amber-300";
  return (
    <article className="rounded-xl border border-slate-800 bg-slate-900/40 p-3">
      <div className="flex items-center justify-between gap-2">
        <p className="truncate text-xs font-medium text-slate-300">{card.document_name}</p>
        <span className={`text-[10px] font-semibold uppercase ${tone}`}>{relation}</span>
      </div>
      <p className="mt-2 line-clamp-4 text-sm leading-5 text-slate-300">{card.exact_text}</p>
      <button onClick={onOpen} className="mt-3 text-xs text-sky-300">View {card.page_start ? `page ${card.page_start}` : "source"}</button>
    </article>
  );
}

function ReasoningMap({ graph, stale }: { graph: ReasoningGraphSummary | null; stale: boolean }) {
  return (
    <div className="mt-6 border-t border-slate-800 pt-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-violet-300">Reasoning map</p>
          <p className="mt-1 text-sm text-slate-400">A validated support view—not hidden reasoning or a case prediction.</p>
        </div>
        {(stale || graph?.stale) && <span className="rounded-full border border-amber-900 px-2 py-1 text-[10px] uppercase text-amber-300">Analysis stale</span>}
      </div>
      {graph ? (
        <div className="mt-4 space-y-4">
          <p className="text-xs text-slate-500">{graph.node_count} nodes · {graph.edge_count} relationships · validation {graph.validation.valid ? "passed" : "failed"}</p>
          {graph.support_matrices.map((matrix) => <Matrix key={matrix.issue_id} matrix={matrix} />)}
        </div>
      ) : (
        <p className="mt-4 text-sm text-slate-500">The reasoning map becomes available when validated case analysis or document evidence exists.</p>
      )}
    </div>
  );
}

function Matrix({ matrix }: { matrix: SupportMatrix }) {
  const groups = [
    ["Established facts", matrix.established_facts],
    ["Candidate facts", matrix.candidate_facts],
    ["Evidence", [...matrix.supporting_evidence, ...matrix.contradicting_evidence]],
    ["Statutes", matrix.statutes],
    ["Case law", matrix.supporting_precedent],
    ["Adverse case law", matrix.adverse_precedent],
    ["Arguments", matrix.arguments],
    ["Uncertainties", [...matrix.missing_facts, ...matrix.research_gaps]],
    ["Case turns", matrix.case_turns],
  ] as const;

  return (
    <details className="rounded-xl border border-violet-900/40 bg-violet-950/10 p-4" open>
      <summary className="cursor-pointer text-sm font-semibold text-violet-100">{matrix.issue}</summary>
      <p className="mt-2 text-xs text-slate-500">Evidence sufficiency: {matrix.evidence_sufficiency.replaceAll("_", " ")}</p>
      {matrix.evidence_gaps.map((gap) => (
        <p key={gap} className="mt-1 text-xs text-amber-200">Evidence gap: {gap}</p>
      ))}
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        {groups.map(([label, nodes]) => (
          <div key={label} className="rounded-lg border border-slate-800 p-3">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">{label}</p>
            {nodes.length ? nodes.slice(0, 4).map((node) => (
              <p key={node.node_id} className="mt-2 text-xs leading-5 text-slate-300">{node.text ?? node.label}{node.hypothetical ? " (hypothetical)" : ""}</p>
            )) : (
              <p className="mt-2 text-xs text-slate-600">None linked</p>
            )}
          </div>
        ))}
      </div>
    </details>
  );
}