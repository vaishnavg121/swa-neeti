import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { SUPABASE_KEY, SUPABASE_URL, safeNext, signInEnabled } from "@/lib/supabase/config";

/**
 * Keeps the session fresh and sends people without one to the sign-in page.
 * This is for a clear experience only: the API checks every request again.
 */
export async function middleware(request: NextRequest) {
  if (!signInEnabled) return NextResponse.next();
  let response = NextResponse.next({ request });
  const supabase = createServerClient(SUPABASE_URL, SUPABASE_KEY, {
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll(items, headers) {
        items.forEach(({ name, value }) => request.cookies.set(name, value));
        response = NextResponse.next({ request });
        items.forEach(({ name, value, options }) => response.cookies.set(name, value, options));
        Object.entries(headers ?? {}).forEach(([name, value]) => response.headers.set(name, value));
      },
    },
  });
  const { data } = await supabase.auth.getClaims();
  const signedIn = Boolean(data?.claims);
  const onSignIn = request.nextUrl.pathname === "/sign-in";
  if (signedIn === !onSignIn) return response;

  const target = request.nextUrl.clone();
  target.search = "";
  if (signedIn) target.pathname = safeNext(request.nextUrl.searchParams.get("next"));
  else {
    target.pathname = "/sign-in";
    target.searchParams.set("next", request.nextUrl.pathname);
  }
  const redirect = NextResponse.redirect(target);
  response.cookies.getAll().forEach((cookie) => redirect.cookies.set(cookie));
  redirect.headers.set("Cache-Control", "private, no-store");
  return redirect;
}

export const config = { matcher: ["/cases/:path*", "/settings/:path*", "/sign-in"] };
