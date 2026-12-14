"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { getSignInOptions } from "@/lib/api";
import type { SignInOptions } from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import { signInEnabled } from "@/lib/supabase/config";
import { PhoneSignIn } from "./PhoneSignIn";

const REASONS: Record<string, string> = {
  cancelled: "Sign-in was cancelled. Nothing was changed.",
  failed: "Google sign-in did not finish. Please try again.",
  expired: "That sign-in link was already used or has expired. Please try again.",
  session: "Your session has ended. Sign in again to continue where you left off.",
  deleted: "Your account and everything in it has been deleted.",
};

const GoogleMark = () => (
  <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden>
    <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
    <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
    <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
    <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
  </svg>
);

export function SignInPanel({ next, reason }: { next: string; reason?: string }) {
  const [options, setOptions] = useState<SignInOptions | null>(null);
  const [leaving, setLeaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (signInEnabled) getSignInOptions().then(setOptions, () => {}); // Google works without this answer
    // Coming back with the browser's Back button must not leave the button stuck.
    const restored = () => setLeaving(false);
    window.addEventListener("pageshow", restored);
    return () => window.removeEventListener("pageshow", restored);
  }, []);

  if (!signInEnabled) {
    return (
      <div className="mt-8">
        <p className="text-[15px] text-text-secondary">This copy of Swa.Neeti runs on one computer, for one person, without accounts.</p>
        <Link href="/cases" className="btn-primary mt-4">Open my cases</Link>
      </div>
    );
  }

  const google = async () => {
    setLeaving(true);
    setError(null);
    const redirectTo = `${window.location.origin}/auth/callback?next=${encodeURIComponent(next)}`;
    const { error: problem } = await createClient().auth.signInWithOAuth({ provider: "google", options: { redirectTo, queryParams: { prompt: "select_account" } } });
    if (problem) {
      setError("Google sign-in could not be opened. Please try again.");
      setLeaving(false);
    }
  };

  const notice = reason && Object.hasOwn(REASONS, reason) ? REASONS[reason] : null;
  return (
    <div className="mt-8">
      {notice && !error && <p role="status" className="mb-5 border-l-2 border-accent-brass pl-4 text-[15px] text-text-secondary">{notice}</p>}
      {error && <p role="alert" className="mb-5 border-l-2 border-semantic-danger pl-4 text-[15px] text-semantic-danger">{error}</p>}
      <button type="button" onClick={() => void google()} disabled={leaving}
        className="flex h-12 w-full items-center justify-center gap-3 rounded-base bg-white text-[16px] font-medium text-[#1F1F1F] transition-colors hover:bg-[#F1F1F1] disabled:opacity-70 focus-visible-ring">
        <GoogleMark /> {leaving ? "Opening Google…" : "Continue with Google"}
      </button>
      {options?.invite_only && <p className="mt-3 text-[14px] text-text-muted">This is a limited preview. Only invited Google accounts can open cases.</p>}
      {options?.phone && (
        <>
          <div className="my-6 flex items-center gap-4 text-[13px] text-text-muted"><span className="h-px flex-1 bg-border-subtle" />or<span className="h-px flex-1 bg-border-subtle" /></div>
          <PhoneSignIn next={next} />
        </>
      )}
      <p className="mt-6 text-[14px] leading-relaxed text-text-muted">
        By continuing you accept the <Link href="/terms" className="underline underline-offset-4 hover:text-text-primary">terms of use</Link>. The <Link href="/privacy" className="underline underline-offset-4 hover:text-text-primary">privacy page</Link> says what is stored and who processes it. We receive your name, email address and photo from Google, nothing else.
      </p>
    </div>
  );
}
