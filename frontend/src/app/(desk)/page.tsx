import { CurrentRfpsButton } from "@/components/dashboard/CurrentRfpsButton";
import { Ledger } from "@/components/dashboard/Ledger";
import { LibraryEmptyNotice } from "@/components/dashboard/LibraryEmptyNotice";
import { RfpGrid } from "@/components/dashboard/RfpGrid";
import { Hero } from "@/components/landing/Hero";

export default function DashboardPage() {
  return (
    <>
      <Hero />

      <section id="your-rfps" className="mt-16 scroll-mt-8">
        <div className="mb-6 flex flex-wrap items-end justify-between gap-6 border-b pb-6">
          <h2 className="text-3xl font-medium tracking-[-0.025em]">
            Your RFPs
          </h2>
          <Ledger />
        </div>
        <LibraryEmptyNotice />
        <RfpGrid />
      </section>

      <CurrentRfpsButton />
    </>
  );
}
