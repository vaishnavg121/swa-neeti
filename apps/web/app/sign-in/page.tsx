import type { Metadata } from "next";
import { SignInPanel } from "@/components/account/SignInPanel";
import { Wordmark } from "@/components/shell/Wordmark";
import { safeNext } from "@/lib/supabase/config";

export const metadata: Metadata = { title: "Sign in | Swa.Neeti", robots: { index: false } };

const KEPT = [
  ["Your cases", "Facts, questions, research and arguments, as you left them."],
  ["Your documents", "Stored privately. Nobody else who uses Swa.Neeti can open them."],
  ["Your choice", "Delete a document, a case or the whole account at any time."],
];

export default async function SignInPage({ searchParams }: { searchParams: Promise<{ next?: string | string[]; reason?: string | string[] }> }) {
  const query = await searchParams;
  const one = (value?: string | string[]) => (Array.isArray(value) ? value[0] : value);
  return (
    <div className="grid min-h-dvh lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <main className="flex flex-col px-5 py-6 sm:px-10">
        <Wordmark />
        <div className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center py-12">
          <h1 className="font-display text-4xl font-medium tracking-tight">Open your case file</h1>
          <p className="mt-3 text-[16px] leading-relaxed text-text-secondary">Sign in to start a case or continue one. A new account is created the first time.</p>
          <SignInPanel next={safeNext(one(query.next))} reason={one(query.reason)} />
        </div>
      </main>
      <aside className="hidden items-center border-l border-border-subtle bg-shell-secondary px-12 lg:flex xl:px-20">
        <dl className="w-full max-w-md rounded-sm bg-surface-document px-9 py-8 text-text-on-document shadow-level-2">
          {KEPT.map(([term, text], i) => (
            <div key={term} className={i ? "mt-5 border-t border-text-on-document/15 pt-5" : ""}>
              <dt className="font-display text-[21px] font-medium">{term}</dt>
              <dd className="mt-1 text-[15px] leading-relaxed text-text-on-document/80">{text}</dd>
            </div>
          ))}
        </dl>
      </aside>
    </div>
  );
}
