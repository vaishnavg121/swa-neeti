"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { errorMessage, listDocuments, listEvidence, submitFollowUp, uploadDocument } from "@/lib/api";
import type { CaseState, FollowUpIntent } from "@/lib/api";
import { useAccountKey } from "@/lib/account";
import { useCases } from "@/lib/cases-store";
import { useModelChoice } from "@/lib/model-choice";
import { validateCaseDocument } from "@/lib/upload";
import { analysisStartedAt, useCaseWorkspace } from "@/lib/use-case-workspace";
import { useStored } from "@/lib/use-stored";
import { AnalysisProgress } from "./AnalysisProgress";
import { ActiveFindings } from "./ActiveFindings";
import { CaseHeader } from "./CaseHeader";
import { Clarifications } from "./Clarifications";
import { Composer } from "./Composer";
import type { Notice } from "./Composer";
import { Conversation } from "./Conversation";
import { LegalAnalysis } from "./LegalAnalysis";
import { ResearchSections } from "./ResearchSections";
import type { EvidenceData } from "./research/Evidence";
import { RunStatus, hasFinishedResults } from "./RunStatus";
import { InspectorProvider } from "./SourceInspector";

export function Workspace({ caseId }: { caseId: string }) {
  const { wantsOwnKey } = useModelChoice();
  const live = useCaseWorkspace(caseId, wantsOwnKey);
  const { caseState, loading, loadError, connection, checkConnection } = live;
  const { reload } = useCases();

  // The sidebar shows the same title and status as the page.
  const listed = caseState && `${caseState.status}|${caseState.title}`;
  useEffect(() => { if (listed) void reload(); }, [listed, reload]);

  if (loading) {
    // A case that was just sent keeps showing its progress while the page opens.
    const sent = analysisStartedAt(caseId);
    if (sent) return <div className="mx-auto max-w-3xl px-4 pt-6 sm:px-6 lg:pt-10"><AnalysisProgress events={[]} since={sent} preparing="Opening your case" /></div>;
    return <p role="status" className="px-6 py-16 text-center text-sm text-text-muted">Opening your case…</p>;
  }
  if (!caseState) {
    const canCheck = connection !== "idle";
    return (
      <div className="mx-auto max-w-md px-6 py-24 text-center">
        <h1 className="font-display text-3xl font-medium">{canCheck ? "We couldn’t open your case yet" : "This case is not available"}</h1>
        <p role="status" className="mt-2 text-sm text-text-secondary">{connection === "offline" ? "Your browser is offline." : loadError ?? "It may have been deleted."}</p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          {canCheck && <button type="button" className="btn-primary" onClick={checkConnection}>Check connection</button>}
          <Link href="/cases" className="btn-quiet">Back to my cases</Link>
        </div>
      </div>
    );
  }
  return (
    <InspectorProvider caseState={caseState}>
      <Content {...live} caseId={caseId} caseState={caseState} />
    </InspectorProvider>
  );
}

type Live = ReturnType<typeof useCaseWorkspace>;

