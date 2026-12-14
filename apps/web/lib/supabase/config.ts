/** Sign-in is on when the web app knows its Supabase project. Both values are public by design. */
export const SUPABASE_URL = process.env.NEXT_PUBLIC_SUPABASE_URL?.trim() ?? "";
export const SUPABASE_KEY = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY?.trim() ?? "";
export const signInEnabled = Boolean(SUPABASE_URL && SUPABASE_KEY);

/** Only pages of the signed-in app are accepted as a destination after sign-in. */
export function safeNext(value: string | null | undefined): string {
  return value && /^\/(cases|settings)(\/[\w-]+)*$/.test(value) ? value : "/cases";
}
