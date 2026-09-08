"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  deleteCaseDocument,
  getReasoningGraph,
  listCaseDocuments,
  listEvidenceCards,
  uploadCaseDocument,
} from "@/lib/api";
import { validateCaseDocument } from "@/lib/upload";
import type { CaseDocument, CaseState, EvidenceCard, ReasoningGraphSummary } from "@/lib/types";

export type UploadEntry = {
  id: string;
  name: string;
  state: "uploading" | "failed";
  error?: string;
};

/**
 * Canonical case-document state and upload handler.
 * Every upload path (composer attach, dropzone, file picker) flows through
 * `uploadFiles` — there is no second upload implementation.
 */
export function useCaseDocuments(caseId: string | null, caseState: CaseState | null) {
  const [documents, setDocuments] = useState<CaseDocument[]>([]);
  const [evidence, setEvidence] = useState<EvidenceCard[]>([]);
  const [graph, setGraph] = useState<ReasoningGraphSummary | null>(null);
  const [uploads, setUploads] = useState<UploadEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const caseIdRef = useRef<string | null>(caseId);
  caseIdRef.current = caseId;

  const refresh = useCallback(async () => {
    const id = caseIdRef.current;
    if (!id) return;
    const [docs, cards] = await Promise.all([listCaseDocuments(id), listEvidenceCards(id)]);
    setDocuments(docs);
    setEvidence(cards);
    try {
      setGraph(await getReasoningGraph(id));
    } catch {
      setGraph(null);
    }
  }, []);

  useEffect(() => {
    setUploads([]);
    setError(null);
    refresh().catch((caught) =>
      setError(caught instanceof Error ? caught.message : "Documents could not be loaded."),
    );
     
  }, [refresh, caseId, caseState]);

  const setUploadState = useCallback((id: string, patch: Partial<UploadEntry>) => {
    setUploads((current) => current.map((item) => (item.id === id ? { ...item, ...patch } : item)));
  }, []);

  const uploadFiles = useCallback(
    async (files: File[], explicitCaseId?: string) => {
      const id = explicitCaseId ?? caseIdRef.current;
      if (!id || files.length === 0) return;
      setError(null);
      let refreshed = false;
      for (const file of files) {
        const entryId = `${file.name}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
        const validationError = validateCaseDocument(file);
        if (validationError) {
          setUploads((current) => [...current, { id: entryId, name: file.name, state: "failed", error: validationError }]);
          continue;
        }
        setUploads((current) => [...current, { id: entryId, name: file.name, state: "uploading" }]);
        try {
          const result = await uploadCaseDocument(id, file);
          // Extraction runs as part of ingestion; the returned document carries
          // the real backend status (extracted / extracting / ocr_required / failed).
          if (result.document.extraction_status === "ocr_required") {
            setUploadState(entryId, { state: "failed", error: "OCR required — this PDF has no extractable text yet." });
          } else if (result.document.extraction_status === "failed") {
            setUploadState(entryId, { state: "failed", error: "Extraction failed for this document." });
          } else {
            setUploads((current) => current.filter((item) => item.id !== entryId));
          }
          refreshed = true;
        } catch (caught) {
          setUploadState(entryId, {
            state: "failed",
            error: caught instanceof Error ? caught.message : "Upload failed.",
          });
        }
      }
      if (refreshed) {
        await refresh();
      }
    },
    [refresh, setUploadState],
  );

  const clearUploadEntry = useCallback((entryId: string) => {
    setUploads((current) => current.filter((item) => item.id !== entryId));
  }, []);

  const removeDocument = useCallback(
    async (documentId: string) => {
      const id = caseIdRef.current;
      if (!id) return false;
      setBusy("Deleting document");
      try {
        await deleteCaseDocument(id, documentId);
        await refresh();
        return true;
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : "Delete failed.");
        return false;
      } finally {
        setBusy(null);
      }
    },
    [refresh],
  );

  return { documents, evidence, graph, uploads, error, busy, refresh, uploadFiles, removeDocument, clearUploadEntry, setError, setBusy };
}
