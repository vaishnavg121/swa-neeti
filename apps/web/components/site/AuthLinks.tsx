"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { signInEnabled } from "@/lib/supabase/config";

/** Reads only whether a session cookie exists, so public pages do not load the sign-in library. */
export function AuthLinks() {
  const [hasSession, setHasSession] = useState(!signInEnabled);
  useEffect(() => { if (signInEnabled) setHasSession(/(^|; )sb-[^=]+-auth-token(\.\d+)?=/.test(document.cookie)); }, []);
  return (
    <>
      {hasSession ? <Link href="/cases" className="btn-quiet">My cases</Link> : <Link href="/sign-in" className="btn-quiet">Sign in</Link>}
      <Link href="/cases/new" className="btn-primary">Get started</Link>
    </>
  );
}
