"use client";

import { useState } from "react";
import { Loader2, MoreHorizontal, Pencil, Trash2 } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { deleteRfp, renameRfp } from "@/lib/api";
import { isProcessing } from "@/lib/labels";
import type { RfpSummary } from "@/lib/types";

interface RfpCardMenuProps {
  rfp: RfpSummary;
  onChanged: () => void;
}

// The "..." menu on a dashboard card: rename the client, or delete the RFP.
export function RfpCardMenu({ rfp, onChanged }: RfpCardMenuProps) {
  // Which dialog is open: none, rename or delete.
  const [openDialog, setOpenDialog] = useState<"none" | "rename" | "delete">("none");
  const [newName, setNewName] = useState(rfp.client_name);
  const [isSaving, setIsSaving] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  function openRename() {
    setNewName(rfp.client_name);
    setErrorMessage("");
    setOpenDialog("rename");
  }

  function openDelete() {
    setErrorMessage("");
    setOpenDialog("delete");
  }

  async function handleRename() {
    setIsSaving(true);
    setErrorMessage("");
    try {
      await renameRfp(rfp.id, newName);
      toast.success("RFP renamed");
      setOpenDialog("none");
      onChanged();
    } catch (error) {
      if (error instanceof Error) {
        setErrorMessage(error.message);
      }
    } finally {
      setIsSaving(false);
    }
  }

  async function handleDelete() {
    setIsSaving(true);
    setErrorMessage("");
    try {
      await deleteRfp(rfp.id);
      toast.success(`${rfp.client_name} RFP deleted`);
      setOpenDialog("none");
      onChanged();
    } catch (error) {
      if (error instanceof Error) {
        setErrorMessage(error.message);
      }
    } finally {
      setIsSaving(false);
    }
  }

  const errorBox =
    errorMessage !== "" ? (
      <p className="rounded-[8px] border border-destructive/20 bg-destructive/[0.08] p-2 text-sm text-destructive">{errorMessage}</p>
    ) : null;

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger
          render={<Button variant="ghost" size="icon-sm" aria-label={`More options for ${rfp.client_name}`} />}
        >
          <MoreHorizontal />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-36">
          {/* The server refuses both while the file is still being processed, so we disable them here too. */}
          <DropdownMenuItem onClick={openRename} disabled={isProcessing(rfp.status)}>
            <Pencil />
            Rename
          </DropdownMenuItem>
          <DropdownMenuItem variant="destructive" onClick={openDelete} disabled={isProcessing(rfp.status)}>
            <Trash2 />
            Delete
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      <Dialog open={openDialog === "rename"} onOpenChange={(open) => setOpenDialog(open ? "rename" : "none")}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Rename RFP</DialogTitle>
            <DialogDescription>Change the client name shown on this RFP.</DialogDescription>
          </DialogHeader>
          <form
            className="space-y-3"
            onSubmit={(event) => {
              event.preventDefault();
              handleRename();
            }}
          >
            <Input
              value={newName}
              onChange={(event) => setNewName(event.target.value)}
              aria-label="Client name"
              autoFocus
            />
            {errorBox}
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setOpenDialog("none")}>
                Cancel
              </Button>
              <Button type="submit" disabled={isSaving || newName.trim() === ""}>
                {isSaving ? <Loader2 className="animate-spin" /> : null}
                Save
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={openDialog === "delete"} onOpenChange={(open) => setOpenDialog(open ? "delete" : "none")}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Delete {rfp.client_name}&apos;s RFP?</DialogTitle>
            <DialogDescription>
              This removes the RFP, all its versions, questions, answers and chat. It can&apos;t be undone. Answers
              already added to the answer library stay there.
            </DialogDescription>
          </DialogHeader>
          {errorBox}
          <DialogFooter>
            <Button variant="outline" onClick={() => setOpenDialog("none")}>
              Cancel
            </Button>
            <Button variant="destructive" onClick={handleDelete} disabled={isSaving}>
              {isSaving ? <Loader2 className="animate-spin" /> : <Trash2 />}
              Delete
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
