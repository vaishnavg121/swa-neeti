import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, CaretDown } from "@phosphor-icons/react/dist/ssr";
import { HeroBrief } from "@/components/site/HeroBrief";
import { HowItWorks } from "@/components/site/HowItWorks";
import { ConversationDemo, EvidenceDemo, RetrievalDemo, SourceDemo } from "@/components/site/Showcases";
import { REPOSITORY } from "@/components/site/nav";

export const metadata: Metadata = {
  title: "Swa.Neeti: understand your case, trace the reasoning",
  description: "Swa.Neeti turns a legal situation into structured, traceable research grounded in facts, evidence, Indian statutes and Supreme Court judgments.",
};

const HIDDEN = [
  ["Where a claim came from", "Every legal proposition links to the stored text of the statute or judgment behind it."],
  ["Whether a statement is fact or allegation", "What you say is recorded as your statement. What the other side contests is marked as disputed."],
  ["Whether a citation supports the conclusion", "A citation that was not in the retrieved material is removed before you see the result. For the rest, the passage is one click away, so you can judge it yourself."],
  ["Whether something important is missing", "Open questions are listed. “I don’t know” stays unknown and is never counted against you."],
  ["Whether there is a case against you", "Adverse points are shown beside the supporting ones, in the same size."],
];

const ENGINE = [
  ["Canonical case state", "A case is an append-only record of statements, answers and corrections. Each change makes a new revision, and an analysis knows which revision it read."],
  ["Proposition by proposition", "Facts, issues, requirements and arguments are separate items with typed links between them, so a conclusion can be followed back step by step."],
  ["Hybrid retrieval", "Exact references, keyword coverage and BGE-M3 embeddings are combined. Statute rankings are merged with reciprocal rank fusion, then reweighted by fixed rules."],
  ["Role-based model routing", "Extraction, analysis and drafting can go to different models, each with a schema its answer must satisfy."],
  ["Evidence is not law", "A document can support a fact and a statute can support a rule. The validator rejects a link that mixes the two."],
];

const FAQ = [
  ["What does Swa.Neeti do?", "It organises a dispute you describe into facts, open questions and legal issues, searches Indian statutes and judgments for each issue, and writes a preliminary assessment in which every legal point links to its source."],
  ["Which law does it cover?", "Indian central law only. The library holds the Constitution, the Indian Contract Act 1872, the Limitation Act 1963, the Consumer Protection Act 2019, the Information Technology Act 2000, the Bharatiya Nyaya Sanhita, the Bharatiya Nagarik Suraksha Sanhita and the Bharatiya Sakshya Adhiniyam, with a selection of 20 Supreme Court judgments. State laws, such as rent control Acts, and High Court decisions are not included."],
  ["Does it replace a lawyer?", "No. It can help you understand a situation and prepare for a conversation with a lawyer. It does not give legal advice, and you should not act on it alone, above all when a deadline may apply."],
  ["How does source grounding work?", "The model may cite only passages that the search returned. Each citation is checked against that list. If it is not there, the proposition is removed and the gap is reported to you."],
  ["Can I add my documents?", "Yes. You can attach PDF files with selectable text, plain text and Markdown. Passages are linked to your statements as supporting, contradicting or only mentioning them. Scanned images are not read."],
  ["What happens to what I write?", "Your cases are stored so that you can return to them, and text is sent to an AI model to be analysed. You can delete a case at any time. The privacy page has the details. Leave out names and numbers that the analysis does not need."],
  ["What are the current limits?", "The library is small, analysis can take a few minutes, and the models can misread a situation. When research is incomplete, the result says so."],
];

function Section({ id, title, intro, children }: { id?: string; title: string; intro?: string; children: React.ReactNode }) {
  return (
    <section id={id} className="border-t border-border-subtle">
      <div className="mx-auto max-w-6xl px-4 py-20 sm:px-6 lg:py-28">
        <h2 className="max-w-3xl text-balance font-display text-4xl font-medium leading-tight tracking-tight sm:text-5xl">{title}</h2>
        {intro && <p className="mt-4 max-w-2xl text-[18px] leading-relaxed text-text-secondary">{intro}</p>}
        <div className="mt-12">{children}</div>
      </div>
    </section>
  );
}

function Show({ title, text, flip, children }: { title: string; text: string; flip?: boolean; children: React.ReactNode }) {
  return (
    <div className="grid items-center gap-x-20 gap-y-8 py-14 first:pt-0 last:pb-0 lg:grid-cols-2">
      <div className={flip ? "lg:order-2" : ""}>
        <h3 className="font-display text-3xl font-medium leading-tight">{title}</h3>
        <p className="mt-3 max-w-md text-[17px] leading-relaxed text-text-secondary">{text}</p>
      </div>
      <div className="min-w-0">{children}</div>
    </div>
  );
}

