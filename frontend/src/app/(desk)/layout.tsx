import { SiteHeader } from "@/components/common/SiteHeader";

// Shared shell for the dashboard and knowledge base so the top bar stays steady across route changes.
export default function DeskLayout({ children }: { children: React.ReactNode }) {
  return (
    <main className="mx-auto w-full max-w-6xl px-6 pt-5 pb-16 sm:px-8">
      <SiteHeader />
      {children}
    </main>
  );
}
