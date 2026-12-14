"use client";

import Link from "next/link";
import { GearSix, SignOut } from "@phosphor-icons/react";
import { Avatar } from "@/components/account/Avatar";
import { useAccount } from "@/lib/account";
import { signInEnabled } from "@/lib/supabase/config";

/** The signed-in person, with settings and sign out. Without accounts, only settings. */
export function AccountMenu({ compact = false, onNavigate }: { compact?: boolean; onNavigate?: () => void }) {
  const { account, signOut } = useAccount();
  const row = "flex min-w-0 flex-1 items-center gap-2.5 rounded-base px-3 py-2 text-sm text-text-secondary transition-colors hover:bg-shell-secondary-alt hover:text-text-primary focus-visible-ring";
  const icon = signInEnabled ? <Avatar account={account} size={compact ? 26 : 28} /> : <GearSix size={18} aria-hidden />;
  return (
    <div className={compact ? "flex flex-col items-center gap-1" : "flex items-center gap-1"}>
      <Link href="/settings" onClick={onNavigate} aria-label={compact || signInEnabled ? "Settings" : undefined} title="Settings" className={compact ? "icon-btn" : row}>
        {icon} {!compact && <span className="truncate">{signInEnabled ? account?.display_name || account?.email || "Your account" : "Settings"}</span>}
      </Link>
      {signInEnabled && <button type="button" className="icon-btn shrink-0" aria-label="Sign out" title="Sign out" onClick={() => void signOut()}><SignOut size={18} aria-hidden /></button>}
    </div>
  );
}
