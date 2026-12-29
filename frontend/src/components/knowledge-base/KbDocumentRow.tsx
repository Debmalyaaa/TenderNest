"use client";

import { useState } from "react";
import { FileText, Loader2, Trash2 } from "lucide-react";
import { toast } from "sonner";

import { DocumentEntriesDialog } from "@/components/knowledge-base/DocumentEntriesDialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { deleteKbDocument } from "@/lib/api";
import { getKbDocTypeLabel } from "@/lib/labels";
import type { KbDocument } from "@/lib/types";

interface KbDocumentRowProps {
  document: KbDocument;
  onChanged: () => void;
}

// One uploaded document: what it is, how many entries it gave, and the buttons to view or delete it.
export function KbDocumentRow({ document, onChanged }: KbDocumentRowProps) {
  const [isEntriesOpen, setIsEntriesOpen] = useState(false);
  const [isDeleteOpen, setIsDeleteOpen] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  const isPastBid = document.doc_type === "past_bid";
  const displayName = document.title || document.file_name;

  async function handleDelete() {
    setIsDeleting(true);
    setErrorMessage("");
    try {
      await deleteKbDocument(document.id);
      toast.success(`${displayName} deleted`);
      setIsDeleteOpen(false);
      onChanged();
    } catch (error) {
      if (error instanceof Error) {
        setErrorMessage(error.message);
      }
    } finally {
      setIsDeleting(false);
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-x-6 gap-y-3 rounded-[14px] border bg-card p-4 shadow-card transition-colors hover:border-foreground/20 sm:px-5">
      <div className="min-w-0 flex-1 basis-64 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="truncate text-base font-medium tracking-[-0.01em]">{displayName}</h2>
          <Badge variant="secondary">{getKbDocTypeLabel(document.doc_type)}</Badge>
        </div>
        <p className="flex items-center gap-1.5 truncate font-mono text-xs text-muted-foreground">
          <FileText className="size-3.5 shrink-0" />
          <span className="truncate">
            {isPastBid ? `${document.client_name} · ` : ""}
            {document.file_name} · {document.doc_date}
          </span>
        </p>
        {document.status === "failed" ? (
          <p className="rounded-[8px] border border-destructive/20 bg-destructive/[0.08] p-2 text-xs text-destructive">
            {document.error_message || "Something went wrong while reading this document."}
          </p>
        ) : null}
      </div>

      <div className="flex items-center gap-3 text-sm">
        {document.status === "processing" ? (
          <Badge className="border-primary/20 bg-primary/[0.08] text-primary">
            <Loader2 className="animate-spin" />
            Processing…
          </Badge>
        ) : null}
        {document.status === "ready" ? (
          <>
            <Badge className="border-emerald-500/20 bg-emerald-500/[0.08] text-emerald-800 dark:border-emerald-400/20 dark:bg-emerald-400/[0.10] dark:text-emerald-300">
              <span aria-hidden className="size-1.5 rounded-full bg-emerald-500" />
              Ready
            </Badge>
            <span className="font-mono text-xs text-muted-foreground tabular-nums">{document.entry_count} entries</span>
          </>
        ) : null}
        {document.status === "failed" ? (
          <Badge className="border-destructive/20 bg-destructive/[0.08] text-destructive">
            <span aria-hidden className="size-1.5 rounded-full bg-destructive" />
            Failed
          </Badge>
        ) : null}
      </div>

      <div className="flex items-center gap-2">
        {/* Entries exist only for a finished document; the server refuses to delete one that is still being read. */}
        <Button variant="outline" size="sm" disabled={document.status !== "ready"} onClick={() => setIsEntriesOpen(true)}>
          View entries
        </Button>
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={`Delete ${displayName}`}
          disabled={document.status === "processing"}
          onClick={() => {
            setErrorMessage("");
            setIsDeleteOpen(true);
          }}
        >
          <Trash2 />
        </Button>
      </div>

      <DocumentEntriesDialog document={document} open={isEntriesOpen} onOpenChange={setIsEntriesOpen} />

      <Dialog open={isDeleteOpen} onOpenChange={setIsDeleteOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Delete {displayName}?</DialogTitle>
            <DialogDescription>
              This removes the document and the {document.entry_count} entries TenderNest read from it. RFPs already
              answered keep their answers. It can&apos;t be undone.
            </DialogDescription>
          </DialogHeader>
          {errorMessage !== "" ? (
            <p className="rounded-[8px] border border-destructive/20 bg-destructive/[0.08] p-2 text-sm text-destructive">{errorMessage}</p>
          ) : null}
          <DialogFooter>
            <Button variant="outline" onClick={() => setIsDeleteOpen(false)}>
              Cancel
            </Button>
            <Button variant="destructive" onClick={handleDelete} disabled={isDeleting}>
              {isDeleting ? <Loader2 className="animate-spin" /> : <Trash2 />}
              Delete
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
