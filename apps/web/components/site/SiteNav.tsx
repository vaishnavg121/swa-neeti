"use client";

import { useState } from "react";
import Link from "next/link";
import { List, X } from "@phosphor-icons/react";
import { Wordmark } from "@/components/shell/Wordmark";
import { AuthLinks } from "./AuthLinks";
import { LINKS } from "./nav";

export function SiteNav() {
  const [open, setOpen] = useState(false);
  return (
    <header className="sticky top-0 z-40 border-b border-border-subtle bg-shell-bg/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-6 px-4 py-3 sm:px-6">
        <Wordmark />
        <nav aria-label="Main" className="hidden items-center gap-7 md:flex">
          <Link href="/" className="rounded-sm text-sm text-text-secondary hover:text-text-primary focus-visible-ring">Home</Link>
          {LINKS.map((link) => <Link key={link.href} href={link.href} className="rounded-sm text-sm text-text-secondary hover:text-text-primary focus-visible-ring">{link.label}</Link>)}
        </nav>
        <div className="hidden items-center gap-3 md:flex"><AuthLinks /></div>
        <button type="button" className="icon-btn md:hidden" aria-expanded={open} aria-controls="site-menu" aria-label={open ? "Close menu" : "Open menu"} onClick={() => setOpen((v) => !v)}>{open ? <X size={20} aria-hidden /> : <List size={21} aria-hidden />}</button>
      </div>
      {open && (
        <nav id="site-menu" aria-label="Main" className="border-t border-border-subtle px-4 pb-5 pt-2 md:hidden" onClick={() => setOpen(false)}>
          <Link href="/" className="block py-2.5">Home</Link>
          {LINKS.map((link) => <Link key={link.href} href={link.href} className="block py-2.5">{link.label}</Link>)}
          <div className="mt-3 flex gap-3"><AuthLinks /></div>
        </nav>
      )}
    </header>
  );
}
