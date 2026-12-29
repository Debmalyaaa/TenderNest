"use client";

import { useCallback, useEffect, useState } from "react";
import { motion } from "motion/react";

import { RfpCard } from "@/components/dashboard/RfpCard";
import { Skeleton } from "@/components/ui/skeleton";
import { listRfps } from "@/lib/api";
import { isProcessing } from "@/lib/labels";
import { EASE_SMOOTH } from "@/lib/motion";
import type { RfpSummary } from "@/lib/types";

const POLL_INTERVAL_MS = 3000;

export function RfpGrid() {
  const [rfps, setRfps] = useState<RfpSummary[] | null>(null);
  const [errorMessage, setErrorMessage] = useState("");

  const loadRfps = useCallback(async () => {
    try {
      const loadedRfps = await listRfps();
      setRfps(loadedRfps);
      setErrorMessage("");
    } catch (error) {
      if (error instanceof Error) {
        setErrorMessage(error.message);
      }
    }
  }, []);

  // Load when the page opens, and keep refreshing while any RFP is still being processed.
  const anyProcessing = rfps !== null && rfps.some((rfp) => isProcessing(rfp.status));
  useEffect(() => {
    // setTimeout 0: load right away, but outside the effect body (React prefers that).
    const firstLoadTimer = setTimeout(loadRfps, 0);
    let pollTimer: ReturnType<typeof setInterval> | null = null;
    if (anyProcessing) {
      pollTimer = setInterval(loadRfps, POLL_INTERVAL_MS);
    }
    return () => {
      clearTimeout(firstLoadTimer);
      if (pollTimer !== null) {
        clearInterval(pollTimer);
      }
    };
  }, [anyProcessing, loadRfps]);

  if (errorMessage !== "" && rfps === null) {
    return (
      <p className="rounded-[14px] border border-destructive/20 bg-destructive/[0.08] p-4 text-sm text-destructive">
        {errorMessage}
      </p>
    );
  }

  if (rfps === null) {
    return (
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Skeleton className="h-56 rounded-[14px]" />
        <Skeleton className="h-56 rounded-[14px]" />
        <Skeleton className="h-56 rounded-[14px]" />
      </div>
    );
  }

  if (rfps.length === 0) {
    return (
      <div className="flex flex-col items-center gap-1 rounded-[14px] border border-dashed py-16 text-center">
        <p className="font-medium">No RFPs yet</p>
        <p className="text-sm text-muted-foreground">Upload a PDF or Word RFP and its questions show up here</p>
      </div>
    );
  }

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {rfps.map((rfp, index) => (
        // Cards rise in one after another when the page opens.
        <motion.div
          key={rfp.id}
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.48, ease: EASE_SMOOTH, delay: Math.min(index, 8) * 0.055 }}
        >
          <RfpCard rfp={rfp} onChanged={loadRfps} />
        </motion.div>
      ))}
    </div>
  );
}
