"use client";

import Link from "next/link";
import { Building, Gavel, Lightbulb, FileText, MagnifyingGlass, Shield, Sparkle } from "@phosphor-icons/react";

const steps = [
  {
    number: "01",
    title: "Describe what happened",
    description: "Write a plain-language description of your case. Include who was involved, when it occurred, what evidence you have, and what you want to understand.",
    icon: FileText,
  },
  {
    number: "02",
    title: "Clarify what is missing",
    description: "Swa.Neeti identifies legally material gaps in your description and asks focused follow-up questions. You answer naturally in the conversation.",
    icon: MagnifyingGlass,
  },
  {
    number: "03",
    title: "Attach evidence",
    description: "Upload PDFs, text files, or Markdown documents. Swa.Neeti extracts text, links it to your facts, and reconciles it with your case.",
    icon: Shield,
  },
  {
    number: "04",
    title: "Research law and precedent",
    description: "Swa.Neeti searches the Indian legal corpus — 8 central statutes and Supreme Court judgments — and retrieves only verifiable authority.",
    icon: Building,
  },
  {
    number: "05",
    title: "Understand grounded reasoning",
    description: "Receive a structured analysis where every legal proposition cites its source. Facts, evidence, statutes, precedent, and analysis are visually separated.",
    icon: Lightbulb,
  },
];

const capabilities = [
  { title: "Case intake", description: "Structured extraction of facts, parties, events, and evidence from plain language." },
  { title: "Missing-fact identification", description: "Only legally material questions, with materiality scoring and reasoning." },
  { title: "Evidence inspection", description: "Uploaded documents are chunked, embedded, and linked to facts with provenance." },
  { title: "Statutory research", description: "Bounded retrieval from 8 central Indian statutes with exact section provenance." },
  { title: "Supreme Court precedent", description: "Curated judgments with paragraph-level citations and binding-status signals." },
  { title: "Contradiction detection", description: "Conflicts between evidence, facts, and claims are surfaced, not hidden." },
  { title: "Research-gap identification", description: "Explicit corpus coverage gaps and unsupported propositions are flagged." },
  { title: "Grounded synthesis", description: "Preliminary analysis with every proposition traced to a source chunk." },
];

