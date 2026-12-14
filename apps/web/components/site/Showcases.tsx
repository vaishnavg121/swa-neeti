"use client";

import { useState } from "react";
import { Reveal } from "./Reveal";

const MESSAGES = [
  { label: "Ask a question", you: "What is the strongest argument against me?", reply: "That the deduction was agreed in writing. Your account does not say whether the agreement mentions painting, so this is open.", effect: "Nothing in the case changes." },
  { label: "Correct a fact", you: "Correction: the deposit was ₹65,000.", reply: "Recorded. The amount in your case is now ₹65,000, and the balance in question is ₹38,000.", effect: "₹60,000 is kept in the history as corrected." },
  { label: "Try a what if", you: "What if the agreement allowed painting charges?", reply: "Then the question would move from whether he could deduct to whether the amount was reasonable.", effect: "The scenario is never saved as a fact." },
];

export function ConversationDemo() {
  const [index, setIndex] = useState(0);
  const item = MESSAGES[index];
  return (
    <div>
      <div role="group" aria-label="Kind of message" className="flex flex-wrap gap-2">
        {MESSAGES.map((m, i) => <button key={m.label} type="button" aria-pressed={i === index} onClick={() => setIndex(i)} className={`rounded-full border px-3.5 py-1.5 text-sm transition-colors focus-visible-ring ${i === index ? "border-accent-brass text-accent-brass-light" : "border-border-default text-text-muted hover:text-text-primary"}`}>{m.label}</button>)}
      </div>
      <div key={index} className="animate-rise mt-5 min-h-[15rem]" aria-live="polite">
        <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-tr-sm bg-shell-secondary-alt px-4 py-2.5 text-[16px]">{item.you}</p>
        <p className="mt-4 max-w-[90%] text-[16px] leading-relaxed text-text-secondary">{item.reply}</p>
        <p className="mt-4 border-t border-border-subtle pt-3 text-[14px] text-accent-brass">{item.effect}</p>
      </div>
    </div>
  );
}

export function SourceDemo() {
  return (
    <Reveal className="group/seen">
      <p className="border-l-2 border-accent-brass pl-4 text-[17px] leading-relaxed">“You can claim compensation for loss that naturally follows from a broken contract.”</p>
      <div className="ml-4 h-10 w-px origin-top scale-y-0 bg-accent-brass transition-transform duration-700 group-data-[seen]/seen:scale-y-100" aria-hidden />
      <figure className="rounded-sm bg-surface-document px-6 py-5 text-text-on-document">
        <figcaption className="text-[13px] font-medium">Indian Contract Act, 1872, Section 73</figcaption>
        <blockquote className="mt-2 font-display text-[18px] leading-relaxed">When a contract has been broken, the party who suffers by such breach is entitled to receive, from the party who has broken the contract, <span className="bg-[linear-gradient(#DAC187,#DAC187)] bg-[length:0%_100%] bg-no-repeat transition-[background-size] delay-500 duration-1000 group-data-[seen]/seen:bg-[length:100%_100%]">compensation for any loss or damage caused to him thereby, which naturally arose in the usual course of things from such breach</span>…</blockquote>
      </figure>
    </Reveal>
  );
}

const DOCUMENTS = [
  { file: "Rental agreement", text: "The deposit of ₹60,000 shall be refunded within one month of vacating.", relation: "Supports", tone: "text-semantic-success border-semantic-success", fact: "The deposit was due within a month." },
  { file: "Landlord’s message", text: "Painting was always your responsibility.", relation: "Contradicts", tone: "text-semantic-danger border-semantic-danger", fact: "Painting was never agreed." },
];

export function EvidenceDemo() {
  return (
    <ul className="flex flex-col gap-8">
      {DOCUMENTS.map((d) => (
        <li key={d.file} className="grid gap-3 sm:grid-cols-[1fr_auto_1fr] sm:items-center">
          <div className="rounded-sm bg-surface-document px-4 py-3 text-text-on-document"><p className="text-[13px] font-medium">{d.file}</p><p className="mt-1 font-display text-[16px] leading-snug">{d.text}</p></div>
          <p className={`w-fit border-b pb-0.5 text-[14px] font-medium ${d.tone}`}>{d.relation}</p>
          <div><p className="text-[13px] text-text-muted">Your statement</p><p className="text-[16px] leading-snug">{d.fact}</p></div>
        </li>
      ))}
    </ul>
  );
}

const PASSAGES = ["Section 73: compensation for breach", "Section 74: penalty stated in a contract", "Section 70: benefit of a non-gratuitous act"];
const VIEWS = [
  { key: "words", label: "By words", order: [1, 0, 2], text: "Finds passages that contain the terms of the search. Good for exact names and section numbers." },
  { key: "meaning", label: "By meaning", order: [0, 2, 1], text: "Finds passages that say the same thing in different words, using an embedding model." },
  { key: "both", label: "Combined", order: [0, 1, 2], text: "Merges both lists and weighs the source. A high rank only means worth reading, never that the law applies." },
];

export function RetrievalDemo() {
  const [view, setView] = useState(2);
  const { order, text } = VIEWS[view];
  return (
    <div>
      <div role="group" aria-label="Search method" className="flex flex-wrap gap-2">
        {VIEWS.map((v, i) => <button key={v.key} type="button" aria-pressed={i === view} onClick={() => setView(i)} className={`rounded-full border px-3.5 py-1.5 text-sm transition-colors focus-visible-ring ${i === view ? "border-accent-brass text-accent-brass-light" : "border-border-default text-text-muted hover:text-text-primary"}`}>{v.label}</button>)}
      </div>
      <p className="mt-5 text-[14px] text-text-muted">Search: compensation when a deposit is not returned</p>
      <ol className="relative mt-3 h-[9.75rem]">
        {PASSAGES.map((passage, i) => (
          <li key={passage} className="absolute inset-x-0 flex h-12 items-center gap-4 border-t border-border-subtle transition-transform duration-500 ease-out" style={{ transform: `translateY(${order.indexOf(i) * 3.25}rem)` }}>
            <span className="font-mono text-sm text-accent-brass">{order.indexOf(i) + 1}</span><span className="text-[15px] leading-tight">{passage}</span>
          </li>
        ))}
      </ol>
      <p className="mt-3 text-[15px] leading-relaxed text-text-secondary" aria-live="polite">{text}</p>
    </div>
  );
}
