"use client";

import Link from "next/link";
import { motion } from "motion/react";

import { RfpCardMenu } from "@/components/dashboard/RfpCardMenu";
import { ClientMonogram } from "@/components/common/ClientMonogram";
import { CountsRow } from "@/components/common/CountsRow";
import { RfpStatusBadge } from "@/components/common/RfpStatusBadge";
import { Progress } from "@/components/ui/progress";
import { capitalize, getAnsweredCount } from "@/lib/labels";
import type { RfpSummary } from "@/lib/types";

export function RfpCard({ rfp, onChanged }: { rfp: RfpSummary; onChanged: () => void }) {
  const answeredCount = getAnsweredCount(rfp.counts);
  let progressPercent = 0;
  if (rfp.counts.total > 0) {
    progressPercent = Math.round((answeredCount / rfp.counts.total) * 100);
  }

  return (
    // Hover is a quiet surface change; a click gives a tiny press.
    <motion.div className="relative h-full" whileTap={{ scale: 0.99 }} transition={{ duration: 0.12 }}>
      <Link
        href={`/rfps/${rfp.id}`}
        className="group flex h-full flex-col gap-5 rounded-[14px] border bg-card p-5 shadow-card transition-colors duration-150 hover:border-foreground/20 hover:bg-accent/40 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
      >
        {/* pr-9 leaves room for the "..." menu, which sits outside the link so clicking it doesn't open the RFP. */}
        <div className="flex items-start gap-3 pr-9">
          <ClientMonogram clientName={rfp.client_name} />
          <div className="min-w-0 flex-1">
            <h2 className="truncate text-lg leading-tight font-medium tracking-[-0.01em]">{rfp.client_name}</h2>
            <p className="text-sm text-muted-foreground">
              {capitalize(rfp.client_industry || "other")} · v{rfp.version}
            </p>
          </div>
          <RfpStatusBadge status={rfp.status} />
        </div>

        <p className="truncate font-mono text-xs text-muted-foreground">{rfp.file_name}</p>

        <div className="mt-auto space-y-3">
          {rfp.status === "failed" ? (
            <p className="rounded-[8px] border border-destructive/20 bg-destructive/[0.08] p-2 text-xs text-destructive">
              {rfp.error_message || "Something went wrong while processing this file."}
            </p>
          ) : (
            <div className="space-y-1.5">
              <Progress value={progressPercent} aria-label="Questions answered" />
              <p className="flex justify-between text-xs text-muted-foreground">
                <span>
                  {answeredCount} of {rfp.counts.total} answered
                </span>
                <span className="tabular-nums">{progressPercent}%</span>
              </p>
            </div>
          )}
          <CountsRow counts={rfp.counts} />
        </div>
      </Link>
      <div className="absolute top-4 right-3">
        <RfpCardMenu rfp={rfp} onChanged={onChanged} />
      </div>
    </motion.div>
  );
}
