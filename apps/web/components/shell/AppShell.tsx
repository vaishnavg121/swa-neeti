"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { FolderOpen, List, MagnifyingGlass, Plus, PushPin, SidebarSimple, X } from "@phosphor-icons/react";
import { useCases } from "@/lib/cases-store";
import type { ListedCase } from "@/lib/saved-view";
import { Updating, Waking } from "@/components/ui/Waking";
import { caseTitle, describeStatus } from "@/lib/status";
import type { StatusTone } from "@/lib/status";
import { useStored } from "@/lib/use-stored";
import { AccountMenu } from "./AccountMenu";
import { CaseActions } from "./CaseActions";
import { Wordmark } from "./Wordmark";

const DOT: Record<StatusTone, string> = {
  neutral: "bg-border-default", progress: "bg-accent-brass animate-pulse", attention: "bg-semantic-warning", ready: "bg-semantic-success", error: "bg-semantic-danger",
};

function CaseLink({ item, active, onNavigate }: { item: ListedCase; active: boolean; onNavigate?: () => void }) {
  const status = item.status ? describeStatus(item.status) : null;
  const title = caseTitle(item);
  return (
    <li className="group relative">
      <Link href={`/cases/${item.case_id}`} onClick={onNavigate} aria-current={active ? "page" : undefined} title={status ? `${title} · ${status.label}` : title}
        className={`flex items-center gap-2.5 rounded-base py-2 pl-3 pr-10 text-sm transition-colors focus-visible-ring ${active ? "bg-shell-secondary-alt text-text-primary" : "text-text-secondary hover:bg-shell-secondary-alt/60 hover:text-text-primary"}`}>
        <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${DOT[status?.tone ?? "neutral"]}`} aria-hidden />
        <span className="truncate">{title}</span>
        {item.pinned && <PushPin size={12} weight="fill" className="ml-auto shrink-0 text-accent-brass" aria-label="Pinned" />}
        {status && <span className="sr-only">{status.label}</span>}
      </Link>
      <CaseActions target={{ case_id: item.case_id, title, pinned: item.pinned, archived: item.archived }}
        className="!absolute right-0.5 top-0 opacity-0 focus-within:opacity-100 group-hover:opacity-100 [@media(hover:none)]:opacity-100" />
    </li>
  );
}

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const { cases: listed, phase, error, reload } = useCases();
  const cases = listed ?? [];
  const pathname = usePathname();
  const [query, setQuery] = useState("");
  const needle = query.trim().toLowerCase();
  const shown = needle
    ? cases.filter((item) => `${caseTitle(item)} ${item.intake_snippet ?? ""} ${item.summary ?? ""}`.toLowerCase().includes(needle))
    : cases.filter((item) => !item.archived).slice(0, 25);

  return (
    <>
      <nav aria-label="Workspace" className="flex flex-col gap-1 px-3">
        <Link href="/cases/new" onClick={onNavigate} className="btn-primary !justify-start !px-3"><Plus size={17} weight="bold" aria-hidden /> New case</Link>
        <Link href="/cases" onClick={onNavigate} aria-current={pathname === "/cases" ? "page" : undefined}
          className={`flex items-center gap-2 rounded-base px-3 py-2 text-sm font-medium transition-colors focus-visible-ring ${pathname === "/cases" ? "bg-shell-secondary-alt text-text-primary" : "text-text-secondary hover:text-text-primary"}`}>
          <FolderOpen size={17} aria-hidden /> My cases
        </Link>
      </nav>
      <div className="relative mx-3 mt-2">
        <MagnifyingGlass size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-text-muted" aria-hidden />
        <input type="search" aria-label="Search cases" placeholder="Search cases" value={query} onChange={(e) => setQuery(e.target.value)} className="field !py-1.5 !pl-9 !text-sm" />
      </div>
      <div className="mt-5 min-h-0 flex-1 overflow-y-auto px-3 pb-6">
        <h2 className="mb-1 px-3 text-[13px] font-medium text-text-muted">{needle ? "Results" : "Recent"}{phase === "loading" && listed && <Updating className="ml-2" />}</h2>
        {phase === "waking" && <Waking onRetry={() => void reload()} className="px-3 py-2" />}
        {phase === "loading" && !listed && <p className="px-3 py-2 text-[13px] text-text-muted">Loading…</p>}
        {phase === "failed" && <p className="px-3 py-2 text-[13px] text-text-muted">{error} <button type="button" className="btn-text" onClick={() => void reload()}>Try again</button></p>}
        {phase === "ready" && shown.length === 0 && <p className="px-3 py-2 text-[13px] text-text-muted">{needle ? "No case matches." : "Your cases will appear here."}</p>}
        <ul className="flex flex-col gap-0.5">
          {shown.map((item) => <CaseLink key={item.case_id} item={item} active={pathname === `/cases/${item.case_id}`} onNavigate={onNavigate} />)}
        </ul>
      </div>
      <div className="border-t border-border-subtle p-3"><AccountMenu onNavigate={onNavigate} /></div>
    </>
  );
}

/** Sidebar on large screens, a drawer on small ones. The page itself scrolls with the window. */
export function AppShell({ children }: { children: React.ReactNode }) {
  const [collapsed, setCollapsed] = useStored("sidebar.collapsed", false);
  const drawer = useRef<HTMLDialogElement>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const closeDrawer = () => setDrawerOpen(false);

  useEffect(() => {
    const dialog = drawer.current;
    if (drawerOpen && !dialog?.open) dialog?.showModal();
    else if (!drawerOpen && dialog?.open) dialog.close();
  }, [drawerOpen]);

  return (
    <>
      <a href="#content" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-base focus:bg-accent-brass focus:px-4 focus:py-2 focus:text-shell-bg">Skip to content</a>

      <aside aria-label="Cases" className={`fixed inset-y-0 left-0 z-30 hidden flex-col border-r border-border-subtle bg-shell-bg-alt lg:flex ${collapsed ? "w-16" : "w-72"}`}>
        <div className={`flex items-center py-4 ${collapsed ? "flex-col gap-3" : "justify-between pl-5 pr-3"}`}>
          <Wordmark compact={collapsed} />
          <button type="button" className="icon-btn" aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} aria-expanded={!collapsed} onClick={() => setCollapsed((v) => !v)}><SidebarSimple size={19} aria-hidden /></button>
        </div>
        {collapsed ? (
          <nav aria-label="Workspace" className="flex flex-1 flex-col items-center gap-2 pb-3">
            <Link href="/cases/new" aria-label="New case" title="New case" className="icon-btn !bg-accent-brass !text-shell-bg hover:!bg-accent-brass-light"><Plus size={17} weight="bold" aria-hidden /></Link>
            <Link href="/cases" aria-label="My cases" title="My cases" className="icon-btn"><FolderOpen size={19} aria-hidden /></Link>
            <div className="mt-auto"><AccountMenu compact /></div>
          </nav>
        ) : <SidebarContent />}
      </aside>

      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-border-subtle bg-shell-bg/95 px-3 py-2 backdrop-blur lg:hidden">
        <button type="button" className="icon-btn" aria-label="Open menu" aria-expanded={drawerOpen} onClick={() => setDrawerOpen(true)}><List size={21} aria-hidden /></button>
        <Wordmark />
        <Link href="/cases/new" aria-label="New case" className="icon-btn !text-accent-brass"><Plus size={20} weight="bold" aria-hidden /></Link>
      </header>
      <dialog ref={drawer} aria-label="Menu" onClose={closeDrawer} onClick={(e) => { if (e.target === drawer.current) closeDrawer(); }}
        className="m-0 h-dvh max-h-none w-[min(20rem,88vw)] max-w-none border-r border-border-default bg-shell-bg-alt p-0 text-text-primary">
        {drawerOpen && (
          <div className="flex h-full flex-col">
            <div className="flex items-center justify-between py-3 pl-5 pr-3"><Wordmark /><button type="button" className="icon-btn" aria-label="Close menu" onClick={closeDrawer}><X size={19} aria-hidden /></button></div>
            <SidebarContent onNavigate={closeDrawer} />
          </div>
        )}
      </dialog>

      <main id="content" className={collapsed ? "lg:pl-16" : "lg:pl-72"}>{children}</main>
    </>
  );
}
