"use client";

import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { getKbDocumentEntries } from "@/lib/api";
import { getCategoryLabel } from "@/lib/labels";
import type { KbDocument, KbEntry } from "@/lib/types";

interface DocumentEntriesDialogProps {
  document: KbDocument;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

// Everything TenderNest read out of one document, so the bid manager can check it.
export function DocumentEntriesDialog({ document, open, onOpenChange }: DocumentEntriesDialogProps) {
  const [entries, setEntries] = useState<KbEntry[] | null>(null);
  const [errorMessage, setErrorMessage] = useState("");

  // Load the entries each time the dialog opens, so they are never out of date.
  useEffect(() => {
    if (!open) {
      return;
    }
    let isCurrent = true;
    getKbDocumentEntries(document.id)
      .then((loadedEntries) => {
        if (isCurrent) {
          setEntries(loadedEntries);
          setErrorMessage("");
        }
      })
      .catch((error) => {
        if (isCurrent && error instanceof Error) {
          setErrorMessage(error.message);
        }
      });
    return () => {
      isCurrent = false;
      setEntries(null);
    };
  }, [open, document.id]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[85vh] grid-rows-[auto_minmax(0,1fr)] sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{document.title || document.file_name}</DialogTitle>
          <DialogDescription>
            What TenderNest read from this document. Answers are copied word for word.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-3 overflow-y-auto pr-1">
          {errorMessage !== "" ? (
            <p className="rounded-[8px] border border-destructive/20 bg-destructive/[0.08] p-2 text-sm text-destructive">{errorMessage}</p>
          ) : null}
          {entries === null && errorMessage === "" ? (
            <>
              <Skeleton className="h-24 rounded-[10px]" />
              <Skeleton className="h-24 rounded-[10px]" />
            </>
          ) : null}
          {entries?.map((entry) => (
            <div key={entry.ref_id} className="space-y-2 rounded-[10px] border p-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="secondary">{getCategoryLabel(entry.category)}</Badge>
                {entry.client_specific ? (
                  <Badge className="border-amber-500/20 bg-amber-500/[0.08] text-amber-800 dark:border-amber-400/20 dark:bg-amber-400/[0.10] dark:text-amber-300">
                    Client-specific
                  </Badge>
                ) : null}
              </div>
              <p className="text-sm font-medium">
                {entry.section !== "" && document.doc_type === "past_bid" ? `${entry.section} ` : ""}
                {entry.question}
              </p>
              <p className="text-sm whitespace-pre-line text-muted-foreground">{entry.answer}</p>
            </div>
          ))}
        </div>
      </DialogContent>
    </Dialog>
  );
}