function Content({ caseId, caseState, accept, events, connection, since, refresh, runAnalysis, checkConnection, startError }: Omit<Live, "caseState"> & { caseId: string; caseState: CaseState }) {
  const account = useAccountKey();
  const { wantsOwnKey } = useModelChoice();
  const [text, setText] = useStored(`${account}.${caseId}.message`, "");
  const [intent, setIntent] = useState<FollowUpIntent>("auto");
  const [pending, setPending] = useState<string | null>(null);
  const [failed, setFailed] = useState<{ text: string; intent: FollowUpIntent; key: string } | null>(null);
  const [notice, setNotice] = useState<Notice>(null);
  const [uploading, setUploading] = useState<string | null>(null);
  const [evidence, setEvidence] = useState<EvidenceData>({ documents: [], cards: [], error: null });
  const composer = useRef<HTMLDivElement>(null);
  const status = useRef<HTMLDivElement>(null);
  const analyzing = caseState.status === "analyzing" || connection !== "idle";
  const finished = hasFinishedResults(caseState);

  const loadEvidence = useCallback(async () => {
    try {
      const [documents, cards] = await Promise.all([listDocuments(caseId), listEvidence(caseId)]);
      setEvidence({ documents, cards, error: null });
    } catch (err) {
      setEvidence((old) => ({ ...old, error: errorMessage(err, "Your documents could not be loaded.") }));
    }
  }, [caseId]);
  useEffect(() => { void loadEvidence(); }, [loadEvidence, caseState.run?.results_from_run_id]);

  const rerun = () => {
    setNotice(null);
    status.current?.scrollIntoView({ block: "center" });
    void runAnalysis();
  };

  const send = async (message: string, kind: FollowUpIntent) => {
    const trimmed = message.trim();
    if (pending) return;
    // Retrying the same message repeats the same request, so it can never be recorded twice.
    const attempt = failed && failed.text === trimmed && failed.intent === kind ? failed : { text: trimmed, intent: kind, key: crypto.randomUUID() };
    setPending(trimmed);
    setFailed(null);
    setNotice(null);
    setText("");
    // Bring the sent message into view; the composer sits right below it.
    window.requestAnimationFrame(() => composer.current?.scrollIntoView({ block: "end" }));
    try {
      const updated = await submitFollowUp(caseId, trimmed, kind, attempt.key, wantsOwnKey());
      accept(updated);
      setIntent("auto");
    } catch (err) {
      setFailed(attempt);
      setText((current) => current || message);
      setNotice({ kind: "error", text: errorMessage(err, "Your message could not be sent. It is still here; please try again.") });
    } finally {
      setPending(null);
    }
  };

  const upload = async (files: File[]) => {
    setNotice(null);
    const problem = files.map(validateCaseDocument).find(Boolean);
    if (problem) { setNotice({ kind: "error", text: problem }); return; }
    const added: string[] = [];
    try {
      for (const file of files) {
        setUploading(`Reading ${file.name}…`);
        await uploadDocument(caseId, file);
        added.push(file.name);
      }
      setNotice({ kind: "ok", text: `${added.join(", ")} ${added.length === 1 ? "was" : "were"} added. Update the analysis to use ${added.length === 1 ? "it" : "them"}.` });
    } catch (err) {
      setNotice({ kind: "error", text: `${added.length ? `${added.join(", ")} added. ` : ""}${errorMessage(err, "The document could not be uploaded.")}` });
    } finally {
      setUploading(null);
      await Promise.all([loadEvidence(), refresh().catch(() => null)]);
    }
  };

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-8 px-4 pb-32 pt-6 sm:px-6 lg:pt-10">
      <CaseHeader caseState={caseState} analyzing={analyzing} onRerun={rerun} onChanged={accept} />
      <Conversation caseState={caseState} finished={finished && !analyzing} pending={pending} failed={failed?.text ?? null} onRetry={() => { if (failed) void send(failed.text, failed.intent); }} onRerun={rerun} />
      <div ref={status} className="empty:hidden"><RunStatus caseState={caseState} events={events} connection={connection} since={since} startError={startError} onRerun={rerun} onCheck={checkConnection} /></div>
      <div ref={composer} className="-mt-2">
        <Composer text={text} onText={setText} intent={intent} onIntent={setIntent} sending={!!pending} uploading={uploading} notice={notice} onSend={() => void send(text, intent)} onFiles={(files) => void upload(files)} />
      </div>
      <Clarifications caseState={caseState} analyzing={analyzing} onUpdated={accept} onRefresh={refresh} onRerun={rerun} />
      {finished && <div id="case-assessment" className="scroll-mt-20"><LegalAnalysis caseState={caseState} documentCount={evidence.documents.length} /></div>}
      {!finished && (caseState.status === "analyzing" || caseState.status === "interrupted") && <ActiveFindings caseState={caseState} />}
      <ResearchSections caseState={caseState} finished={finished} events={events} evidence={evidence} uploading={uploading} onFiles={(files) => void upload(files)} onEvidenceChanged={() => { void loadEvidence(); void refresh().catch(() => null); }} />
    </div>
  );
}
