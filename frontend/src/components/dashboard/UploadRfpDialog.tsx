"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2, Upload } from "lucide-react";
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
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { uploadRfp } from "@/lib/api";
import { INDUSTRIES, capitalize } from "@/lib/labels";

const INDUSTRY_ITEMS = INDUSTRIES.map((name) => ({ value: name, label: capitalize(name) }));

export function UploadRfpDialog() {
  const router = useRouter();
  const [isOpen, setIsOpen] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [clientName, setClientName] = useState("");
  const [industry, setIndustry] = useState("banking");
  const [isUploading, setIsUploading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  const canSubmit = selectedFile !== null && clientName.trim() !== "" && !isUploading;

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
      const result = await uploadRfp(selectedFile, clientName.trim(), industry);
      toast.success("RFP uploaded. TenderNest is reading it now.");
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
      <DialogTrigger render={<Button />}>
        <Upload />
        Upload RFP
      </DialogTrigger>
      <DialogContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <DialogHeader>
            <DialogTitle>Upload an RFP</DialogTitle>
            <DialogDescription>TenderNest reads the file, finds the questions and drafts answers.</DialogDescription>
          </DialogHeader>

          <div className="space-y-2">
            <Label htmlFor="rfp-file">RFP file (PDF or Word)</Label>
            <Input id="rfp-file" type="file" accept=".pdf,.docx" onChange={handleFileChange} />
          </div>

          <div className="space-y-2">
            <Label htmlFor="client-name">Client name</Label>
            <Input
              id="client-name"
              value={clientName}
              placeholder="For example HSBC"
              onChange={(event) => setClientName(event.target.value)}
            />
          </div>

          <div className="space-y-2">
            <Label>Industry</Label>
            <Select items={INDUSTRY_ITEMS} value={industry} onValueChange={(value) => setIndustry(value ?? "other")}>
              <SelectTrigger className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {INDUSTRY_ITEMS.map((item) => (
                  <SelectItem key={item.value} value={item.value}>
                    {item.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {errorMessage !== "" ? (
            <p className="rounded-[8px] border border-destructive/20 bg-destructive/[0.08] p-2 text-sm text-destructive">{errorMessage}</p>
          ) : null}

          <DialogFooter>
            <Button type="submit" disabled={!canSubmit}>
              {isUploading ? <Loader2 className="animate-spin" /> : null}
              {isUploading ? "Uploading…" : "Upload"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
