"use client";

import { useState } from "react";

type Props = { onSubmit: (intake: string) => void; loading: boolean };

export function CaseInput({ onSubmit, loading }: Props) {
  const example = "I transferred ₹3 lakh to my friend after he said he would return it in three months. It has been eight months and now he refuses. I have the bank transfer and WhatsApp messages.";
  const [intake, setIntake] = useState(example);

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = intake.trim();
    if (text.length >= 20) {
      onSubmit(text);
    }
  }

  return (
    <section className="rounded-lg border border-slate-800 bg-slate-950/50 p-5 shadow-2xl shadow-black/10">
      <div className="mb-5">
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-sky-300">New case</p>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight text-white">Describe what happened</h1>
        <p className="mt-2 max-w-xl text-sm leading-6 text-slate-400">
          Include who was involved, when it occurred, evidence you have, and what you want to understand.
        </p>
      </div>
      <form onSubmit={handleSubmit}>
        <textarea
          name="intake"
          value={intake}
          onChange={(e) => setIntake(e.target.value)}
          required
          minLength={20}
          aria-label="Case description"
          className="h-52 w-full resize-y rounded-lg border border-slate-700 bg-slate-900/80 p-4 text-[15px] leading-6 text-slate-100 outline-none transition placeholder:text-slate-500 focus:border-sky-500 focus:ring-2 focus:ring-sky-500/20"
          placeholder="Describe what happened, who was involved, when it occurred, what evidence you have, and what you want to understand."
        />
        <div className="mt-4 flex items-center justify-between gap-4">
          <p className="text-xs text-slate-500">Legal information support — not a substitute for a qualified lawyer.</p>
          <button
            disabled={loading}
            className="rounded-lg bg-sky-400 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-sky-300 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? "Starting analysis…" : "Start initial analysis"}
          </button>
        </div>
      </form>
    </section>
  );
}