export default function HomePage() {
  return (
    <>
      <section className="mx-auto grid max-w-6xl items-center gap-x-16 gap-y-14 px-4 pb-24 pt-14 sm:px-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] lg:pt-20">
        <div>
          <h1 className="font-display text-[2.6rem] font-medium leading-[1.06] tracking-tight sm:text-6xl lg:text-[2.6rem] xl:text-[3.2rem]"><span className="block">Understand your case.</span> <span className="block">Trace the reasoning.</span></h1>
          <p className="mt-6 max-w-lg text-[18px] leading-relaxed text-text-secondary">Swa.Neeti turns a legal situation into structured research, grounded in your facts, your evidence, Indian statutes and Supreme Court judgments.</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link href="/cases/new" className="btn-primary !px-5 !py-2.5 !text-[15px]">Start a case <ArrowRight size={16} aria-hidden /></Link>
            <Link href="#how" className="btn-quiet !px-5 !py-2.5 !text-[15px]">See how it works</Link>
          </div>
          <p className="mt-6 text-[14px] text-text-muted">Preliminary research support for Indian law. Not legal advice.</p>
        </div>
        <HeroBrief />
      </section>

      <Section id="about" title="A fluent answer can hide what matters most" intro="Ask a general chatbot a legal question and you get a confident paragraph. Swa.Neeti was built because that paragraph often leaves out the parts you would need to trust it.">
        <dl className="border-b border-border-subtle">
          <div className="hidden grid-cols-[2fr_3fr] gap-10 pb-3 text-[14px] text-text-muted md:grid"><span>What can stay hidden</span><span>What Swa.Neeti does about it</span></div>
          {HIDDEN.map(([problem, answer]) => (
            <div key={problem} className="grid gap-x-10 gap-y-1 border-t border-border-subtle py-5 md:grid-cols-[2fr_3fr]"><dt className="font-display text-xl leading-snug">{problem}</dt><dd className="text-[16px] leading-relaxed text-text-secondary">{answer}</dd></div>
          ))}
        </dl>
      </Section>

      <Section id="how" title="From your words to a traceable assessment"><HowItWorks /></Section>

      <Section title="Made to be questioned" intro="These examples use invented cases.">
        <div className="divide-y divide-border-subtle">
          <Show title="Keep talking to the same case" text="Ask, correct and explore in one conversation. Swa.Neeti knows the difference between a question, a new fact and a hypothetical."><ConversationDemo /></Show>
          <Show flip title="Open the source behind any claim" text="Select a citation to read the exact stored text, where it was used, and what it does not settle."><SourceDemo /></Show>
          <Show title="Check your documents against your account" text="A document can support a statement or contradict it. Both are shown. A document you only mention is never treated as proof."><EvidenceDemo /></Show>
          <Show flip title="See how the law was found" text="The searches, ranks and scores of every analysis are recorded. Open them when you want to know why a passage was chosen."><RetrievalDemo /></Show>
          <Show title="Leave and come back" text="Your cases, conversation, documents and corrections are saved. An analysis keeps running if you close the page.">
            <p className="border-l-2 border-accent-brass pl-5 font-display text-2xl leading-snug">A missing receipt found next week is one message away from an updated analysis.</p>
          </Show>
        </div>
      </Section>

      <Section id="technology" title="Models propose. Rules decide what is kept." intro="For technical readers: language models draft structured proposals, deterministic code checks them, and only the application writes to the case.">
        <ol className="grid gap-px overflow-hidden rounded-lg border border-border-default bg-border-default md:grid-cols-4" aria-label="Pipeline">
          {[["Your account", "Statements, answers, corrections and documents, stored as revisions"], ["Model proposal", "Facts, issues, requirements and arguments in a fixed schema"], ["Validation", "Unknown citations removed, links type-checked, gaps reported"], ["Saved result", "Tied to one case revision, with its searches and sources"]].map(([title, text], i) => (
            <li key={title} className={`px-5 py-6 ${i === 2 ? "bg-accent-brass text-shell-bg" : "bg-shell-secondary"}`}><p className="font-display text-xl font-medium">{title}</p><p className={`mt-2 text-[14px] leading-relaxed ${i === 2 ? "" : "text-text-secondary"}`}>{text}</p></li>
          ))}
        </ol>
        <dl className="mt-12 grid gap-x-14 gap-y-8 md:grid-cols-2">
          {ENGINE.map(([title, text]) => <div key={title}><dt className="text-[17px] font-medium">{title}</dt><dd className="mt-1 text-[16px] leading-relaxed text-text-secondary">{text}</dd></div>)}
          <div><dt className="text-[17px] font-medium">Open to inspection</dt><dd className="mt-1 text-[16px] leading-relaxed text-text-secondary">The code, the corpus pipeline and the tests are public. <a href={REPOSITORY} target="_blank" rel="noreferrer noopener" className="text-accent-brass underline-offset-4 hover:underline">Read the source on GitHub</a>.</dd></div>
        </dl>
      </Section>

      <Section id="questions" title="Questions">
        <div className="max-w-3xl border-b border-border-subtle">
          {FAQ.map(([question, answer]) => (
            <details key={question} className="group border-t border-border-subtle">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-6 py-5 text-[18px] focus-visible-ring [&::-webkit-details-marker]:hidden">{question}<CaretDown size={17} aria-hidden className="shrink-0 text-accent-brass transition-transform group-open:rotate-180" /></summary>
              <p className="max-w-prose pb-6 text-[16px] leading-relaxed text-text-secondary">{answer}</p>
            </details>
          ))}
        </div>
        <div className="mt-20 flex flex-wrap items-center justify-between gap-6">
          <p className="max-w-xl text-balance font-display text-3xl leading-tight">Start with what you know. The gaps are part of the answer.</p>
          <Link href="/cases/new" className="btn-primary !px-5 !py-2.5 !text-[15px]">Start a case <ArrowRight size={16} aria-hidden /></Link>
        </div>
      </Section>
    </>
  );
}
