import { createRoot } from "react-dom/client";
import { ThemeProvider } from "next-themes";
import { ArrowRight, Upload } from "lucide-react";
import { SiteHeader } from "@/components/common/SiteHeader";
import { DitherScene } from "@/components/landing/DitherScene";
import { ProductPreview } from "@/components/landing/ProductPreview";
import { Button } from "@/components/ui/button";

function Dashboard() {
  return <ThemeProvider attribute="class" storageKey="tendernest-theme">
    <SiteHeader />
    <section className="pt-6 sm:pt-8">
      <div className="grid gap-8 lg:grid-cols-[1.4fr_1fr] lg:items-end">
        <h1 className="text-[2.75rem] leading-[1.02] font-medium tracking-[-0.035em] sm:text-6xl">
          Answer the next RFP with answers you&apos;ve already approved
        </h1>
        <div className="space-y-6 lg:pb-2">
          <p className="text-lg leading-relaxed text-muted-foreground">
            Match RFP questions to approved answers by keyword. Check sources, review sensitive terms and export your responses in this browser.
          </p>
          <div className="flex flex-wrap items-center gap-5">
            <Button onClick={() => {
              document.getElementById("rfps").scrollIntoView();
              document.getElementById("questions-file").click();
            }}><Upload /> Upload RFP</Button>
            <a href="#knowledge-base" className="inline-flex items-center gap-1.5 rounded-md text-sm font-medium hover:text-primary">
              Build the answer library <ArrowRight className="size-4" />
            </a>
          </div>
        </div>
      </div>
      <div className="mt-8" aria-label="Example review screen">
        <DitherScene><div className="px-4 pt-8 sm:px-10 sm:pt-10"><ProductPreview /></div></DitherScene>
      </div>
    </section>
  </ThemeProvider>;
}
createRoot(document.getElementById("dashboard")).render(<Dashboard />);
