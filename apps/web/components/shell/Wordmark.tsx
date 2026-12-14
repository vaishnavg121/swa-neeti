import Link from "next/link";
import { BalanceScales } from "@/components/visuals/justice-vectors";

export function Wordmark({ href = "/", compact = false }: { href?: string; compact?: boolean }) {
  return (
    <Link href={href} aria-label="Swa.Neeti home" className="inline-flex items-center gap-2 rounded-sm focus-visible-ring">
      <BalanceScales className="h-6 w-6 shrink-0 text-accent-brass" aria-hidden />
      {!compact && <span className="font-display text-xl font-semibold tracking-tight text-text-primary">Swa.Neeti</span>}
    </Link>
  );
}
