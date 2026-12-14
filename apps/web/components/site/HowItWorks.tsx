"use client";

import { useEffect, useRef, useState } from "react";

const row = "border-l-2 pl-3 text-[15px] leading-snug";
const STEPS: { title: string; text: string; label: string; piece: React.ReactNode }[] = [
  { title: "Describe your case", text: "Write what happened in your own words. No forms and no legal terms.", label: "Your account",
    piece: <p className="font-display text-[17px] italic leading-relaxed text-text-secondary">“I lent my friend ₹2,00,000. He said he would repay it in six months. Now he says it was a gift.”</p> },
  { title: "Organise the facts", text: "Each statement is recorded as yours. Anything the other side contests is marked as disputed, not as true or false.", label: "Facts",
    piece: <ul className="flex flex-col gap-2"><li className={`${row} border-semantic-success`}>You lent ₹2,00,000 to your friend.</li><li className={`${row} border-semantic-success`}>He agreed to repay it in six months.</li><li className={`${row} border-semantic-danger`}>Disputed: he says it was a gift.</li></ul> },
  { title: "Identify the legal issues", text: "The facts are turned into the questions a court would care about.", label: "Issue", piece: <p className="text-[15px]">Was this a loan that must be repaid?</p> },
  { title: "Retrieve statutes and judgments", text: "Each issue is searched in a fixed library of Indian statutes and Supreme Court judgments, by words and by meaning.", label: "Law found",
    piece: <ul className="flex flex-col gap-1 text-[15px]"><li>Indian Contract Act, 1872, Section 73</li><li>Limitation Act, 1963, Section 3</li></ul> },
  { title: "Evaluate the requirements", text: "A requirement is kept only when a retrieved passage supports it. If nothing does, the gap is shown.", label: "Requirement",
    piece: <p className="text-[15px]">A claim brought after the limitation period is dismissed. <span className="text-text-muted">Supported by Section 3</span></p> },
  { title: "Argue both sides", text: "The strongest points for you and against you are set next to each other, with what each depends on.", label: "Both sides",
    piece: <div className="grid gap-3 sm:grid-cols-2"><p className={`${row} border-semantic-success`}>The messages mention a date for repayment.</p><p className={`${row} border-semantic-danger`}>There is no signed agreement.</p></div> },
  { title: "Read the assessment", text: "You get a short, careful summary. It says what is supported, what is not, and what could change it.", label: "Preliminary assessment",
    piece: <p className="font-display text-[17px] leading-relaxed">The messages may support a loan. Much depends on their exact words and on the date the money was sent.</p> },
  { title: "Keep refining it", text: "Ask questions, correct a fact or add a document. The case remembers, and the analysis is updated from the new record.", label: "Update",
    piece: <p className="text-[15px]"><span className="text-text-muted line-through">₹2,00,000</span> ₹2,10,000, corrected by you. The earlier figure stays in the history.</p> },
];

/** A case file that fills in as the reader reaches each step. */
export function HowItWorks() {
  const [active, setActive] = useState(0);
  const list = useRef<HTMLOListElement>(null);
  useEffect(() => {
    const items = Array.from(list.current?.children ?? []);
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) if (entry.isIntersecting) setActive(items.indexOf(entry.target));
    }, { rootMargin: "-45% 0px -45% 0px" });
    items.forEach((item) => observer.observe(item));
    return () => observer.disconnect();
  }, []);

  return (
    <div className="grid gap-x-16 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <ol ref={list} className="lg:py-[18vh]">
        {STEPS.map((step, i) => (
          <li key={step.title} className={`border-l-2 pb-10 pl-6 transition-colors duration-300 lg:min-h-[15rem] lg:pb-0 ${i <= active ? "lg:border-accent-brass" : "lg:border-border-subtle"} border-border-default`}>
            <h3 className={`font-display text-2xl font-medium transition-colors duration-300 ${i === active ? "" : "lg:text-text-muted"}`}><span className="mr-2 text-accent-brass">{i + 1}.</span>{step.title}</h3>
            <p className="mt-2 max-w-md text-[16px] leading-relaxed text-text-secondary">{step.text}</p>
            <div className="mt-4 lg:hidden"><Piece label={step.label}>{step.piece}</Piece></div>
          </li>
        ))}
      </ol>
      <div className="hidden lg:block" aria-hidden>
        <div className="sticky top-20 flex h-[calc(100dvh-6rem)] items-center">
          <div className="flex h-full max-h-[50rem] w-full flex-col overflow-hidden rounded-lg border border-border-default bg-shell-secondary">
            <div className="flex min-h-0 flex-1 flex-col justify-end overflow-hidden px-7 pb-3"><div className="mb-auto">
            {STEPS.map((step, i) => (
              <div key={step.title} className={`grid transition-[grid-template-rows,opacity] duration-500 ease-out ${i <= active ? "grid-rows-[1fr] opacity-100" : "grid-rows-[0fr] opacity-0"}`}><div className="overflow-hidden"><div className={`border-border-subtle py-3 ${i ? "border-t" : ""}`}><Piece label={step.label}>{step.piece}</Piece></div></div></div>
            ))}
            </div></div>
            <p className="border-t border-border-subtle px-7 py-3 text-[13px] text-text-muted">Invented example</p>
          </div>
        </div>
      </div>
    </div>
  );
}

function Piece({ label, children }: { label: string; children: React.ReactNode }) {
  return <div><p className="mb-1 text-[13px] text-accent-brass">{label}</p>{children}</div>;
}
