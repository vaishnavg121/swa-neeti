import { AppShell } from "@/components/shell/AppShell";
import { AccountProvider } from "@/lib/account";
import { ModelProvider } from "@/lib/model-choice";
import { CasesProvider } from "@/lib/cases-store";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return <AccountProvider><CasesProvider><ModelProvider><AppShell>{children}</AppShell></ModelProvider></CasesProvider></AccountProvider>;
}
