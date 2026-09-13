"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, ArrowRight, Lightbulb } from "@phosphor-icons/react";
import { createCase } from "@/lib/api";

const EXAMPLES = [
  { label: "Loan / Recovery", text: "I lent my friend ₹3 Lakhs last year in June. We agreed he would pay me back in 6 months, but he hasn't returned it yet. I only have a WhatsApp chat as proof." },
  { label: "Property", text: "My landlord is refusing to return my security deposit of ₹50,000 even though I gave the proper 1-month notice before vacating the flat." },
];

export default function NewCase() {
  const router = useRouter();
  const [intake, setIntake] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleStart() {
    if (intake.trim().length < 20) {
      setError("Please provide a little more detail so Swa.Neeti can analyze your situation.");
      return;
    }
    
    setLoading(true);
    setError(null);
    try {
      const created = await createCase(intake);
      
      // Save to local storage for the dashboard
      const stored = localStorage.getItem("swaneeti_cases");
      const cases = stored ? JSON.parse(stored) : [];
      localStorage.setItem("swaneeti_cases", JSON.stringify([created.case_id, ...cases]));
      
      router.push(`/cases/${created.case_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create case");
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-shell-bg text-text-primary p-6 lg:p-12">
      <div className="mx-auto max-w-3xl">
        <Link href="/cases" className="inline-flex items-center gap-2 text-sm font-medium text-text-secondary hover:text-text-primary transition-colors mb-10">
          <ArrowLeft /> Back to Cases
        </Link>
        
        <h1 className="font-display text-4xl tracking-tight mb-2">Tell Swa.Neeti what happened</h1>
        <p className="text-text-secondary mb-10">Provide the facts as you know them. You can attach documents in the next step.</p>

        <div className="bg-surface-raised border border-border-subtle rounded-xl p-2 relative focus-within:border-accent-brass/50 transition-colors">
          <textarea
            value={intake}
            onChange={(e) => {
              setIntake(e.target.value);
              if (error) setError(null);
            }}
            placeholder="Describe your situation here..."
            className="w-full h-64 bg-transparent resize-none p-4 text-lg outline-none placeholder:text-text-muted"
            disabled={loading}
          />
          
          <div className="absolute bottom-4 right-4">
            <button
              onClick={handleStart}
              disabled={loading || intake.trim().length === 0}
              className="flex items-center gap-2 rounded-full bg-accent-brass px-6 py-3 text-sm font-semibold text-shell-bg hover:bg-accent-brass-light disabled:opacity-50 transition-colors"
            >
              {loading ? "Starting..." : "Start Analysis"}
              {!loading && <ArrowRight />}
            </button>
          </div>
        </div>
        
        {error && (
          <div className="mt-4 p-4 rounded-lg bg-semantic-error/10 border border-semantic-error/20 text-semantic-error text-sm">
            {error}
          </div>
        )}

        <div className="mt-12">
          <h3 className="text-sm font-semibold text-text-muted flex items-center gap-2 mb-4">
            <Lightbulb /> Or start with an example
          </h3>
          <div className="grid sm:grid-cols-2 gap-4">
            {EXAMPLES.map((ex) => (
              <button
                key={ex.label}
                onClick={() => setIntake(ex.text)}
                className="text-left p-4 rounded-lg border border-border-subtle hover:border-accent-brass/30 hover:bg-surface-raised transition-colors group"
              >
                <div className="text-sm font-semibold text-text-primary mb-2 group-hover:text-accent-brass transition-colors">{ex.label}</div>
                <div className="text-xs text-text-secondary line-clamp-3 leading-relaxed">{ex.text}</div>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
