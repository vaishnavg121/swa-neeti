import { SiteFooter } from "@/components/site/SiteFooter";
import { SiteNav } from "@/components/site/SiteNav";

export default function SiteLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <a href="#content" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-base focus:bg-accent-brass focus:px-4 focus:py-2 focus:text-shell-bg">Skip to content</a>
      <SiteNav />
      <main id="content">{children}</main>
      <SiteFooter />
    </>
  );
}
