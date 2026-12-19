import { readStored, writeStored } from "@/lib/use-stored";
import type { Account, CaseSummary } from "@/lib/api";

// What this browser keeps so that the next visit shows something at once. Only these fields, by
// name: never a key, the text or summary of a case, or a document.
export type Person = Pick<Account, "display_name" | "email" | "avatar_url">;
type ListedFields = Pick<CaseSummary, "case_id" | "title" | "updated_at" | "pinned" | "archived">;
/** A case in a list. Its status and counts are unknown until the server has answered. */
export type ListedCase = ListedFields & Partial<CaseSummary>;

const MOST_CASES = 200;
const personKey = (account: string) => `${account}.saved.person`;
const casesKey = (account: string) => `${account}.saved.cases`;

let closed = false;

export const readPerson = (account: string) => readStored<Person | null>(personKey(account), null);
export function savePerson(account: string, { display_name, email, avatar_url }: Person) {
  if (!closed) writeStored(personKey(account), { display_name, email, avatar_url });
}

export function readCases(account: string): ListedCase[] | null {
  const saved = readStored<ListedCase[] | null>(casesKey(account), null);
  return Array.isArray(saved) ? saved : null;
}
export function saveCases(account: string, cases: ListedCase[]) {
  if (closed) return;
  writeStored(casesKey(account), cases.slice(0, MOST_CASES).map(({ case_id, title, updated_at, created_at, pinned, archived }) => (
    { case_id, title, updated_at: updated_at ?? created_at ?? null, pinned, archived })));
}

/** The session is over: remove what was saved for every account, and let no late answer write it again. */
export function closeSavedView() {
  closed = true;
  try {
    for (const key of Object.keys(window.localStorage)) if (/^swaneeti\..*\.saved\.(person|cases)$/.test(key)) window.localStorage.removeItem(key);
  } catch {
    // Nothing is saved when storage is disabled.
  }
}
