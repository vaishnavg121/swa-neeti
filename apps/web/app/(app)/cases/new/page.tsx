"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Paperclip, X } from "@phosphor-icons/react";
import { createCase, errorMessage, uploadDocument } from "@/lib/api";
import { useAccountKey } from "@/lib/account";
import { useCases } from "@/lib/cases-store";
import { ACCEPTED_FILE_TYPES, validateCaseDocument } from "@/lib/upload";
import { useStored } from "@/lib/use-stored";
import { markAnalysisStarted } from "@/lib/use-case-workspace";
import { ModelPicker } from "@/components/workspace/ModelPicker";
import { AnalysisProgress } from "@/components/workspace/AnalysisProgress";

const EXAMPLES = [
  { label: "Security deposit", text: "I paid a security deposit of ₹60,000 by bank transfer to my landlord in Pune under a written agreement that it would be returned within one month of vacating. I vacated on 31 January 2026 and he returned only ₹27,000, deducting for repainting and a power bill I say I already paid." },
  { label: "Money lent to a friend", text: "I lent my friend ₹2,00,000 by bank transfer in March 2024. He agreed on WhatsApp to repay it within six months, but he has not returned anything and now says the money was a gift." },
  { label: "Defective product", text: "I bought a refrigerator for ₹38,000 in October 2025. It stopped cooling within three weeks. The shop and the company have each told me to speak to the other, and nobody has repaired or replaced it." },
];

export default function NewCasePage() {
  const router = useRouter();
  const account = useAccountKey();
  const { reload } = useCases();
  const [intake, setIntake] = useStored(`${account}.new-case.draft`, "");
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sentAt, setSentAt] = useState<number | null>(null);
  const attempt = useRef<{ text: string; key: string; caseId?: string; sent: number } | null>(null);

  const addFiles = (chosen: FileList | null) => {
    const list = Array.from(chosen ?? []);
    const problem = list.map(validateCaseDocument).find(Boolean);
    setError(problem ?? null);
    if (!problem) setFiles((old) => [...old, ...list]);
  };

  const start = async () => {
    const text = intake.trim();
    if (text.length < 20) { setError("Add a little more detail: what happened, when, and what you want to resolve."); return; }
    setError(null);
    // A retry of the same text reuses its key, so it can never create a second case.
    if (attempt.current?.text !== text) attempt.current = { text, key: crypto.randomUUID(), sent: 0 };
    const current = attempt.current;
    const pressed = Date.now();
    setSentAt(pressed);
    try {
      setBusy("Saving your case…");
      current.caseId ??= (await createCase(text, current.key)).case_id;
      markAnalysisStarted(current.caseId, pressed);
      while (current.sent < files.length) {
        setBusy(`Reading ${files[current.sent].name}…`);
        await uploadDocument(current.caseId, files[current.sent]);
        current.sent += 1;
      }
      setBusy("Opening your case…");
      setIntake("");
      void reload();
      router.push(`/cases/${current.caseId}`);
    } catch (err) {
      setError(errorMessage(err, "Your case could not be created. Your description is still here; please try again."));
      setBusy(null);
    }
  };

  return (
    <div className="mx-auto max-w-3xl px-4 py-8 sm:px-6 lg:py-12">
      <h1 className="font-display text-4xl font-medium tracking-tight">What happened?</h1>
      <p className="mt-2 max-w-prose text-text-secondary">Write it the way you would tell a friend. Dates, amounts, agreements and messages help most. You can correct or add to it later.</p>

      <div className="mt-8 rounded-lg border border-border-default bg-shell-secondary transition-colors focus-within:border-accent-brass">
        <textarea aria-label="Describe what happened" value={intake} disabled={!!busy} maxLength={20000} rows={9}
          onChange={(e) => { setIntake(e.target.value); setError(null); }}
          placeholder="For example: I paid a deposit to my landlord in January…"
          className="block w-full resize-y bg-transparent px-5 py-4 text-[17px] leading-relaxed placeholder:text-text-muted focus:outline-none" />
        {files.length > 0 && (
          <ul className="flex flex-wrap gap-2 px-5 pb-3">
            {files.map((file, i) => (
              <li key={`${file.name}-${i}`} className="flex items-center gap-2 rounded-sm border border-border-default py-1 pl-2.5 pr-1 text-[13px] text-text-secondary">
                <span className="max-w-56 truncate">{file.name}</span>
                <button type="button" aria-label={`Remove ${file.name}`} disabled={!!busy} onClick={() => { if (attempt.current && i < attempt.current.sent) attempt.current.sent -= 1; setFiles((old) => old.filter((_, k) => k !== i)); }} className="rounded-sm p-1 hover:text-text-primary focus-visible-ring"><X size={13} aria-hidden /></button>
              </li>
            ))}
          </ul>
        )}
        <div className="flex flex-wrap items-center gap-3 border-t border-border-subtle px-3 py-3">
          <label className={`btn mr-auto cursor-pointer !px-3 text-text-secondary hover:text-text-primary has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-accent-brass ${busy ? "pointer-events-none opacity-50" : ""}`}>
            <Paperclip size={17} aria-hidden /> Attach documents
            <input type="file" multiple accept={ACCEPTED_FILE_TYPES} disabled={!!busy} className="sr-only" onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
          </label>
          <ModelPicker disabled={!!busy} className="max-sm:order-1 max-sm:w-full" />
          <button type="button" onClick={() => void start()} disabled={!!busy || !intake.trim()} className="btn-primary">
            {busy ?? <>Start analysis <ArrowRight size={16} aria-hidden /></>}
          </button>
        </div>
      </div>
      {error && <p role="alert" className="mt-3 text-sm text-semantic-danger">{error}</p>}
      {busy && <div className="mt-5"><AnalysisProgress events={[]} since={sentAt} preparing={busy} /></div>}
      <p className="mt-3 text-[13px] text-text-muted">PDF with selectable text, TXT or Markdown. Swa.Neeti gives preliminary research support, not legal advice. Leave out names and details you would not want stored.</p>
      <p className="mt-2 text-[13px] text-text-muted">This is a student project in preview, for prototyping only. What you share is at your own discretion.</p>

      <h2 className="mt-12 font-display text-xl font-medium">Try an example</h2>
      <ul className="mt-3 divide-y divide-border-subtle border-y border-border-subtle">
        {EXAMPLES.map((example) => (
          <li key={example.label}>
            <button type="button" disabled={!!busy} onClick={() => { setIntake(example.text); setError(null); window.scrollTo({ top: 0 }); }} className="group w-full py-4 text-left focus-visible-ring">
              <span className="block text-[15px] font-medium group-hover:text-accent-brass">{example.label}</span>
              <span className="mt-1 line-clamp-2 text-sm text-text-muted">{example.text}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
