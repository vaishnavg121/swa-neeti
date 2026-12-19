"use client";

import { useState } from "react";
import Link from "next/link";
import { Plus } from "@phosphor-icons/react";
import { DocumentStack } from "@/components/visuals/justice-vectors";
import { CaseActions } from "@/components/shell/CaseActions";
import { Updating, Waking } from "@/components/ui/Waking";
import { useCases } from "@/lib/cases-store";
import { caseTitle, describeStatus, plural, relativeTime, toneClasses } from "@/lib/status";

export default function CasesPage() {
  const { cases: listed, phase, error, reload } = useCases();
  const cases = listed ?? [];
  const [showArchived, setShowArchived] = useState(false);
  const active = cases.filter((item) => !item.archived);
  const archived = cases.filter((item) => item.archived);
  const archive = showArchived && archived.length > 0;
  const shown = archive ? archived : active;

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:py-12">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-border-subtle pb-6">
        <div>
          <h1 className="font-display text-4xl font-medium tracking-tight">My cases{phase === "loading" && listed && <Updating className="ml-3 align-middle font-sans tracking-normal" />}</h1>
          <p className="mt-1 text-sm text-text-secondary">Pick up where you left off. Everything you add stays with its case.</p>
        </div>
        <Link href="/cases/new" className="btn-primary"><Plus size={16} weight="bold" aria-hidden /> New case</Link>
      </div>

      {archived.length > 0 && (
        <div role="group" aria-label="Show" className="mt-5 flex gap-5 text-sm">
          {[false, true].map((value) => (
            <button key={String(value)} type="button" aria-pressed={archive === value} onClick={() => setShowArchived(value)}
              className={`rounded-sm border-b pb-1 focus-visible-ring ${archive === value ? "border-accent-brass text-text-primary" : "border-transparent text-text-muted hover:text-text-primary"}`}>
              {value ? `Archived (${archived.length})` : `Active (${active.length})`}
            </button>
          ))}
        </div>
      )}

      {phase === "waking" && <Waking onRetry={() => void reload()} className="mt-6" />}
      {phase === "failed" && <div role="alert" className="mt-8 rounded-base border border-semantic-error/60 bg-semantic-error/10 p-5 text-sm">{error} <button type="button" className="btn-text" onClick={() => void reload()}>Try again</button></div>}
      {phase === "loading" && !listed && <p role="status" className="py-12 text-sm text-text-muted">Loading your cases…</p>}
      {shown.length === 0 ? phase === "ready" && (
          <div className="py-16 text-center">
            <DocumentStack className="mx-auto h-14 w-14 text-border-default" aria-hidden />
            <h2 className="mt-4 font-display text-2xl">No cases yet</h2>
            <p className="mx-auto mt-2 max-w-md text-sm text-text-secondary">Describe a dispute in your own words. Swa.Neeti organises the facts, asks for what is missing, and researches the law behind it.</p>
            <Link href="/cases/new" className="btn-primary mt-6">Describe your case</Link>
          </div>
        ) : (
          <ul className="divide-y divide-border-subtle">
            {shown.map((item) => {
              const status = item.status ? describeStatus(item.status) : null;
              return (
                <li key={item.case_id} className="relative flex items-start gap-2" data-testid="case-card">
                  <Link href={`/cases/${item.case_id}`} className="group min-w-0 flex-1 rounded-base py-5 focus-visible-ring">
                    <span className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
                      <span className="min-w-0 max-w-full truncate font-display text-xl font-medium group-hover:text-accent-brass">{caseTitle(item)}</span>
                      {status && <span className={`rounded-full border px-2 py-0.5 text-[12px] font-medium ${toneClasses[status.tone]}`}>{status.label}</span>}
                      {item.pinned && <span className="text-[12px] text-accent-brass">Pinned</span>}
                    </span>
                    {(item.summary || (item.title && item.intake_snippet)) && <span className="mt-1.5 line-clamp-2 text-sm text-text-secondary">{item.summary || item.intake_snippet}</span>}
                    <span className="mt-2 block text-[13px] text-text-muted">
                      {[relativeTime(item.updated_at ?? item.created_at), item.issue_count ? plural(item.issue_count, "issue") : null, item.authority_count ? plural(item.authority_count, "source") : null, item.open_questions ? plural(item.open_questions, "open question") : null].filter(Boolean).join(" · ")}
                    </span>
                  </Link>
                  <CaseActions className="mt-4" target={{ case_id: item.case_id, title: caseTitle(item), pinned: item.pinned, archived: item.archived }} />
                </li>
              );
            })}
          </ul>
        )}
    </div>
  );
}
