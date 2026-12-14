"use client";

import { useState } from "react";
import { deleteDocument, downloadDocument, errorMessage } from "@/lib/api";
import type { CaseDocument, CaseState, EvidenceCard } from "@/lib/api";
import { ACCEPTED_FILE_TYPES } from "@/lib/upload";
import { useInspector } from "../SourceInspector";

export type EvidenceData = { documents: CaseDocument[]; cards: EvidenceCard[]; error: string | null };

const EXTRACTION: Record<string, string> = {
  pending: "Waiting to be read", extracting: "Being read", extracted: "Text extracted", failed: "Text could not be read", ocr_required: "Scanned image: no readable text",
};
const RELATION: Record<string, string> = { supports: "Supports a statement", contradicts: "Contradicts a statement", mentions: "Mentions", unclear: "Unclear" };

export function Evidence({ caseState, data, onFiles, onChanged, uploading }: {
  caseState: CaseState; data: EvidenceData; onFiles: (files: File[]) => void; onChanged: () => void; uploading: string | null;
}) {
  const { openEvidence } = useInspector();
  const [confirming, setConfirming] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const mentioned = caseState.evidence ?? [];

  const remove = async (document: CaseDocument) => {
    setError(null);
    try {
      await deleteDocument(caseState.case_id!, document.document_id);
      onChanged();
    } catch (err) {
      setError(errorMessage(err, "The document could not be removed."));
    } finally {
      setConfirming(null);
    }
  };

  const save = async (document: CaseDocument) => {
    setError(null);
    try {
      const url = URL.createObjectURL(await downloadDocument(caseState.case_id!, document.document_id));
      const link = Object.assign(window.document.createElement("a"), { href: url, download: document.original_filename });
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 10_000);
    } catch (err) {
      setError(errorMessage(err, "The file could not be downloaded."));
    }
  };

  return (
    <div className="flex flex-col gap-6">
      <div>
        <label htmlFor="evidence-upload" className="text-[14px] text-text-secondary">Add agreements, receipts or messages: PDF with selectable text, TXT or Markdown.</label>
        <input id="evidence-upload" data-testid="evidence-upload" type="file" multiple accept={ACCEPTED_FILE_TYPES} disabled={!!uploading}
          onChange={(e) => { const files = Array.from(e.target.files ?? []); e.target.value = ""; if (files.length) onFiles(files); }}
          className="mt-2 block w-full text-[14px] text-text-muted file:mr-3 file:cursor-pointer file:rounded-base file:border file:border-solid file:border-border-default file:bg-transparent file:px-3 file:py-1.5 file:text-sm file:font-medium file:text-text-secondary hover:file:border-accent-brass/60" />
        {(error ?? data.error) && <p role="alert" className="mt-2 text-[14px] text-semantic-danger">{error ?? data.error}</p>}
      </div>
      {data.documents.map((document) => {
        const cards = data.cards.filter((card) => card.document_id === document.document_id);
        return (
          <div key={document.document_id} data-testid="evidence-document">
            <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
              <h4 className="min-w-0 break-words text-[15px] font-medium">{document.original_filename}</h4>
              {confirming === document.document_id ? (
                <span className="text-[13px] text-text-secondary">Remove this document? <button type="button" className="btn-text !text-semantic-danger" onClick={() => void remove(document)}>Remove</button> <button type="button" className="btn-text ml-2" onClick={() => setConfirming(null)}>Keep</button></span>
              ) : (
                <span className="flex gap-4">
                  <button type="button" className="btn-text" aria-label={`Download ${document.original_filename}`} onClick={() => void save(document)}>Download</button>
                  <button type="button" className="btn-text !text-text-muted hover:!text-semantic-danger" aria-label={`Remove ${document.original_filename}`} onClick={() => setConfirming(document.document_id)}>Remove</button>
                </span>
              )}
            </div>
            <p className="text-[13px] text-text-muted">{EXTRACTION[document.extraction_status] ?? document.extraction_status}{document.page_count ? ` · ${document.page_count} pages` : ""}</p>
            {(document.warnings ?? []).map((warning) => <p key={warning} className="text-[13px] text-semantic-warning">{warning}</p>)}
            {cards.length > 0 && (
              <ul className="mt-2 max-h-96 divide-y divide-border-subtle overflow-y-auto border-l border-border-default pl-4">
                {cards.map((card) => (
                  <li key={card.chunk_id}>
                    <button type="button" onClick={() => openEvidence(card)} className="group w-full rounded-sm py-2.5 text-left focus-visible-ring">
                      <span className="block text-[13px] text-text-muted">{card.relations.map((r) => RELATION[r] ?? r).join(", ") || "Not linked to a statement"}{card.page_start ? ` · page ${card.page_start}` : ""}</span>
                      <span className="line-clamp-3 text-[14px] leading-relaxed text-text-secondary group-hover:text-text-primary">{card.exact_text}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        );
      })}
      {mentioned.length > 0 && (
        <div>
          <h4 className="text-[14px] font-medium text-text-muted">Mentioned by you, not checked</h4>
          <ul className="mt-1 list-disc pl-5 text-[14px] leading-relaxed text-text-secondary">{mentioned.map((item) => <li key={item.id}>{item.description}</li>)}</ul>
        </div>
      )}
    </div>
  );
}
