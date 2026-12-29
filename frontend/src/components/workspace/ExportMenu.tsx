"use client";

import { useState } from "react";
import { ChevronDown, Download, Loader2 } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { buildExportUrl, checkExport } from "@/lib/api";
import type { ExportFormat, ExportIssue, RfpDetail } from "@/lib/types";

interface ExportMenuProps {
  rfp: RfpDetail;
  // Called with a question id when the user clicks "Go to question" in the dialog.
  onGoToQuestion: (questionId: number) => void;
}

export function ExportMenu({ rfp, onGoToQuestion }: ExportMenuProps) {
  const [isChecking, setIsChecking] = useState(false);
  const [issues, setIssues] = useState<ExportIssue[]>([]);
  const [isDialogOpen, setIsDialogOpen] = useState(false);

  // Ask the server first. Only a "ready" answer starts the download.
  async function startExport(format: ExportFormat) {
    setIsChecking(true);
    try {
      const result = await checkExport(rfp.id);
      if (!result.ready) {
        setIssues(result.issues);
        setIsDialogOpen(true);
        return;
      }
      // A temporary link click downloads the file without leaving the page.
      const link = document.createElement("a");
      link.href = buildExportUrl(rfp.id, format);
      link.click();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Something went wrong. Please try again.");
    } finally {
      setIsChecking(false);
    }
  }

  function goToQuestion(questionId: number) {
    setIsDialogOpen(false);
    onGoToQuestion(questionId);
  }

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger render={<Button variant="outline" disabled={isChecking} />}>
          {isChecking ? <Loader2 className="animate-spin" /> : <Download />}
          Export
          <ChevronDown />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuItem onClick={() => startExport("docx")}>Word (.docx)</DropdownMenuItem>
          <DropdownMenuItem onClick={() => startExport("xlsx")}>Excel (.xlsx)</DropdownMenuItem>
          <DropdownMenuItem onClick={() => startExport("both")}>Both (zip)</DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      <Dialog open={isDialogOpen} onOpenChange={setIsDialogOpen}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>A few things to fix before exporting</DialogTitle>
            <DialogDescription>Once these are done, try exporting again.</DialogDescription>
          </DialogHeader>
          <div className="max-h-[60vh] space-y-3 overflow-y-auto">
            {issues.map((issue, index) => (
              <div key={`${issue.question_id}-${index}`} className="space-y-1.5 rounded-[10px] border bg-muted/40 p-3">
                {issue.question_label !== "" ? (
                  <div>
                    <p className="font-mono text-xs font-medium">{issue.question_label}</p>
                    <p className="text-xs text-muted-foreground">{issue.question_text}</p>
                  </div>
                ) : null}
                <p className="text-amber-700 dark:text-amber-300">{issue.problem}</p>
                <p className="text-muted-foreground">{issue.how_to_fix}</p>
                {issue.question_id !== null ? (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => goToQuestion(issue.question_id as number)}
                  >
                    Go to question
                  </Button>
                ) : null}
              </div>
            ))}
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}
