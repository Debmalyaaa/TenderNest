"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { motion } from "motion/react";
import { Library } from "lucide-react";
import { toast } from "sonner";

import { KbDocumentRow } from "@/components/knowledge-base/KbDocumentRow";
import { UploadKbDocumentDialog } from "@/components/knowledge-base/UploadKbDocumentDialog";
import { Skeleton } from "@/components/ui/skeleton";
import { getKnowledgeBaseStats, listKbDocuments } from "@/lib/api";
import { EASE_SMOOTH } from "@/lib/motion";
import type { KbDocument, KnowledgeBaseStats } from "@/lib/types";

const POLL_INTERVAL_MS = 3000;

// Shown once, when the last document being read finishes.
function announceFinished(documents: KbDocument[], stats: KnowledgeBaseStats) {
  const failedCount = documents.filter((document) => document.status === "failed").length;
  const entryCount = stats.past_bid + stats.company_doc;
  if (failedCount === 0) {
    const title =
      documents.length === 1 ? "Your document is in the answer library" : `All ${documents.length} documents are in the answer library`;
    toast.success(title, {
      description: `${entryCount} entries are ready to use in your RFPs.`,
      duration: 8000,
    });
  } else {
    toast.warning(`${failedCount} of ${documents.length} documents couldn't be read`, {
      description: "The others are in the answer library. Check the failed ones below and upload them again.",
      duration: 8000,
    });
  }
}

export function KnowledgeBaseView() {
  const [documents, setDocuments] = useState<KbDocument[] | null>(null);
  const [stats, setStats] = useState<KnowledgeBaseStats | null>(null);
  const [errorMessage, setErrorMessage] = useState("");
  // Whether the last load still had documents being read, so we notice the moment they all finish.
  const wasProcessing = useRef(false);

  const loadAll = useCallback(async () => {
    try {
      const [loadedDocuments, loadedStats] = await Promise.all([listKbDocuments(), getKnowledgeBaseStats()]);
      const isProcessing = loadedDocuments.some((document) => document.status === "processing");
      if (wasProcessing.current && !isProcessing) {
        announceFinished(loadedDocuments, loadedStats);
      }
      wasProcessing.current = isProcessing;
      setDocuments(loadedDocuments);
      setStats(loadedStats);
      setErrorMessage("");
    } catch (error) {
      if (error instanceof Error) {
        setErrorMessage(error.message);
      }
    }
  }, []);

  // Load when the page opens, and keep refreshing while any document is still being read.
  const anyProcessing = documents !== null && documents.some((document) => document.status === "processing");
  useEffect(() => {
    // setTimeout 0: load right away, but outside the effect body (React prefers that).
    const firstLoadTimer = setTimeout(loadAll, 0);
    let pollTimer: ReturnType<typeof setInterval> | null = null;
    if (anyProcessing) {
      pollTimer = setInterval(loadAll, POLL_INTERVAL_MS);
    }
    return () => {
      clearTimeout(firstLoadTimer);
      if (pollTimer !== null) {
        clearInterval(pollTimer);
      }
    };
  }, [anyProcessing, loadAll]);

  let summaryLine = "";
  if (documents !== null && stats !== null) {
    const documentCount = documents.filter((document) => document.status === "ready").length;
    const entryCount = stats.past_bid + stats.company_doc;
    summaryLine = `${entryCount} entries from ${documentCount} documents · ${stats.approved_in_app} learned from your RFPs`;
  }

  return (
    <>
      <section className="mt-8 mb-10 flex flex-wrap items-end justify-between gap-6 border-b pb-8 sm:mt-12">
        <div className="space-y-2">
          <h1 className="text-5xl font-medium tracking-[-0.035em] sm:text-6xl">Knowledge base</h1>
          <p className="max-w-md text-muted-foreground tabular-nums">
            {summaryLine !== "" ? summaryLine : "The approved answers TenderNest reuses in your RFPs"}
          </p>
        </div>
        <UploadKbDocumentDialog onUploaded={loadAll} />
      </section>

      {errorMessage !== "" && documents === null ? (
        <p className="rounded-[14px] border border-destructive/20 bg-destructive/[0.08] p-4 text-sm text-destructive">{errorMessage}</p>
      ) : documents === null ? (
        <div className="space-y-3">
          <Skeleton className="h-20 rounded-[14px]" />
          <Skeleton className="h-20 rounded-[14px]" />
          <Skeleton className="h-20 rounded-[14px]" />
        </div>
      ) : documents.length === 0 ? (
        <div className="flex flex-col items-center gap-2 rounded-[14px] border border-dashed px-6 py-20 text-center">
          <span className="mb-1 flex size-10 items-center justify-center rounded-[10px] border bg-muted/50">
            <Library className="size-5 text-muted-foreground" strokeWidth={1.5} />
          </span>
          <p className="font-medium">Your answer library is empty</p>
          <p className="max-w-md text-sm text-muted-foreground">
            Upload your past bid responses and company documents (PDF or Word). TenderNest reads them and reuses their
            approved answers in new RFPs.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {documents.map((document, index) => (
            // Rows rise in one after another when the page opens.
            <motion.div
              key={document.id}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.48, ease: EASE_SMOOTH, delay: Math.min(index, 8) * 0.055 }}
            >
              <KbDocumentRow document={document} onChanged={loadAll} />
            </motion.div>
          ))}
        </div>
      )}
    </>
  );
}
