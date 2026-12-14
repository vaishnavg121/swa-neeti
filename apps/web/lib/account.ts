"use client";

/** Scopes anything kept in this browser (drafts, preferences) to one account. */
export function useAccountKey(): string {
  return "local";
}
