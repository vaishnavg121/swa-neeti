import { AppShell } from "@/components/shell/AppShell";
import { AccountProvider } from "@/lib/account";
import { CasesProvider } from "@/lib/cases-store";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return <AccountProvider><CasesProvider><AppShell>{children}</AppShell></CasesProvider></AccountProvider>;
}
