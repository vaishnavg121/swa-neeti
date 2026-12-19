import type { Person } from "@/lib/saved-view";

export function Avatar({ account, size = 28 }: { account: Person | null; size?: number }) {
  const style = { width: size, height: size };
  // eslint-disable-next-line @next/next/no-img-element -- a small remote photo that must not pass through an image service
  if (account?.avatar_url) return <img src={account.avatar_url} alt="" referrerPolicy="no-referrer" style={style} className="shrink-0 rounded-full" />;
  const letter = (account?.display_name || account?.email || "?").charAt(0).toUpperCase();
  return <span aria-hidden style={style} className="inline-flex shrink-0 items-center justify-center rounded-full bg-accent-brass text-sm font-semibold text-shell-bg">{letter}</span>;
}
