export function LegalPage({ title, updated, intro, sections }: { title: string; updated: string; intro: string; sections: [string, string | string[]][] }) {
  return (
    <article className="mx-auto max-w-3xl px-4 py-16 sm:px-6 lg:py-24">
      <h1 className="font-display text-4xl font-medium tracking-tight sm:text-5xl">{title}</h1>
      <p className="mt-3 text-[14px] text-text-muted">Last updated {updated}</p>
      <p className="mt-8 text-[18px] leading-relaxed text-text-secondary">{intro}</p>
      {sections.map(([heading, body]) => (
        <section key={heading} className="mt-10">
          <h2 className="font-display text-2xl font-medium">{heading}</h2>
          {(Array.isArray(body) ? body : [body]).map((text) => <p key={text} className="mt-3 text-[16px] leading-relaxed text-text-secondary">{text}</p>)}
        </section>
      ))}
    </article>
  );
}
