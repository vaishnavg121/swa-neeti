"use client";

import { useEffect, useState } from "react";
import { errorMessage, getActivity, getRetrieval } from "@/lib/api";
import type { CaseState, RetrievalRecord } from "@/lib/api";
import type { WorkspaceEvent } from "@/lib/use-case-workspace";
import { useAccountKey } from "@/lib/account";
import { DEGRADED_LABELS, parseServerTime, plural } from "@/lib/status";
import { useStored } from "@/lib/use-stored";
import { Disclosure } from "@/components/ui/Disclosure";
import { Evidence } from "./research/Evidence";
import type { EvidenceData } from "./research/Evidence";
import { Facts } from "./research/Facts";
import { Arguments, Authorities, Requirements, Scenarios } from "./research/Law";
import { ReasoningMap } from "./research/ReasoningMap";
import { Retrieval, retrievalSummary } from "./research/Retrieval";

/** Everything behind the analysis, closed by default. Open sections stay open between answers and visits. */
export function ResearchSections({ caseState, finished, events, evidence, uploading, onFiles, onEvidenceChanged }: {
  caseState: CaseState;
  finished: boolean;
  events: WorkspaceEvent[];
  evidence: EvidenceData;
  uploading: string | null;
  onFiles: (files: File[]) => void;
  onEvidenceChanged: () => void;
}) {
  const account = useAccountKey();
  const [openSections, setOpenSections] = useStored<string[]>(`${account}.research.open`, []);
  const [record, setRecord] = useState<RetrievalRecord | null>(null);
  const [recordError, setRecordError] = useState<string | null>(null);
  const [activity, setActivity] = useState<WorkspaceEvent[]>([]);
  const caseId = caseState.case_id!;
  const analyzing = caseState.status === "analyzing";
  const run = caseState.run?.run_id;
  const followUps = caseState.follow_ups?.length ?? 0;

  useEffect(() => {
    if (!finished || analyzing) return;
    let current = true;
    setRecordError(null);
    getRetrieval(caseId).then((r) => { if (current) setRecord(r); }).catch((err) => { if (current) setRecordError(errorMessage(err, "The search record could not be loaded.")); });
    return () => { current = false; };
  }, [caseId, run, followUps, finished, analyzing]);
  useEffect(() => {
    if (analyzing || !run) return;
    let current = true;
    getActivity(caseId).then((a) => { if (current) setActivity(a.events); }).catch(() => null);
    return () => { current = false; };
  }, [caseId, run, analyzing]);

  const toggle = (key: string) => setOpenSections((old) => (old.includes(key) ? old.filter((k) => k !== key) : [...old, key]));
  const steps = (analyzing || !activity.length ? events : activity).filter((e) => e.type !== "stage_status" && e.title);
  const authorities = caseState.retrieved_authorities ?? [];
  const statutes = authorities.filter((a) => a.source_type !== "case_law").length;
  const facts = (caseState.established_facts ?? []).filter((f) => f.status !== "superseded").length;
  const corrected = (caseState.established_facts ?? []).length - facts;
  const disputed = caseState.disputed_facts?.length ?? 0;
  const requirements = (caseState.issue_analyses ?? []).reduce((sum, a) => sum + (a.authority_support?.length ?? 0), 0);
  const retrieval = (view: "keyword" | "semantic" | "ranking") => <Retrieval view={view} record={record} error={recordError} caseState={caseState} />;

  const sections: ({ key: string; title: string; summary: string; body: React.ReactNode } | false)[] = [
    facts + disputed > 0 && { key: "facts", title: "Facts and statements", summary: [plural(facts, "statement"), disputed && `${disputed} disputed`, corrected && `${corrected} corrected`].filter(Boolean).join(", "), body: <Facts caseState={caseState} /> },
    { key: "evidence", title: "Documents and evidence", summary: evidence.documents.length ? plural(evidence.documents.length, "document") : "No documents", body: <Evidence caseState={caseState} data={evidence} onFiles={onFiles} onChanged={onEvidenceChanged} uploading={uploading} /> },
    finished && requirements > 0 && { key: "requirements", title: "Legal requirements", summary: plural(requirements, "supported requirement"), body: <Requirements caseState={caseState} /> },
    finished && (caseState.balanced_assessments ?? []).length > 0 && { key: "arguments", title: "Arguments and counterarguments", summary: plural(caseState.balanced_assessments!.length, "issue"), body: <Arguments caseState={caseState} /> },
    finished && (caseState.case_turn_scenarios ?? []).length > 0 && { key: "scenarios", title: "How the case could turn", summary: plural(caseState.case_turn_scenarios!.length, "scenario"), body: <Scenarios caseState={caseState} /> },
    finished && { key: "statutes", title: "Statutes", summary: plural(statutes, "passage"), body: <Authorities caseState={caseState} kind="statutes" /> },
    finished && { key: "judgments", title: "Judicial precedents", summary: plural(authorities.length - statutes, "passage"), body: <Authorities caseState={caseState} kind="judgments" /> },
    finished && (caseState.issue_analyses ?? []).length > 0 && { key: "reasoning", title: "Reasoning relationships", summary: plural(caseState.issue_analyses!.length, "issue"), body: <ReasoningMap caseState={caseState} /> },
    finished && { key: "keyword", title: "Keyword retrieval", summary: retrievalSummary("keyword", record), body: retrieval("keyword") },
    finished && { key: "semantic", title: "Semantic retrieval", summary: retrievalSummary("semantic", record), body: retrieval("semantic") },
    finished && { key: "ranking", title: "Ranking and selection", summary: retrievalSummary("ranking", record), body: retrieval("ranking") },
    steps.length > 0 && {
      key: "activity", title: "Research activity",
      summary: analyzing ? "Running" : caseState.status === "partial" ? "Completed with limitations" : plural(steps.length, "step"),
      body: (
        <>
          {(caseState.degraded_stages ?? []).length > 0 && <p className="mb-3 text-[14px] text-semantic-warning">{caseState.degraded_stages?.map((s) => DEGRADED_LABELS[s] ?? s).join(". ")}.</p>}
          <ol className="max-h-96 overflow-y-auto text-[14px]" tabIndex={0} aria-label="Steps">
            {steps.map((e, i) => (
              <li key={i} className="flex gap-4 py-1.5">
                <time className="shrink-0 font-mono text-[12px] leading-6 tabular-nums text-text-muted">{parseServerTime(e.timestamp)?.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}</time>
                <span className="min-w-0"><span className="text-text-primary">{e.title}</span>{e.summary && <span className="block text-text-muted">{e.summary}</span>}</span>
              </li>
            ))}
          </ol>
        </>
      ),
    },
  ];

  return (
    <section aria-labelledby="research-heading" data-testid="research">
      <h2 id="research-heading" className="font-display text-2xl font-medium">Research behind this</h2>
      <div className="mt-3 border-t border-border-subtle">
        {sections.map((section) => section && (
          <Disclosure key={section.key} testId={`section-${section.key}`} title={section.title} summary={section.summary} open={openSections.includes(section.key)} onToggle={() => toggle(section.key)}>{section.body}</Disclosure>
        ))}
      </div>
    </section>
  );
}
