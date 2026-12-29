"use client";

import { useState } from "react";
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
import { uploadKbDocument } from "@/lib/api";
import { INDUSTRIES, capitalize } from "@/lib/labels";
import type { KbDocType } from "@/lib/types";

const DOC_TYPES = [
  { value: "past_bid", label: "Past bid response" },
  { value: "company_doc", label: "Company document" },
];

const INDUSTRY_ITEMS = INDUSTRIES.map((name) => ({ value: name, label: capitalize(name) }));

// Today as YYYY-MM-DD in the user's own time zone.
function getToday(): string {
  return new Date().toLocaleDateString("en-CA");
}

export function UploadKbDocumentDialog({ onUploaded }: { onUploaded: () => void }) {
  const [isOpen, setIsOpen] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [docType, setDocType] = useState<KbDocType>("past_bid");
  const [clientName, setClientName] = useState("");
  const [otherNames, setOtherNames] = useState("");
  const [industry, setIndustry] = useState("banking");
  const [title, setTitle] = useState("");
  const [docDate, setDocDate] = useState("");
  const [isUploading, setIsUploading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  const isPastBid = docType === "past_bid";
  const needsClientName = isPastBid && clientName.trim() === "";
  const canSubmit = selectedFile !== null && !needsClientName && docDate !== "" && !isUploading;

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
      // Only the fields of the chosen type are sent.
      const fields: Record<string, string> = { doc_type: docType, doc_date: docDate };
      if (isPastBid) {
        fields.client_name = clientName.trim();
        fields.client_aliases = otherNames;
        fields.client_industry = industry;
      } else {
        fields.title = title.trim();
      }
      await uploadKbDocument(selectedFile, fields);
      toast.success("Document uploaded. TenderNest is reading it now.");
      setIsOpen(false);
      setSelectedFile(null);
      setClientName("");
      setOtherNames("");
      setTitle("");
      onUploaded();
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

  function handleOpenChange(open: boolean) {
    // Read today's date here, in a click handler: reading it while the page renders breaks Next.js pre-building.
    if (open && docDate === "") {
      setDocDate(getToday());
    }
    setIsOpen(open);
  }

  return (
    <Dialog open={isOpen} onOpenChange={handleOpenChange}>
      <DialogTrigger render={<Button />}>
        <Upload />
        Upload document
      </DialogTrigger>
      <DialogContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <DialogHeader>
            <DialogTitle>Upload a document</DialogTitle>
            <DialogDescription>
              TenderNest reads the document and adds its approved answers to your library.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-2">
            <Label>What are you uploading?</Label>
            <Select items={DOC_TYPES} value={docType} onValueChange={(value) => setDocType((value ?? "past_bid") as KbDocType)}>
              <SelectTrigger className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {DOC_TYPES.map((type) => (
                  <SelectItem key={type.value} value={type.value}>
                    {type.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-2">
            <Label htmlFor="kb-file">File (PDF or Word)</Label>
            <Input id="kb-file" type="file" accept=".pdf,.docx" onChange={handleFileChange} />
          </div>

          {isPastBid ? (
            <>
              <div className="space-y-2">
                <Label htmlFor="kb-client-name">Client name</Label>
                <Input
                  id="kb-client-name"
                  value={clientName}
                  placeholder="For example ICICI Bank"
                  onChange={(event) => setClientName(event.target.value)}
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="kb-other-names">Other names for this client (optional)</Label>
                <Input
                  id="kb-other-names"
                  value={otherNames}
                  placeholder="e.g. ICICI"
                  onChange={(event) => setOtherNames(event.target.value)}
                />
                <p className="text-xs text-muted-foreground">
                  Separate several names with commas. TenderNest uses them to keep this client&apos;s name out of other
                  clients&apos; answers.
                </p>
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
            </>
          ) : (
            <div className="space-y-2">
              <Label htmlFor="kb-title">Title</Label>
              <Input
                id="kb-title"
                value={title}
                placeholder={selectedFile !== null ? selectedFile.name : "Defaults to the file name"}
                onChange={(event) => setTitle(event.target.value)}
              />
            </div>
          )}

          <div className="space-y-2">
            <Label htmlFor="kb-date">{isPastBid ? "Date of the bid" : "Date of the document"}</Label>
            <Input id="kb-date" type="date" value={docDate} onChange={(event) => setDocDate(event.target.value)} />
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
