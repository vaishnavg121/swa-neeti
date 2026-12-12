import { useEffect, useState } from "react";
import { BookOpen, Gavel, FileText } from "@phosphor-icons/react";
import { listCaseDocuments } from "@/lib/api";
import type { CaseDocumentView, CaseState, LegalAuthority } from "@/lib/api";
import { useSourceInspector, authorityToSource } from "./SourceInspector";

type Authority = LegalAuthority;

export function Sources({ caseState }: { caseState: CaseState }) {
  const { inspectSource } = useSourceInspector();
  const [documents, setDocuments] = useState<CaseDocumentView[]>([]);
  const [showAll, setShowAll] = useState(false);

  useEffect(() => {
    if (!caseState.case_id) return;
    listCaseDocuments(caseState.case_id).then(setDocuments).catch(() => setDocuments([]));
  }, [caseState.case_id]);

  const authorities = caseState.retrieved_authorities ?? [];
  const relied = new Set<string>();
  for (const analysis of caseState.issue_analyses ?? []) for (const s of analysis.authority_support ?? []) s.chunk_ids.forEach((id) => relied.add(id));
  for (const exchange of caseState.follow_ups ?? []) (exchange.authority_ids ?? []).forEach((id) => relied.add(id));
  const used = authorities.filter((a) => relied.has(a.id));
  const other = authorities.filter((a) => !relied.has(a.id));

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-10 px-4 pb-32 pt-6 md:px-6">
      <div>
        <h2 className="font-display text-xl font-medium text-text-primary">Sources</h2>
        <p className="mt-1 text-[13px] text-text-muted">Open any source to read its exact stored text. Retrieval also surfaces provisions that turned out not to matter; those are listed separately.</p>
      </div>

      <AuthorityGroup title="Relied on in the analysis" items={used} onOpen={(a) => inspectSource(authorityToSource(a))} empty="No source was cited by the analysis yet." />

      {other.length > 0 && (
        <section>
          <button type="button" onClick={() => setShowAll((v) => !v)} className="text-sm font-medium text-accent-brass hover:underline focus-visible-ring" aria-expanded={showAll}>
            {showAll ? "Hide" : "Show"} {other.length} other retrieved source{other.length === 1 ? "" : "s"} (not relied on)
          </button>
          {showAll && <div className="mt-4"><AuthorityGroup title="Also retrieved" items={other} onOpen={(a) => inspectSource(authorityToSource(a))} empty="" muted /></div>}
        </section>
      )}

      <section aria-labelledby="docs-heading">
        <h3 id="docs-heading" className="mb-3 flex items-center gap-2 font-mono text-[11px] uppercase tracking-widest text-text-muted"><FileText size={16} className="text-accent-brass" aria-hidden /> Your documents</h3>
        {documents.length ? (
          <ul className="flex flex-col gap-2">
            {documents.map((doc) => (
              <li key={doc.document_id} className="flex items-center justify-between rounded-lg border border-border-subtle px-4 py-3 text-[14px]">
                <span className="text-text-primary">{doc.original_filename}</span>
                <span className="font-mono text-[11px] text-text-muted">{doc.extraction_status} · {(doc.size_bytes / 1024).toFixed(1)} KB</span>
              </li>
            ))}
          </ul>
        ) : <p className="text-[14px] text-text-muted">No documents uploaded. Add them in the Evidence tab.</p>}
      </section>
    </div>
  );
}

function AuthorityGroup({ title, items, onOpen, empty, muted }: { title: string; items: Authority[]; onOpen: (a: Authority) => void; empty: string; muted?: boolean }) {
  const statutes = items.filter((a) => a.source_type !== "case_law");
  const judgments = items.filter((a) => a.source_type === "case_law");
  return (
    <section className={muted ? "opacity-80" : ""}>
      <h3 className="mb-4 font-display text-lg font-medium text-text-primary">{title}</h3>
      {!items.length && empty && <p className="text-[14px] text-text-muted">{empty}</p>}
      {statutes.length > 0 && (
        <div className="mb-6">
          <h4 className="mb-2 flex items-center gap-2 font-mono text-[11px] uppercase tracking-widest text-text-muted"><BookOpen size={15} className="text-accent-brass" aria-hidden /> Statutes</h4>
          <div className="grid gap-2 md:grid-cols-2">
            {statutes.map((a) => (
              <button key={a.id} type="button" onClick={() => onOpen(a)} data-testid="source-item" className="group rounded-lg border border-border-subtle p-3 text-left hover:border-accent-brass/50 hover:bg-surface-raised focus-visible-ring">
                <span className="block text-[14px] font-medium text-text-primary group-hover:text-accent-brass">{a.citation || a.title}</span>
                {a.exact_text && <span className="mt-1 line-clamp-2 block text-[13px] text-text-muted">{a.exact_text}</span>}
              </button>
            ))}
          </div>
        </div>
      )}
      {judgments.length > 0 && (
        <div>
          <h4 className="mb-2 flex items-center gap-2 font-mono text-[11px] uppercase tracking-widest text-text-muted"><Gavel size={15} className="text-accent-brass" aria-hidden /> Judgments</h4>
          <div className="grid gap-2 md:grid-cols-2">
            {judgments.map((a) => (
              <button key={a.id} type="button" onClick={() => onOpen(a)} data-testid="source-item" className="group rounded-lg border border-border-subtle p-3 text-left hover:border-accent-brass/50 hover:bg-surface-raised focus-visible-ring">
                <span className="block text-[14px] font-medium leading-snug text-text-primary group-hover:text-accent-brass">{a.title}</span>
                <span className="mt-1 block font-mono text-[11px] text-text-muted">{[a.court, a.decision_date, a.citation].filter(Boolean).join(" · ")}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
