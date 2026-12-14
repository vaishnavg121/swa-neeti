import { createServerClient } from "@supabase/ssr";
import { cookies } from "next/headers";
import { SUPABASE_KEY, SUPABASE_URL, safeNext, signInEnabled } from "@/lib/supabase/config";

/** Google sends people back here with a one-time code, which is exchanged for a session. */
export async function GET(request: Request) {
  const query = new URL(request.url).searchParams;
  // A path without a host keeps people on the address they used, whatever sits in front of the app.
  const go = (path: string) => new Response(null, { status: 303, headers: { Location: path, "Cache-Control": "private, no-store" } });
  const next = safeNext(query.get("next"));
  const failed = (reason: string) => go(`/sign-in?reason=${reason}&next=${encodeURIComponent(next)}`);
  if (!signInEnabled) return go("/cases");
  if (query.get("error")) return failed(query.get("error") === "access_denied" ? "cancelled" : "failed");
  const code = query.get("code");
  if (!code) return failed("failed");

  const store = await cookies();
  const supabase = createServerClient(SUPABASE_URL, SUPABASE_KEY, {
    cookies: { getAll: () => store.getAll(), setAll: (items) => items.forEach(({ name, value, options }) => store.set(name, value, options)) },
  });
  const { error } = await supabase.auth.exchangeCodeForSession(code);
  return error ? failed("expired") : go(next);
}
