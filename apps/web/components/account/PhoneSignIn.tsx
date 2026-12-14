"use client";

import { useEffect, useRef, useState } from "react";
import { createClient } from "@/lib/supabase/client";
import { COUNTRIES, toE164 } from "@/lib/phone";

const RESEND_SECONDS = 60;

function explain(error: { status?: number; code?: string }): string {
  if (error.status === 429) return "Too many attempts. Wait a minute, then try again.";
  if (error.code === "otp_expired") return "That code is wrong or has expired. Check it, or ask for a new one.";
  if (error.code === "sms_send_failed") return "The message could not be sent. Try again, or continue with Google.";
  return "That did not work. Please try again.";
}

/** Sign-in by text message. Shown only when the server says messages can really be delivered. */
export function PhoneSignIn({ next }: { next: string }) {
  const [country, setCountry] = useState("IN");
  const [number, setNumber] = useState("");
  const [phone, setPhone] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [wait, setWait] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const codeField = useRef<HTMLInputElement>(null);

  useEffect(() => { if (phone) codeField.current?.focus(); }, [phone]);
  useEffect(() => {
    if (!wait) return;
    const timer = setTimeout(() => setWait(wait - 1), 1000);
    return () => clearTimeout(timer);
  }, [wait]);

  const run = async (action: () => Promise<{ error: { status?: number; code?: string } | null }>, done: () => void) => {
    setBusy(true);
    setError(null);
    try {
      const result = await action();
      if (result.error) setError(explain(result.error));
      else done();
    } catch {
      setError("The sign-in service could not be reached. Check your connection and try again.");
    }
    setBusy(false);
  };
  const sendCode = (target: string) => run(() => createClient().auth.signInWithOtp({ phone: target }), () => { setPhone(target); setCode(""); setWait(RESEND_SECONDS); });

  const alert = error && <p id="phone-error" role="alert" className="mt-2 text-[14px] text-semantic-danger">{error}</p>;
  if (!phone) {
    return (
      <form noValidate onSubmit={(e) => {
        e.preventDefault();
        const target = toE164(country, number);
        if (target) void sendCode(target);
        else setError(`Enter a valid mobile number for ${COUNTRIES.find((c) => c.id === country)?.name}.`);
      }}>
        <label htmlFor="phone-number" className="text-[14px] text-text-secondary">Mobile number</label>
        <div className="mt-1.5 flex gap-2">
          <select aria-label="Country" value={country} onChange={(e) => setCountry(e.target.value)} className="field !w-28 shrink-0">
            {COUNTRIES.map((item) => <option key={item.id} value={item.id}>{item.id} +{item.code}</option>)}
          </select>
          <input id="phone-number" type="tel" inputMode="tel" autoComplete="tel-national" value={number} onChange={(e) => setNumber(e.target.value)} aria-invalid={!!error} aria-describedby={error ? "phone-error" : undefined} className="field" />
        </div>
        {alert}
        <button type="submit" disabled={busy || !number.trim()} className="btn-quiet mt-3 w-full justify-center">{busy ? "Sending…" : "Send a code"}</button>
        <p className="mt-2 text-[13px] text-text-muted">We send one text message with a code. Your operator may charge for it.</p>
      </form>
    );
  }
  return (
    <form noValidate onSubmit={(e) => {
      e.preventDefault();
      void run(() => createClient().auth.verifyOtp({ phone, token: code, type: "sms" }), () => window.location.assign(next));
    }}>
      <label htmlFor="phone-code" className="text-[14px] text-text-secondary">Code sent to {phone}</label>
      <input ref={codeField} id="phone-code" inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} aria-invalid={!!error} aria-describedby={error ? "phone-error" : undefined} className="field mt-1.5 tracking-[0.4em]" />
      {alert}
      <button type="submit" disabled={busy || code.length !== 6} className="btn-quiet mt-3 w-full justify-center">{busy ? "Checking…" : "Sign in"}</button>
      <div className="mt-3 flex justify-between gap-4">
        <button type="button" className="btn-text" onClick={() => { setPhone(null); setError(null); }}>Change number</button>
        <button type="button" className="btn-text" disabled={busy || wait > 0} onClick={() => void sendCode(phone)}>{wait ? `New code in ${wait}s` : "Send a new code"}</button>
      </div>
    </form>
  );
}
