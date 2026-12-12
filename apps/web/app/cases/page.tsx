"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { BalanceScales, DocumentStack } from "@/components/visuals/justice-vectors";
import { Plus, ArrowRight } from "@phosphor-icons/react";
import { listCases } from "@/lib/api";
import type { CaseSummary } from "@/lib/api";
import { describeStatus, toneClasses } from "@/lib/status";

function relativeTime(value: string | null) {
  if (!value) return "";
  const date = new Date(value.includes("T") || value.endsWith("Z") ? value : `${value.replace(" ", "T")}Z`);
  const minutes = Math.round((Date.now() - date.getTime()) / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  return date.toLocaleDateString();
}

export default function CasesDashboard() {
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadCases() {
      try {
        const loadedCases = await listCases();
        setCases(loadedCases);
      } catch {
        setError("Your cases could not be loaded. Check that the backend is running, then refresh.");
      } finally {
        setLoading(false);
      }
    }
    loadCases();
  }, []);

  return (
    <div className="flex min-h-screen bg-shell-bg text-text-primary">
      {/* Left Sidebar */}
      <aside className="hidden lg:flex w-64 flex-col border-r border-border-subtle bg-shell-secondary-alt px-4 py-6">
        <Link href="/" className="flex items-center gap-2 mb-10 pl-2">
          <BalanceScales className="h-5 w-5 text-accent-brass" />
          <span className="font-display font-semibold tracking-tight text-text-primary">Swa.Neeti</span>
        </Link>
        <nav className="flex flex-1 flex-col gap-2">
          <Link href="/cases/new" className="flex items-center gap-3 rounded-base px-3 py-2 text-sm font-medium text-text-primary hover:bg-surface-raised transition-colors group">
            <div className="grid h-6 w-6 place-items-center rounded bg-accent-brass text-shell-bg">
              <Plus weight="bold" />
            </div>
            New Case
          </Link>
          <div className="mt-6 mb-2 px-3 text-xs font-semibold uppercase tracking-wider text-text-muted">
            Workspace
          </div>
          <Link href="/cases" className="flex items-center gap-3 rounded-base bg-surface-raised px-3 py-2 text-sm font-medium text-accent-brass border-l-2 border-accent-brass">
            My Cases
          </Link>
        </nav>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-y-auto">
        <header className="sticky top-0 z-10 flex items-center justify-between border-b border-border-subtle bg-shell-bg/90 px-6 py-4 backdrop-blur-md lg:hidden">
          <Link href="/" className="flex items-center gap-2">
            <BalanceScales className="h-5 w-5 text-accent-brass" />
            <span className="font-display font-semibold">Swa.Neeti</span>
          </Link>
          <Link href="/cases/new" className="rounded-base bg-accent-brass px-3 py-1.5 text-xs font-semibold text-shell-bg">
            New Case
          </Link>
        </header>

        <div className="mx-auto max-w-4xl p-6 lg:p-12">
          <div className="mb-12 flex items-end justify-between border-b border-border-subtle pb-6">
            <div>
              <h1 className="font-display text-4xl tracking-tight text-text-primary">My Cases</h1>
              <p className="mt-2 text-sm text-text-secondary">Resume research, review assessments, or continue gathering facts.</p>
            </div>
            <Link href="/cases/new" className="hidden lg:flex items-center gap-2 rounded-full bg-text-primary px-5 py-2 text-sm font-semibold text-shell-bg hover:bg-surface-document transition-colors">
              <Plus weight="bold" />
              New Case
            </Link>
          </div>

          {loading ? (
            <div className="flex h-32 items-center justify-center">
              <div className="h-5 w-5 animate-spin rounded-full border-2 border-accent-brass border-t-transparent" />
            </div>
          ) : error ? (
            <div role="alert" className="rounded-base border border-semantic-error/40 bg-semantic-error/10 p-6 text-sm text-text-primary">{error}</div>
          ) : cases.length === 0 ? (
            <div className="rounded-base border border-dashed border-border-subtle p-12 text-center bg-shell-secondary-alt">
              <DocumentStack className="mx-auto h-12 w-12 text-border-default opacity-50" />
              <h3 className="mt-4 text-sm font-medium text-text-primary">No cases found</h3>
              <p className="mt-2 text-sm text-text-secondary max-w-sm mx-auto">
                Start with the facts you know. Swa.Neeti will organize the dispute, identify missing information, research relevant law, and build a grounded preliminary assessment.
              </p>
              <Link href="/cases/new" className="mt-6 inline-flex items-center gap-2 rounded-full border border-border-subtle bg-shell-bg px-4 py-2 text-sm font-medium text-text-primary hover:border-accent-brass transition-colors">
                Start a Case
              </Link>
            </div>
          ) : (
            <div className="flex flex-col gap-4">
              {cases.map((c) => {
                const status = describeStatus(c.status);
                return (
                <Link key={c.case_id} href={`/cases/${c.case_id}`} data-testid="case-card" className="group relative -mx-4 block rounded-lg border-b border-border-subtle p-4 pb-6 transition-colors last:border-0 hover:bg-shell-secondary/30 focus-visible-ring">
                  <div className="flex items-start justify-between gap-4">
                    <div className="min-w-0 max-w-2xl">
                      <div className="mb-2 flex flex-wrap items-center gap-2">
                        <span className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold uppercase tracking-widest ${toneClasses[status.tone]}`}>{status.label}</span>
                        {c.stale && <span className="text-[11px] text-semantic-warning">Updated since last analysis</span>}
                      </div>
                      <h2 className="font-display text-xl font-medium text-text-primary transition-colors group-hover:text-accent-brass">{c.title || "Untitled case"}</h2>
                      <p className="mt-2 line-clamp-2 text-sm leading-relaxed text-text-secondary">{c.summary || c.intake_snippet}</p>
                      <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-text-muted">
                        {c.issue_count > 0 && <span>{c.issue_count} issue{c.issue_count === 1 ? "" : "s"}</span>}
                        {c.authority_count > 0 && <span>{c.authority_count} sources</span>}
                        {c.follow_up_count > 0 && <span>{c.follow_up_count} message{c.follow_up_count === 1 ? "" : "s"}</span>}
                        {c.status === "needs_clarification" && c.open_questions > 0 && <span className="text-semantic-warning">{c.open_questions} open question{c.open_questions === 1 ? "" : "s"}</span>}
                        {c.updated_at && <span>Updated {relativeTime(c.updated_at)}</span>}
                      </div>
                    </div>
                    <ArrowRight className="mt-2 h-5 w-5 shrink-0 text-text-muted transition-all group-hover:translate-x-1 group-hover:text-accent-brass" aria-hidden />
                  </div>
                </Link>
                );
              })}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
