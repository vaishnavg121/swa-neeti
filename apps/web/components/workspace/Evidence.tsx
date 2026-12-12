import { useEffect, useState } from "react";
import { FileText, WarningCircle, CheckCircle, Question, Database } from "@phosphor-icons/react";
import { deleteCaseDocument, listCaseDocuments, listEvidenceCards, uploadCaseDocument } from "@/lib/api";
import type { CaseDocumentView, EvidenceCardView } from "@/lib/api";
import { useSourceInspector } from "./SourceInspector";

export function Evidence({ caseId, onChanged }: { caseId: string; onChanged?: () => void }) {
  const { inspectSource } = useSourceInspector();
  const [documents, setDocuments] = useState<CaseDocumentView[]>([]);
  const [cards, setCards] = useState<EvidenceCardView[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadMessage, setUploadMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [version, setVersion] = useState(0);

  const upload = async (file: File | undefined) => {
    if (!file) return;
    if (!/\.(pdf|txt|md)$/i.test(file.name)) {
      setUploadMessage({ kind: "error", text: "Only PDF, plain-text (.txt) and Markdown (.md) files are supported. Scanned images need OCR, which is not available." });
      return;
    }
    setUploading(true);
    setUploadMessage(null);
    try {
      await uploadCaseDocument(caseId, file);
      setUploadMessage({ kind: "ok", text: `${file.name} was added. Re-run the analysis so the research uses it.` });
      setVersion((v) => v + 1);
      onChanged?.();
    } catch (err) {
      setUploadMessage({ kind: "error", text: err instanceof Error ? err.message : "The document could not be uploaded." });
    } finally {
      setUploading(false);
    }
  };

  const remove = async (documentId: string, name: string) => {
    if (!window.confirm(`Remove ${name} from this case?`)) return;
    try {
      await deleteCaseDocument(caseId, documentId);
      setVersion((v) => v + 1);
      onChanged?.();
    } catch {
      setUploadMessage({ kind: "error", text: "The document could not be removed." });
    }
  };

  useEffect(() => {
    async function loadData() {
      try {
        const [docs, evCards] = await Promise.all([
          listCaseDocuments(caseId),
          listEvidenceCards(caseId)
        ]);
        setDocuments(docs);
        setCards(evCards);
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : "Failed to load evidence.");
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, [caseId, version]);

  if (loading) {
    return <div className="p-12 text-center text-text-muted">Loading evidence matrix...</div>;
  }

  if (error) {
    return <div className="p-12 text-center text-semantic-error bg-semantic-error/10 rounded-lg max-w-5xl mx-auto my-6">{error}</div>;
  }

  return (
    <div className="p-6 max-w-5xl mx-auto pb-32">
      <h2 className="font-display text-xl font-medium mb-2">Evidence</h2>
      <p className="mb-6 text-[13px] text-text-muted">Upload agreements, receipts or messages. Passages from your documents are linked to your facts; a document supports a statement only where its text says so.</p>

      <div className="mb-8 rounded-lg border border-dashed border-border-default bg-surface-raised p-5">
        <label htmlFor="evidence-upload" className="text-[14px] font-medium text-text-primary">Add a document</label>
        <p className="mt-1 text-[12px] text-text-muted">PDF with selectable text, .txt or .md · up to 50 MB</p>
        <input id="evidence-upload" data-testid="evidence-upload" type="file" accept=".pdf,.txt,.md,application/pdf,text/plain,text/markdown" disabled={uploading}
          onChange={(e) => { void upload(e.target.files?.[0]); e.target.value = ""; }}
          className="mt-3 block w-full text-[13px] text-text-secondary file:mr-3 file:rounded-base file:border-0 file:bg-accent-brass file:px-3 file:py-1.5 file:text-sm file:font-medium file:text-shell-bg hover:file:bg-accent-brass-light" />
        {uploading && <p className="mt-2 text-[13px] text-text-muted">Uploading and extracting text…</p>}
        {uploadMessage && <p role={uploadMessage.kind === "error" ? "alert" : "status"} className={`mt-2 text-[13px] ${uploadMessage.kind === "error" ? "text-[#E08A7A]" : "text-semantic-success"}`}>{uploadMessage.text}</p>}
      </div>

      {documents.length === 0 ? (
        <div className="p-12 text-center text-text-muted border border-border-subtle rounded-lg">
          <p>No documents have been provided as evidence.</p>
        </div>
      ) : (
        <div className="flex flex-col gap-8">
          {documents.map(doc => {
            const docCards = cards.filter(c => c.document_id === doc.document_id);
            
            return (
              <div key={doc.document_id} className="border border-border-subtle rounded-lg bg-surface-base overflow-hidden">
                <div className="bg-surface-raised border-b border-border-subtle p-4 flex gap-4 items-center">
                  <div className="w-10 h-10 rounded bg-shell-secondary-alt flex items-center justify-center shrink-0">
                    <FileText className="text-accent-brass" size={24} weight="duotone" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <h3 className="text-[14px] font-medium text-text-primary truncate">{doc.original_filename}</h3>
                    <p className="text-xs text-text-muted uppercase tracking-wider mt-0.5">
                      {doc.extraction_status} • {doc.inspection_status}
                    </p>
                  </div>
                  <button type="button" onClick={() => void remove(doc.document_id, doc.original_filename)} className="shrink-0 text-[12px] text-text-muted hover:text-[#E08A7A] focus-visible-ring">Remove</button>
                </div>

                <div className="p-4">
                  {docCards.length === 0 ? (
                    <p className="text-sm text-text-muted italic">No material facts extracted yet.</p>
                  ) : (
                    <div className="flex flex-col gap-4">
                      {docCards.map(card => {
                        return (
                          <div key={card.chunk_id} className="border border-border-subtle rounded p-4 flex flex-col gap-3">
                            <div className="flex flex-wrap gap-2">
                              {card.relations.map((rel, idx) => {
                                let Icon = FileText;
                                let color = "bg-surface-base text-text-secondary border-border-subtle";
                                if (rel === "supports") {
                                  Icon = CheckCircle;
                                  color = "bg-semantic-success/10 text-semantic-success border-semantic-success/20";
                                } else if (rel === "contradicts") {
                                  Icon = WarningCircle;
                                  color = "bg-semantic-error/10 text-semantic-error border-semantic-error/20";
                                } else if (rel === "mentions") {
                                  Icon = Database;
                                  color = "bg-shell-secondary-alt text-text-secondary border-border-subtle";
                                } else if (rel === "unclear") {
                                  Icon = Question;
                                  color = "bg-semantic-warning/10 text-semantic-warning border-semantic-warning/20";
                                }
                                
                                return (
                                  <span key={idx} className={`px-2 py-1 rounded text-[11px] font-bold uppercase tracking-widest border flex items-center gap-1 ${color}`}>
                                    <Icon weight="bold" /> {rel}
                                  </span>
                                );
                              })}
                            </div>
                            <button 
                              onClick={() => inspectSource({ type: "factual", id: card.chunk_id, title: doc.original_filename, snippet: card.exact_text })}
                              className="text-left group"
                            >
                              <blockquote className="text-sm text-text-primary border-l-2 border-accent-brass/50 pl-3 italic group-hover:bg-accent-brass/10 group-hover:border-accent-brass transition-colors py-1">
                                &quot;{card.exact_text}&quot;
                              </blockquote>
                            </button>
                            <div className="text-xs text-text-muted">
                              {card.evidence_type.replace('_', ' ')}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
