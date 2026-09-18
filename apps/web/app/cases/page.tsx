"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { BalanceScales, DocumentStack } from "@/components/visuals/justice-vectors";
import { Plus, ArrowRight } from "@phosphor-icons/react";
import { listCases } from "@/lib/api";

type CaseSummary = { case_id: string; revision: number; intake_snippet: string; status: string };

export default function CasesDashboard() {
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadCases() {
      try {
        const loadedCases = await listCases();
        setCases(loadedCases);
      } catch (err) {
        console.error("Failed to load cases", err);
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
              {cases.map((c) => (
                <Link key={c.case_id} href={`/cases/${c.case_id}`} className="group relative block border-b border-border-subtle pb-6 last:border-0 hover:bg-shell-secondary/30 transition-colors p-4 -mx-4 rounded-lg">
                  <div className="flex items-start justify-between">
                    <div className="max-w-2xl">
                      <div className="flex items-center gap-3 mb-2">
                        <span className={`text-[10px] uppercase tracking-widest font-semibold px-2 py-0.5 rounded-full border ${c.status === 'needs_clarification' ? 'bg-semantic-missing/10 border-semantic-missing/20 text-semantic-missing' : 'bg-semantic-success/10 border-semantic-success/20 text-semantic-success'}`}>
                          {c.status === 'needs_clarification' ? 'Needs Information' : 'Research Complete'}
                        </span>
                        <span className="text-xs text-text-muted font-mono">Rev {c.revision}</span>
                      </div>
                      <h2 className="font-display text-xl font-medium text-text-primary group-hover:text-accent-brass transition-colors">
                        Untitled Matter
                      </h2>
                      <p className="mt-2 text-sm text-text-secondary line-clamp-2 leading-relaxed">
                        {c.intake_snippet}
                      </p>
                      
                      <div className="mt-4 flex items-center gap-6 text-xs text-text-muted">
                        <div className="flex items-center gap-1.5">
                          <span className="w-1.5 h-1.5 rounded-full bg-border-default"></span>
                          Last updated recently
                        </div>
                        {c.status === 'needs_clarification' && (
                          <div className="flex items-center gap-1.5 text-semantic-missing">
                            <span className="w-1.5 h-1.5 rounded-full bg-semantic-missing"></span>
                            Action required
                          </div>
                        )}
                      </div>
                    </div>
                    <div className="pt-2 text-text-muted group-hover:text-accent-brass group-hover:translate-x-1 transition-all">
                      <ArrowRight className="h-5 w-5" />
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
