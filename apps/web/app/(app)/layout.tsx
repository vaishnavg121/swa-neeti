import { AppShell } from "@/components/shell/AppShell";
import { CasesProvider } from "@/lib/cases-store";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return <CasesProvider><AppShell>{children}</AppShell></CasesProvider>;
}
