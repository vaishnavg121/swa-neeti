import { useEffect, useState } from "react";
import type { CaseState } from "@/lib/types";
import { BookOpen, Scales, FileText } from "@phosphor-icons/react";
import { listCaseDocuments } from "@/lib/api";
import type { CaseDocumentView } from "@/lib/api";
import { useSourceInspector } from "./SourceInspector";

export function Sources({ caseState }: { caseState: CaseState }) {
  const { inspectSource } = useSourceInspector();
  const [documents, setDocuments] = useState<CaseDocumentView[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      if (caseState.case_id) {
        try {
          const docs = await listCaseDocuments(caseState.case_id);
          setDocuments(docs);
        } catch (err) {
          console.error(err);
        }
      }
      setLoading(false);
    }
    load();
  }, [caseState.case_id]);

  const authorities = caseState.retrieved_authorities || [];
  const statutes = authorities.filter(a => a.source_type === "statute" || !a.judgment_id);
  const judgments = authorities.filter(a => a.judgment_id);

  return (
    <div className="p-6 max-w-5xl mx-auto pb-32">
      <h2 className="font-display text-xl font-medium mb-6">Source Compendium</h2>

      <div className="flex flex-col gap-10">
        <section>
          <h3 className="flex items-center gap-2 text-md font-bold text-text-primary uppercase tracking-widest mb-4">
            <BookOpen className="text-accent-brass" size={20} /> Statutes & Provisions
          </h3>
          <div className="divide-y divide-border-subtle border border-border-subtle rounded-xl bg-surface-base">
            {statutes.length === 0 ? (
              <div className="p-6 text-sm text-text-muted">No statutory sources identified.</div>
            ) : (
              statutes.map(auth => (
                <button 
                  key={auth.id} 
                  className="w-full text-left p-5 hover:bg-surface-raised transition-colors focus:outline-none focus:bg-surface-raised"
                  onClick={() => inspectSource({ type: "legal", id: auth.id, title: auth.title, citation: auth.citation, snippet: auth.provenance })}
                >
                  <div className="font-medium text-sm text-text-primary mb-1">{auth.citation || auth.title}</div>
                  <div className="text-sm text-text-secondary">{auth.title !== auth.citation ? auth.title : ""}</div>
                  <div className="text-xs text-text-muted mt-2">Provenance: {auth.provenance}</div>
                </button>
              ))
            )}
          </div>
        </section>

        <section>
          <h3 className="flex items-center gap-2 text-md font-bold text-text-primary uppercase tracking-widest mb-4">
            <Scales className="text-accent-brass" size={20} /> Precedents & Judgments
          </h3>
          <div className="divide-y divide-border-subtle border border-border-subtle rounded-xl bg-surface-base">
            {judgments.length === 0 ? (
              <div className="p-6 text-sm text-text-muted">No case precedents identified.</div>
            ) : (
              judgments.map(auth => (
                <button 
                  key={auth.id} 
                  className="w-full text-left p-5 hover:bg-surface-raised transition-colors focus:outline-none focus:bg-surface-raised"
                  onClick={() => inspectSource({ type: "legal", id: auth.id, title: auth.title, citation: auth.citation, snippet: auth.provenance })}
                >
                  <div className="font-medium text-sm text-text-primary mb-1">{auth.title}</div>
                  <div className="text-xs font-mono text-text-muted mb-2">
                    {auth.court || "Unknown Court"} {'\u2022'} {auth.decision_date || "Unknown Date"}
                  </div>
                  <div className="text-sm text-text-secondary">{auth.citation}</div>
                  <div className="text-xs text-text-muted mt-2">Provenance: {auth.provenance}</div>
                </button>
              ))
            )}
          </div>
        </section>

        <section>
          <h3 className="flex items-center gap-2 text-md font-bold text-text-primary uppercase tracking-widest mb-4">
            <FileText className="text-accent-brass" size={20} /> Factual Evidence
          </h3>
          <div className="divide-y divide-border-subtle border border-border-subtle rounded-xl bg-surface-base">
            {loading ? (
              <div className="p-6 text-sm text-text-muted">Loading evidence...</div>
            ) : documents.length === 0 ? (
              <div className="p-6 text-sm text-text-muted">No factual evidence documents provided.</div>
            ) : (
              documents.map(doc => (
                <button 
                  key={doc.document_id} 
                  className="w-full text-left p-5 hover:bg-surface-raised transition-colors focus:outline-none focus:bg-surface-raised"
                  onClick={() => inspectSource({ type: "factual", id: doc.document_id, title: doc.original_filename, snippet: `Document Size: ${(doc.size_bytes / 1024).toFixed(1)} KB\nStatus: ${doc.extraction_status}` })}
                >
                  <div className="font-medium text-sm text-text-primary mb-1">{doc.original_filename}</div>
                  <div className="text-xs text-text-muted uppercase tracking-wider">
                    {doc.extraction_status} {'\u2022'} {(doc.size_bytes / 1024).toFixed(1)} KB
                  </div>
                </button>
              ))
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
