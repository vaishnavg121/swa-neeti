import Link from "next/link";
import { Wordmark } from "@/components/shell/Wordmark";
import { LINKS, REPOSITORY } from "./nav";

export function SiteFooter() {
  const link = "rounded-sm text-sm text-text-muted hover:text-text-primary focus-visible-ring";
  return (
    <footer className="border-t border-border-subtle">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-12 sm:px-6 md:grid-cols-[1fr_auto_auto] md:gap-16">
        <div className="max-w-md">
          <Wordmark />
          <p className="mt-4 text-sm leading-relaxed text-text-muted">Swa.Neeti gives preliminary research support for Indian law. It is not a lawyer, does not give legal advice and does not create a lawyer and client relationship.</p>
          <p className="mt-4 text-sm text-text-muted">Designed and built by Venkatanaga Vaishnav Gadamsetty.</p>
        </div>
        <nav aria-label="Product" className="flex flex-col gap-2.5">{LINKS.map((l) => <Link key={l.href} href={l.href} className={link}>{l.label}</Link>)}<Link href="/#questions" className={link}>Questions</Link></nav>
        <nav aria-label="Legal and source" className="flex flex-col gap-2.5">
          <Link href="/privacy" className={link}>Privacy</Link>
          <Link href="/terms" className={link}>Terms of use</Link>
          <Link href="/disclaimer" className={link}>Disclaimer</Link>
          <a href={REPOSITORY} target="_blank" rel="noreferrer noopener" className={link}>Source on GitHub</a>
        </nav>
      </div>
    </footer>
  );
}
