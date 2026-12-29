"use client";

import Link from "next/link";
import { motion } from "motion/react";
import { ArrowRight } from "lucide-react";

import { UploadRfpDialog } from "@/components/dashboard/UploadRfpDialog";
import { DitherScene } from "@/components/landing/DitherScene";
import { ProductPreview } from "@/components/landing/ProductPreview";
import { EASE_SMOOTH } from "@/lib/motion";

export function Hero() {
  return (
    <section className="pt-6 sm:pt-8">
      <div className="grid gap-8 lg:grid-cols-[1.4fr_1fr] lg:items-end">
        <h1 className="text-[2.75rem] leading-[1.02] font-medium tracking-[-0.035em] sm:text-6xl">
          Answer the next RFP with answers you&apos;ve already approved
        </h1>
        <div className="space-y-6 lg:pb-2">
          <p className="text-lg leading-relaxed text-muted-foreground">
            TenderNest reads the RFP, reuses your approved answers, drafts the near misses from your own documents, and
            holds pricing, legal and security for a person to sign off
          </p>
          <div className="flex flex-wrap items-center gap-5">
            <UploadRfpDialog />
            <a href="/workspace.html" className="text-sm font-medium underline underline-offset-4">
              Work without an API key
            </a>
            <Link
              href="/knowledge-base"
              className="inline-flex items-center gap-1.5 rounded-md text-sm font-medium transition-colors duration-200 hover:text-primary focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
            >
              Build the answer library
              <ArrowRight className="size-4" />
            </Link>
          </div>
        </div>
      </div>

      <motion.div
        initial={{ opacity: 0, y: 14 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, ease: EASE_SMOOTH, delay: 0.08 }}
        className="mt-8"
      >
        {/* The product rises from the bottom edge of the dithered scene. */}
        <DitherScene>
          <div className="px-4 pt-8 sm:px-10 sm:pt-10">
            <ProductPreview />
          </div>
        </DitherScene>
      </motion.div>
    </section>
  );
}
