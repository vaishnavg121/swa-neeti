"use client";

import Link from "next/link";
import { GearSix } from "@phosphor-icons/react";

export function AccountMenu({ compact = false, onNavigate }: { compact?: boolean; onNavigate?: () => void }) {
  return (
    <Link href="/settings" onClick={onNavigate} aria-label={compact ? "Settings" : undefined} title="Settings"
      className={compact ? "icon-btn" : "flex items-center gap-2.5 rounded-base px-3 py-2 text-sm text-text-secondary transition-colors hover:bg-shell-secondary-alt hover:text-text-primary focus-visible-ring"}>
      <GearSix size={18} aria-hidden /> {!compact && "Settings"}
    </Link>
  );
}
