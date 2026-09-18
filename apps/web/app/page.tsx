"use client";

import Link from "next/link";
import { ArrowRight } from "@phosphor-icons/react/dist/ssr";
import { 
  BalanceScales, 
  DocumentStack,
  ReasoningNetwork,
  SupremeCourtGeometry
} from "@/components/visuals/justice-vectors";

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-shell-bg font-sans">
      <nav className="flex items-center justify-between p-6 lg:px-8 border-b border-border-subtle bg-shell-bg/80 backdrop-blur-md sticky top-0 z-50">
        <div className="flex items-center gap-2">
          <BalanceScales className="h-6 w-6 text-accent-brass" />
          <span className="font-display font-semibold tracking-tight text-text-primary text-xl">Swa.Neeti</span>
        </div>
        <div className="flex items-center gap-4">
          <Link href="/cases" className="text-sm font-medium text-text-primary hover:text-accent-brass transition-colors">
            My Cases
          </Link>
          <Link href="/cases/new" className="rounded-full bg-accent-brass px-4 py-2 text-sm font-medium text-shell-bg hover:bg-accent-brass-light transition-colors">
            New Case
          </Link>
        </div>
      </nav>

      <main className="flex flex-col items-center justify-center min-h-[80vh] px-6 py-12 text-center">
        <div className="mb-8 relative flex justify-center">
          <BalanceScales className="h-20 w-20 text-accent-brass opacity-90 drop-shadow-level-2" />
        </div>
        
        <h1 className="max-w-2xl font-display text-5xl font-medium tracking-tight text-text-primary sm:text-6xl mb-6">
          Structured legal research for complex Indian-law disputes.
        </h1>
        
        <p className="max-w-2xl text-lg leading-relaxed text-text-secondary mb-10">
          A focused workspace to organize <strong className="text-text-primary font-medium">facts</strong> and <strong className="text-text-primary font-medium">evidence</strong>, identify <strong className="text-text-primary font-medium">issues</strong>, research <strong className="text-text-primary font-medium">authority</strong>, structure <strong className="text-text-primary font-medium">arguments</strong>, and generate a grounded <strong className="text-text-primary font-medium">preliminary assessment</strong>.
        </p>
        
        <div className="flex items-center gap-6">
          <Link href="/cases/new" className="group flex items-center gap-2 rounded-full bg-text-primary px-8 py-3 text-sm font-semibold text-shell-bg hover:bg-surface-document transition-colors">
            Start a Case
            <ArrowRight className="h-4 w-4 group-hover:translate-x-1 transition-transform" />
          </Link>
          <Link href="/cases" className="text-sm font-semibold text-text-primary hover:text-accent-brass transition-colors">
            View Cases
          </Link>
        </div>
      </main>

      <footer className="border-t border-border-subtle py-8">
        <div className="mx-auto max-w-7xl px-6 lg:px-8 text-center text-xs text-text-muted">
          <p>Swa.Neeti &copy; 2026. Source-grounded preliminary legal information, not legal advice.</p>
        </div>
      </footer>
    </div>
  );
}