function LandingPage() {
  return (
    <div className="min-h-screen bg-shell-bg">
      <header className="fixed top-0 left-0 right-0 z-40 bg-shell-bg/80 backdrop-blur-sm border-b border-border-subtle">
        <nav className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-accent text-lg font-black text-shell-bg">S</span>
            <div>
              <p className="text-base font-semibold text-text-primary">Swa.Neeti</p>
              <p className="text-xs text-text-muted">Grounded case reasoning</p>
            </div>
          </div>
          <div className="hidden md:flex items-center gap-8">
            <Link href="#how-it-works" className="text-sm text-text-secondary hover:text-text-primary transition">How it works</Link>
            <Link href="#capabilities" className="text-sm text-text-secondary hover:text-text-primary transition">Capabilities</Link>
            <Link href="#grounding" className="text-sm text-text-secondary hover:text-text-primary transition">Grounding</Link>
          </div>
          <Link href="/cases" className="rounded-base bg-accent px-5 py-2 text-sm font-semibold text-shell-bg transition hover:bg-accent-muted focus-visible-ring">
            Start a case
          </Link>
        </nav>
      </header>

      <main>
        <section className="relative pt-32 pb-20 md:pt-40 md:pb-28 px-4 sm:px-6 lg:px-8 overflow-hidden">
          <div className="mx-auto max-w-7xl">
            <div className="grid lg:grid-cols-[1.2fr_0.8fr] gap-12 lg:gap-16 items-start">
              <div className="prose-width">
                <p className="text-xs font-semibold uppercase tracking-[0.18em] text-accent mb-6 animate-fade-in">Grounded legal case reasoning</p>
                <h1 className="text-display font-display font-semibold tracking-tight text-text-primary mb-6 animate-slide-up">
                  Understand your case.<br />Research what matters.
                </h1>
                <p className="text-body text-text-secondary max-w-xl mb-8 animate-slide-up" style={{ animationDelay: '100ms' }}>
                  Swa.Neeti connects your facts, evidence, Indian law, and Supreme Court precedent into structured reasoning you can audit.
                </p>
                <div className="flex flex-wrap items-center gap-4 animate-slide-up" style={{ animationDelay: '200ms' }}>
                  <Link href="/cases" className="rounded-base bg-accent px-6 py-3 text-sm font-semibold text-shell-bg transition hover:bg-accent-muted focus-visible-ring">
                    Start a case
                  </Link>
                  <Link href="#how-it-works" className="rounded-base bg-surface-elevated border border-border-default px-6 py-3 text-sm font-semibold text-text-primary hover:bg-surface-base transition focus-visible-ring">
                    See how Swa.Neeti reasons
                  </Link>
                </div>
                <p className="mt-6 text-xs text-text-muted animate-fade-in" style={{ animationDelay: '300ms' }}>
                  Legal information support — not a substitute for qualified legal counsel.
                </p>
              </div>
              <div className="relative animate-fade-in" style={{ animationDelay: '400ms' }}>
                <LegalArtwork />
              </div>
            </div>
          </div>
        </section>

        <section id="how-it-works" className="py-20 md:py-28 px-4 sm:px-6 lg:px-8 bg-surface-base/30 border-y border-border-subtle">
          <div className="mx-auto max-w-7xl">
            <header className="text-center mb-16">
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-accent mb-3">How it works</p>
              <h2 className="text-h1 font-display font-semibold text-text-primary max-w-2xl mx-auto">
                From description to grounded analysis in five steps
              </h2>
            </header>
            <div className="space-y-12 md:space-y-16">
              {steps.map((step, index) => (
                <article key={step.number} className={`flex gap-8 ${index % 2 === 1 ? 'flex-row-reverse' : ''} animate-fade-in`}>
                  <div className="flex-shrink-0 w-16 flex items-center justify-center">
                    <div className="relative">
                      <div className="w-12 h-12 rounded-full bg-surface-elevated border border-border-subtle flex items-center justify-center text-2xl font-display font-bold text-accent">
                        {step.number}
                      </div>
                      {index < steps.length - 1 && (
                        <div className="absolute left-1/2 top-[3rem] bottom-0 w-px border-l border-dashed border-border-subtle" />
                      )}
                    </div>
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-3 mb-3">
                      <step.icon className="h-5 w-5 text-accent" aria-hidden="true" />
                      <h3 className="text-h2 font-display font-semibold text-text-primary">{step.title}</h3>
                    </div>
                    <p className="text-body text-text-secondary prose-width">{step.description}</p>
                  </div>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section id="grounding" className="py-20 md:py-28 px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-7xl">
            <header className="text-center mb-16">
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-accent mb-3">Grounding</p>
              <h2 className="text-h1 font-display font-semibold text-text-primary max-w-2xl mx-auto">
                Every proposition traces to a source. Facts, evidence, law, precedent, and analysis are never mixed.
              </h2>
            </header>
            <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-5">
              <GroundingCard
                label="FACT"
                icon={FileText}
                accent="semantic-fact"
                description="User statements from the case description with exact source text"
              />
              <GroundingCard
                label="EVIDENCE"
                icon={Shield}
                accent="semantic-evidence"
                description="Uploaded document chunks with page, line, and extraction provenance"
              />
              <GroundingCard
                label="STATUTE"
                icon={Building}
                accent="semantic-statute"
                description="Exact statutory provisions with section paths and official URLs"
              />
              <GroundingCard
                label="PRECEDENT"
                icon={Gavel}
                accent="semantic-precedent"
                description="Supreme Court judgments with paragraph-level citations and binding status"
              />
              <GroundingCard
                label="ANALYSIS"
                icon={Lightbulb}
                accent="semantic-analysis"
                description="Synthesized assessments linked to authority chunks and evidence"
              />
            </div>
          </div>
        </section>

        <section id="capabilities" className="py-20 md:py-28 px-4 sm:px-6 lg:px-8 bg-surface-base/30 border-y border-border-subtle">
          <div className="mx-auto max-w-7xl">
            <header className="text-center mb-16">
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-accent mb-3">Capabilities</p>
              <h2 className="text-h1 font-display font-semibold text-text-primary max-w-2xl mx-auto">
                Real capabilities. No fabricated citations. No invented law.
              </h2>
            </header>
            <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {capabilities.map((cap) => (
                <article key={cap.title} className="rounded-xl border border-border-default bg-surface-base p-6 transition hover:border-accent/30 animate-fade-in">
                  <h3 className="text-lg font-semibold text-text-primary mb-2">{cap.title}</h3>
                  <p className="text-sm text-text-secondary">{cap.description}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="py-20 md:py-28 px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-7xl text-center">
            <h2 className="text-h1 font-display font-semibold text-text-primary mb-6">
              Source-grounded. Evidence-aware. Conservative under uncertainty.
            </h2>
            <p className="text-body text-text-secondary prose-width mx-auto mb-10">
              Swa.Neeti supports legal research and reasoning. It does not fabricate statutes, cases, or citations.
              Uncertainty is a normal product state — not an error. Every analysis reaches a completion state with
              explicit gaps where authority is insufficient.
            </p>
            <Link href="/cases" className="inline-flex items-center gap-2 rounded-base bg-accent px-6 py-3 text-sm font-semibold text-shell-bg transition hover:bg-accent-muted focus-visible-ring">
              <Sparkle className="h-4 w-4" />
              Start a new case
            </Link>
          </div>
        </section>
      </main>

      <footer className="border-t border-border-subtle py-12 px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-7xl flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-accent text-base font-black text-shell-bg">S</span>
            <div>
              <p className="text-sm font-semibold text-text-primary">Swa.Neeti</p>
              <p className="text-xs text-text-muted">Grounded case reasoning</p>
            </div>
          </div>
          <p className="text-xs text-text-muted">
            Legal information support — not a substitute for qualified legal counsel.
          </p>
        </div>
      </footer>
    </div>
  );
}

export default LandingPage;

function GroundingCard({ label, icon: Icon, accent, description }: { label: string; icon: React.ComponentType<{ className?: string }>; accent: string; description: string }) {
  const accentClasses = {
    "semantic-fact": "border-semantic-fact",
    "semantic-evidence": "border-semantic-evidence",
    "semantic-statute": "border-semantic-statute",
    "semantic-precedent": "border-semantic-precedent",
    "semantic-analysis": "border-semantic-analysis",
  };
  return (
    <article className={`rounded-xl border-2 p-6 transition hover:scale-[1.02] ${accentClasses[accent as keyof typeof accentClasses]}`}>
      <div className="flex items-center gap-3 mb-4">
        <Icon className="h-5 w-5 text-accent" aria-hidden="true" />
        <span className="text-xs font-semibold uppercase tracking-[0.18em] text-accent">{label}</span>
      </div>
      <p className="text-sm text-text-secondary">{description}</p>
    </article>
  );
}

function LegalArtwork() {
  return (
    <div className="relative max-w-[520px] mx-auto aspect-[4/3]">
      <svg
        viewBox="0 0 520 390"
        className="w-full h-full text-text-muted/30"
        aria-hidden="true"
        role="img"
        aria-label="Lady Justice with scales, law books, and legal architecture"
      >
        <defs>
          <linearGradient id="metalGradient" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="currentColor" stopOpacity="0.4" />
            <stop offset="50%" stopColor="currentColor" stopOpacity="0.15" />
            <stop offset="100%" stopColor="currentColor" stopOpacity="0.05" />
          </linearGradient>
        </defs>
        <g opacity="0.15">
          <path d="M60 390 L120 180 L180 390 Z" fill="none" stroke="currentColor" strokeWidth="1.5" />
          <path d="M340 390 L400 180 L460 390 Z" fill="none" stroke="currentColor" strokeWidth="1.5" />
          <path d="M200 390 L260 120 L320 390 Z" fill="none" stroke="currentColor" strokeWidth="1" opacity="0.1" />
        </g>
        <g transform="translate(80, 200)">
          <rect x="0" y="0" width="80" height="120" rx="2" fill="url(#metalGradient)" stroke="currentColor" strokeWidth="0.5" />
          <rect x="5" y="10" width="70" height="8" rx="1" fill="currentColor" opacity="0.2" />
          <rect x="5" y="25" width="70" height="8" rx="1" fill="currentColor" opacity="0.15" />
          <rect x="5" y="40" width="70" height="8" rx="1" fill="currentColor" opacity="0.1" />
          <rect x="0" y="0" width="80" height="120" rx="2" fill="none" stroke="currentColor" strokeWidth="0.5" opacity="0.3" />
          <rect x="-8" y="20" width="96" height="8" rx="2" fill="currentColor" opacity="0.15" />
          <rect x="-8" y="35" width="96" height="8" rx="2" fill="currentColor" opacity="0.1" />
          <rect x="-8" y="50" width="96" height="8" rx="2" fill="currentColor" opacity="0.08" />
        </g>
        <g transform="translate(260, 80)">
          <g transform="translate(0, -20)">
            <line x1="0" y1="0" x2="0" y2="60" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
            <line x1="-40" y1="10" x2="40" y2="10" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
            <circle cx="-40" cy="10" r="8" fill="none" stroke="currentColor" strokeWidth="1.5" />
            <circle cx="40" cy="10" r="8" fill="currentColor" opacity="0.2" stroke="currentColor" strokeWidth="1.5" />
            <path d="M-40 10 Q-50 30 -40 50" fill="none" stroke="currentColor" strokeWidth="1.5" opacity="0.3" />
            <path d="M40 10 Q50 30 40 50" fill="none" stroke="currentColor" strokeWidth="1.5" opacity="0.3" />
          </g>
          <ellipse cx="0" cy="100" rx="35" ry="50" fill="none" stroke="currentColor" strokeWidth="1.5" opacity="0.3" />
          <ellipse cx="0" cy="50" rx="18" ry="20" fill="none" stroke="currentColor" strokeWidth="1.5" opacity="0.2" />
          <line x1="-10" y1="45" x2="10" y2="45" stroke="currentColor" strokeWidth="2" strokeLinecap="round" opacity="0.3" />
          <path d="M-15 70 Q0 95 15 70" fill="none" stroke="currentColor" strokeWidth="1.5" opacity="0.2" />
        </g>
        <g transform="translate(400, 220)">
          <rect x="0" y="0" width="70" height="100" rx="2" fill="currentColor" opacity="0.1" stroke="currentColor" strokeWidth="0.5" />
          <line x1="10" y1="15" x2="60" y2="15" stroke="currentColor" opacity="0.15" strokeWidth="1" />
          <line x1="10" y1="30" x2="55" y2="30" stroke="currentColor" opacity="0.12" strokeWidth="1" />
          <line x1="10" y1="45" x2="60" y2="45" stroke="currentColor" opacity="0.1" strokeWidth="1" />
          <line x1="10" y1="60" x2="50" y2="60" stroke="currentColor" opacity="0.08" strokeWidth="1" />
          <path d="M10 75 Q35 95 60 75" fill="none" stroke="currentColor" opacity="0.1" strokeWidth="1.5" strokeDasharray="4 4" />
        </g>
        <g opacity="0.05" transform="translate(260, 280)">
          <circle cx="0" cy="0" r="60" fill="none" stroke="currentColor" strokeWidth="0.5" />
          <circle cx="0" cy="0" r="40" fill="none" stroke="currentColor" strokeWidth="0.5" />
          <circle cx="0" cy="0" r="20" fill="none" stroke="currentColor" strokeWidth="0.5" />
          <line x1="0" y1="-60" x2="0" y2="60" stroke="currentColor" strokeWidth="0.5" />
          <line x1="-60" y1="0" x2="60" y2="0" stroke="currentColor" strokeWidth="0.5" />
          {Array.from({ length: 8 }).map((_, i) => (
            <line
              key={i}
              x1={Math.cos(i * Math.PI / 4) * 20}
              y1={Math.sin(i * Math.PI / 4) * 20}
              x2={Math.cos(i * Math.PI / 4) * 60}
              y2={Math.sin(i * Math.PI / 4) * 60}
              stroke="currentColor"
              strokeWidth="0.5"
            />
          ))}
        </g>
      </svg>
    </div>
  );
}