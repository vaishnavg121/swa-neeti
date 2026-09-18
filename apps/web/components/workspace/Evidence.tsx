import { useEffect, useState } from "react";
import { FileText, WarningCircle, CheckCircle, Question, Database } from "@phosphor-icons/react";
import { listCaseDocuments, listEvidenceCards } from "@/lib/api";
import type { CaseDocumentView, EvidenceCardView } from "@/lib/api";
import { useSourceInspector } from "./SourceInspector";

export function Evidence({ caseId }: { caseId: string }) {
  const { inspectSource } = useSourceInspector();
  const [documents, setDocuments] = useState<CaseDocumentView[]>([]);
  const [cards, setCards] = useState<EvidenceCardView[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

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
  }, [caseId]);

  if (loading) {
    return <div className="p-12 text-center text-text-muted">Loading evidence matrix...</div>;
  }

  if (error) {
    return <div className="p-12 text-center text-semantic-error bg-semantic-error/10 rounded-lg max-w-5xl mx-auto my-6">{error}</div>;
  }

  return (
    <div className="p-6 max-w-5xl mx-auto pb-32">
      <h2 className="font-display text-xl font-medium mb-6">Factual Evidence</h2>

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
