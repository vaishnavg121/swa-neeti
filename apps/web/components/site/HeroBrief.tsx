"use client";

import { useState } from "react";
import { ArrowCounterClockwise } from "@phosphor-icons/react";

const LINES = [
  { text: ["I ", "paid ₹60,000 as a deposit", " under a written agreement. It was due back within a month of my leaving."], note: "Your statement" },
  { text: ["I left in January and got ₹27,000. ", "He says the rest went on repainting.", ""], note: "Disputed" },
  { text: ["We walked through the flat together, but ", "I never saw an inspection report.", ""], note: "Not known yet" },
];
const CHAIN = [
  { label: "Issue", text: "Was the landlord entitled to keep ₹33,000?" },
  { label: "Law", text: "Indian Contract Act, 1872, Section 73", detail: "Compensation for loss caused by breach of contract" },
  { label: "Preliminary assessment", text: "Your statements support a claim for the balance. The repainting charge stays open until the report is seen." },
];

/** The product's idea in one picture: a plain account, marked up and traced to the law. Plays once. */
export function HeroBrief() {
  const [run, setRun] = useState(0);
  return (
    <figure aria-label="Illustration with an invented case: each sentence of an account is marked as stated, disputed or unknown, then traced to an issue, a statute and an assessment.">
      <div key={run} aria-hidden>
        <div className="rounded-sm bg-surface-document px-5 py-6 text-text-on-document shadow-level-2 sm:px-8 sm:py-8 sm:pr-5">
          {LINES.map((line, i) => (
            <div key={line.note} className="grid items-start gap-x-4 py-2 sm:grid-cols-[minmax(0,1fr)_auto]">
              <p className="font-display text-[19px] leading-relaxed sm:text-[21px]">
                {line.text[0]}<span className="brief-mark" style={{ animationDelay: `${0.3 + i * 0.5}s` }}>{line.text[1]}</span>{line.text[2]}
              </p>
              <p className="brief-note mt-1 flex items-center gap-2 text-[13px] font-medium sm:mt-2 sm:w-32" style={{ animationDelay: `${0.6 + i * 0.5}s` }}>
                <span className="h-px w-5 bg-text-on-document/50" />{line.note}
              </p>
            </div>
          ))}
        </div>
        <ol className="ml-5 sm:ml-8">
          {CHAIN.map((item, i) => (
            <li key={item.label} className="relative pl-7 pt-5">
              <span className="brief-line absolute bottom-0 left-0 top-0 w-px origin-top bg-accent-brass" style={{ animationDelay: `${1.8 + i * 0.45}s`, bottom: i === CHAIN.length - 1 ? "auto" : 0, height: i === CHAIN.length - 1 ? "2.05rem" : undefined }} />
              <span className="brief-note absolute left-[-3.5px] top-[1.8rem] h-2 w-2 rounded-full bg-accent-brass" style={{ animationDelay: `${2 + i * 0.45}s` }} />
              <div className="brief-note" style={{ animationDelay: `${2 + i * 0.45}s` }}>
                <p className="text-[13px] text-accent-brass">{item.label}</p>
                <p className="text-[16px] leading-snug">{item.text}</p>
                {item.detail && <p className="text-[13px] text-text-muted">{item.detail}</p>}
              </div>
            </li>
          ))}
        </ol>
      </div>
      <figcaption className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-1 text-[13px] text-text-muted">
        Illustration with an invented case. No research is running.
        <button type="button" className="btn-text inline-flex items-center gap-1.5" onClick={() => setRun((v) => v + 1)}><ArrowCounterClockwise size={13} aria-hidden /> Play again</button>
      </figcaption>
    </figure>
  );
}
