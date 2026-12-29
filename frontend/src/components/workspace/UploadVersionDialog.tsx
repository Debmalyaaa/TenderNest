"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { FilePlus, Loader2 } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { uploadNewVersion } from "@/lib/api";
import { isProcessing } from "@/lib/labels";
import type { RfpDetail } from "@/lib/types";

export function UploadVersionDialog({ rfp }: { rfp: RfpDetail }) {
  const router = useRouter();
  const [isOpen, setIsOpen] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const files = event.target.files;
    if (files && files.length > 0) {
      setSelectedFile(files[0]);
    } else {
      setSelectedFile(null);
    }
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (selectedFile === null) {
      return;
    }
    setIsUploading(true);
    setErrorMessage("");
    try {
      const result = await uploadNewVersion(rfp.id, selectedFile);
      toast.success("New version uploaded. Unchanged questions keep their approved answers.");
      setIsOpen(false);
      router.push(`/rfps/${result.rfp_id}`);
    } catch (error) {
      if (error instanceof Error) {
        setErrorMessage(error.message);
      } else {
        setErrorMessage("Upload failed.");
      }
    } finally {
      setIsUploading(false);
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={setIsOpen}>
      <DialogTrigger
        render={<Button variant="ghost" disabled={isProcessing(rfp.status)} aria-label="Upload new version" />}
      >
        <FilePlus />
        <span className="hidden sm:inline">Upload new version</span>
      </DialogTrigger>
      <DialogContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <DialogHeader>
            <DialogTitle>Upload a new version</DialogTitle>
            <DialogDescription>
              Questions that did not change keep their approved answers. The rest are processed again.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-2">
            <Label htmlFor="version-file">Revised RFP file (PDF or Word)</Label>
            <Input id="version-file" type="file" accept=".pdf,.docx" onChange={handleFileChange} />
          </div>

          {errorMessage !== "" ? (
            <p className="rounded-[8px] border border-destructive/20 bg-destructive/[0.08] p-2 text-sm text-destructive">{errorMessage}</p>
          ) : null}

          <DialogFooter>
            <Button type="submit" disabled={selectedFile === null || isUploading}>
              {isUploading ? <Loader2 className="animate-spin" /> : null}
              {isUploading ? "Uploading…" : "Upload"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
