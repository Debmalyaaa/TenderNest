"use client";

import { useEffect, useState } from "react";
import { motion } from "motion/react";
import { FileText } from "lucide-react";

import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, getSource } from "@/lib/api";
import type { SourceDetail } from "@/lib/types";

interface SourcePreviewDialogProps {
  refId: string | null; // null means closed
  snippet: string;
  score: number | null;
  onClose: () => void;
}

// Wraps the matched part of the text in <mark>. If the snippet is not found, shows plain text.
function HighlightedText({ text, snippet }: { text: string; snippet: string }) {
  const matchStart = snippet === "" ? -1 : text.indexOf(snippet);
  if (matchStart === -1) {
    return <p className="whitespace-pre-wrap text-[15px] leading-relaxed">{text}</p>;
  }
  const before = text.slice(0, matchStart);
  const matched = text.slice(matchStart, matchStart + snippet.length);
  const after = text.slice(matchStart + snippet.length);
  return (
    <p className="whitespace-pre-wrap text-[15px] leading-relaxed">
      {before}
      <mark className="rounded-sm bg-amber-200/70 px-0.5 text-inherit dark:bg-amber-400/25">{matched}</mark>
      {after}
    </p>
  );
}

function getFriendlyError(error: unknown): string {
  if (error instanceof ApiError && error.status === 503) {
    return "The answer library isn't available right now. Please ask your administrator to check the AI settings.";
  }
  if (error instanceof ApiError && error.status === 404) {
    return "This source could not be found in the knowledge base.";
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Could not load the source.";
}

// A centred card that shows where an answer came from. The Dialog handles Esc, outside clicks and focus.
export function SourcePreviewDialog({ refId, snippet, score, onClose }: SourcePreviewDialogProps) {
  const [source, setSource] = useState<SourceDetail | null>(null);
  const [errorMessage, setErrorMessage] = useState("");
  const [loadedRefId, setLoadedRefId] = useState<string | null>(null);

  useEffect(() => {
    if (refId === null) {
      return;
    }
    let cancelled = false;
    getSource(refId)
      .then((loadedSource) => {
        if (cancelled) return;
        setSource(loadedSource);
        setErrorMessage("");
        setLoadedRefId(refId);
      })
      .catch((error) => {
        if (cancelled) return;
        setSource(null);
        setErrorMessage(getFriendlyError(error));
        setLoadedRefId(refId);
      });
    return () => {
      cancelled = true;
    };
  }, [refId]);

  // Still waiting for the answer of the current refId.
  const isLoading = refId !== null && loadedRefId !== refId;
  const showSource = !isLoading && source !== null && errorMessage === "";
  const scorePercent = score === null ? null : Math.round(score * 100);

  return (
    <Dialog open={refId !== null} onOpenChange={(isOpen) => (isOpen ? null : onClose())}>
      <DialogContent className="gap-0 overflow-hidden p-0 sm:max-w-2xl">
        <DialogHeader className="gap-3 border-b px-6 pt-6 pb-5">
          <p className="flex items-center gap-1.5 font-mono text-xs text-muted-foreground">
            <FileText className="size-3.5" />
            Source
          </p>
          <DialogTitle className="pr-8 text-xl leading-snug font-medium tracking-[-0.02em]">
            {showSource ? source.title : "Where this answer came from"}
          </DialogTitle>
          <DialogDescription>
            {showSource ? `Section ${source.section}${source.client ? ` · ${source.client}` : ""}` : "Loading the source…"}
          </DialogDescription>

          {scorePercent !== null ? (
            <div className="flex items-center gap-3">
              <div
                role="meter"
                aria-label="Match with the question"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={scorePercent}
                className="h-1.5 w-32 overflow-hidden rounded-full bg-muted"
              >
                <motion.div
                  className="h-full rounded-full bg-primary"
                  initial={{ width: 0 }}
                  animate={{ width: `${scorePercent}%` }}
                  transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1], delay: 0.1 }}
                />
              </div>
              <span className="text-xs font-medium tabular-nums">{scorePercent}% match</span>
            </div>
          ) : null}
        </DialogHeader>

        <div className="max-h-[60vh] space-y-6 overflow-y-auto px-6 py-5">
          {isLoading ? (
            <div className="space-y-3">
              <Skeleton className="h-4 w-3/4" />
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-5/6" />
            </div>
          ) : null}

          {!isLoading && errorMessage !== "" ? (
            <p className="rounded-[10px] border border-amber-500/20 bg-amber-500/[0.08] p-3 text-sm text-amber-900 dark:border-amber-400/20 dark:bg-amber-400/10 dark:text-amber-200">
              {errorMessage}
            </p>
          ) : null}

          {showSource ? <HighlightedText text={source.text} snippet={snippet} /> : null}

          {showSource && source.context.length > 0 ? (
            <section className="space-y-3">
              <h3 className="text-xs font-medium text-muted-foreground">
                Nearby in this document
              </h3>
              {source.context.map((item) => (
                <div key={item.section} className="space-y-1 rounded-[10px] bg-muted/60 p-3">
                  <p className="text-xs font-medium">Section {item.section}</p>
                  <p className="text-sm whitespace-pre-wrap text-muted-foreground">{item.text}</p>
                </div>
              ))}
            </section>
          ) : null}
        </div>
      </DialogContent>
    </Dialog>
  );
}
