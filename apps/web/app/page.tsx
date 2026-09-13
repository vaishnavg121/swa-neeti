import Link from "next/link";
import { BalanceScales, SupremeCourtGeometry, DocumentStack, ReasoningNetwork } from "@/components/visuals/justice-vectors";
import { ArrowRight, ShieldCheck } from "@phosphor-icons/react/dist/ssr";

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-shell-bg text-text-primary selection:bg-accent-brass selection:text-shell-bg">
      {/* Navigation */}
      <nav className="mx-auto flex max-w-7xl items-center justify-between px-6 py-6 lg:px-8">
        <div className="flex items-center gap-2">
          <BalanceScales className="h-6 w-6 text-accent-brass" />
          <span className="font-display text-xl font-semibold tracking-tight text-text-primary">Swa.Neeti</span>
        </div>
        <div className="hidden md:flex gap-8 text-sm font-medium text-text-secondary">
          <a href="#how-it-works" className="hover:text-text-primary transition-colors">How it works</a>
          <a href="#capabilities" className="hover:text-text-primary transition-colors">Capabilities</a>
          <a href="#grounding" className="hover:text-text-primary transition-colors">Grounding</a>
        </div>
        <div className="flex items-center gap-4">
          <Link href="/cases" className="text-sm font-medium text-text-primary hover:text-accent-brass transition-colors">
            My Cases
          </Link>
          <Link href="/cases/new" className="rounded-full bg-accent-brass px-4 py-2 text-sm font-medium text-shell-bg hover:bg-accent-brass-light transition-colors">
            Start a Case
          </Link>
        </div>
      </nav>

      {/* Hero Section */}
      <main>
        <div className="relative isolate overflow-hidden pt-14 lg:pt-20">
          <div className="mx-auto max-w-7xl px-6 lg:flex lg:items-center lg:gap-x-10 lg:px-8">
            <div className="mx-auto max-w-2xl lg:mx-0 lg:max-w-xl lg:flex-auto">
              <div className="mb-6 flex">
                <span className="rounded-full border border-border-subtle bg-shell-secondary px-3 py-1 text-[11px] font-semibold uppercase tracking-widest text-accent-brass">
                  Clarity in Law. Grounded in Evidence.
                </span>
              </div>
              <h1 className="mt-4 max-w-lg font-display text-5xl font-medium tracking-tight text-text-primary sm:text-7xl leading-[1.1]">
                Better Questions.<br />
                <span className="text-accent-brass">Stronger Positions.</span>
              </h1>
              <p className="mt-6 text-lg leading-relaxed text-text-secondary">
                Swa.Neeti helps you structure a legal situation, identify missing facts, research Indian law and precedent, connect evidence and receive a grounded preliminary analysis.
              </p>
              <div className="mt-10 flex items-center gap-x-6">
                <Link href="/cases/new" className="group flex items-center gap-2 rounded-full bg-text-primary px-6 py-3 text-sm font-semibold text-shell-bg hover:bg-surface-document transition-colors">
                  Start a New Case
                  <ArrowRight className="h-4 w-4 group-hover:translate-x-1 transition-transform" />
                </Link>
                <a href="#how-it-works" className="text-sm font-semibold leading-6 text-text-primary hover:text-accent-brass transition-colors">
                  See How It Works <span aria-hidden="true">↓</span>
                </a>
              </div>
            </div>
            
            {/* Visual Composition */}
            <div className="mt-16 sm:mt-24 lg:mt-0 lg:flex-shrink-0 lg:flex-grow relative h-[500px] w-full flex justify-center items-center">
              <div className="absolute inset-0 bg-gradient-to-tr from-shell-bg to-shell-secondary opacity-50 z-0 rounded-full blur-3xl" />
              <SupremeCourtGeometry className="absolute text-border-default h-96 w-96 opacity-20 transform -translate-y-10" />
              <ReasoningNetwork className="absolute text-accent-brass h-64 w-64 opacity-40 animate-pulse" style={{ animationDuration: '4s' }} />
              <DocumentStack className="absolute text-text-primary h-32 w-32 transform translate-x-20 translate-y-20 drop-shadow-level-2" />
              <BalanceScales className="absolute text-accent-brass h-48 w-48 drop-shadow-level-3 transform -translate-x-10 -translate-y-5" />
            </div>
          </div>
        </div>

        {/* How It Works */}
        <section id="how-it-works" className="py-24 sm:py-32 bg-shell-secondary">
          <div className="mx-auto max-w-7xl px-6 lg:px-8">
            <div className="mx-auto max-w-2xl lg:mx-0">
              <h2 className="font-display text-3xl tracking-tight text-text-primary sm:text-4xl">How it works</h2>
              <p className="mt-6 text-lg leading-8 text-text-secondary">A structured approach to uncovering the strength of your position.</p>
            </div>
            <div className="mx-auto mt-16 max-w-2xl sm:mt-20 lg:mt-24 lg:max-w-none">
              <dl className="grid max-w-xl grid-cols-1 gap-x-8 gap-y-16 lg:max-w-none lg:grid-cols-4">
                {[
                  { name: '01. Describe your case', description: 'Provide the facts as you know them. Plain English is perfectly fine.' },
                  { name: '02. Fill the gaps', description: 'Swa.Neeti identifies missing facts and asks targeted questions to clarify.' },
                  { name: '03. Research & analysis', description: 'Automatic grounding against Indian statutes and Supreme Court precedent.' },
                  { name: '04. Understand your position', description: 'Review what supports you, what weakens you, and the next steps.' },
                ].map((feature) => (
                  <div key={feature.name} className="flex flex-col">
                    <dt className="flex items-center gap-x-3 font-display text-lg font-semibold leading-7 text-text-primary">
                      {feature.name}
                    </dt>
                    <dd className="mt-4 flex flex-auto flex-col font-sans text-base leading-7 text-text-secondary">
                      <p className="flex-auto">{feature.description}</p>
                    </dd>
                  </div>
                ))}
              </dl>
            </div>
          </div>
        </section>

        {/* Capabilities & Grounding */}
        <section id="capabilities" className="py-24 sm:py-32 border-t border-border-subtle">
          <div className="mx-auto max-w-7xl px-6 lg:px-8">
            <div className="grid lg:grid-cols-2 gap-16">
              <div>
                <h2 className="font-display text-3xl tracking-tight text-text-primary">Core Capabilities</h2>
                <ul className="mt-8 space-y-4 text-text-secondary">
                  {['Structured case analysis', 'Indian statutes & Supreme Court precedent', 'Missing-fact clarification', 'Evidence/document analysis', 'Adversarial reasoning', 'Provenance / source grounding', 'Case management'].map((item) => (
                    <li key={item} className="flex items-center gap-3">
                      <ShieldCheck className="h-5 w-5 text-accent-brass" />
                      {item}
                    </li>
                  ))}
                </ul>
              </div>
              <div id="grounding">
                <h2 className="font-display text-3xl tracking-tight text-text-primary mb-8">Grounding Hierarchy</h2>
                <div className="space-y-4">
                  {[
                    { label: 'FACT', color: 'bg-shell-secondary border-border-subtle', text: 'text-text-primary' },
                    { label: 'EVIDENCE', color: 'bg-border-subtle border-border-default', text: 'text-text-primary' },
                    { label: 'STATUTE', color: 'bg-semantic-statute/20 border-semantic-statute/50', text: 'text-semantic-statute' },
                    { label: 'PRECEDENT', color: 'bg-semantic-precedent/20 border-semantic-precedent/50', text: 'text-semantic-precedent' },
                    { label: 'ANALYSIS', color: 'bg-accent-brass/20 border-accent-brass/50', text: 'text-accent-brass' },
                  ].map((tier, i) => (
                    <div key={tier.label} className={`flex items-center p-4 rounded-base border ${tier.color} transition-all`} style={{ marginLeft: `${i * 12}px` }}>
                      <span className={`font-mono text-sm tracking-widest ${tier.text}`}>{tier.label}</span>
                    </div>
                  ))}
                </div>
                <p className="mt-6 text-sm text-text-muted">Swa.Neeti strictly distinguishes between these categories to ensure reliable preliminary analysis.</p>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-border-subtle py-8">
        <div className="mx-auto max-w-7xl px-6 lg:px-8 flex justify-between items-center text-xs text-text-muted">
          <p>Swa.Neeti &copy; 2026. Source-grounded preliminary legal information, not legal advice.</p>
        </div>
      </footer>
    </div>
  );
}
