import { createBrowserClient } from "@supabase/ssr";
import { SUPABASE_KEY, SUPABASE_URL } from "./config";

/** One shared client; the library returns the same instance on every call in a browser. */
export const createClient = () => createBrowserClient(SUPABASE_URL, SUPABASE_KEY);
