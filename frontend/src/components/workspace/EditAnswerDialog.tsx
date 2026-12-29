"use client";

import { useState } from "react";
import { Loader2, Pencil } from "lucide-react";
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
import { Textarea } from "@/components/ui/textarea";
import { reviewQuestion } from "@/lib/api";
import type { Question } from "@/lib/types";

interface EditAnswerDialogProps {
  question: Question;
  onSaved: () => void;
}

export function EditAnswerDialog({ question, onSaved }: EditAnswerDialogProps) {
  const currentText = question.current_answer ? question.current_answer.text : "";
  const [isOpen, setIsOpen] = useState(false);
  const [text, setText] = useState(currentText);
  const [isSaving, setIsSaving] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  function handleOpenChange(open: boolean) {
    if (open) {
      // Start from the latest saved answer every time.
      setText(currentText);
      setErrorMessage("");
    }
    setIsOpen(open);
  }

  async function handleSave() {
    setIsSaving(true);
    setErrorMessage("");
    try {
      await reviewQuestion(question.id, {
        action: "edit",
        option_id: "custom",
        text: text,
        mark_client_specific: false,
      });
      toast.success("Answer saved as a new version");
      setIsOpen(false);
      onSaved();
    } catch (error) {
      if (error instanceof Error) {
        setErrorMessage(error.message);
      }
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <Dialog open={isOpen} onOpenChange={handleOpenChange}>
      <DialogTrigger render={<Button variant="outline" />}>
        <Pencil />
        Edit answer
      </DialogTrigger>
      <DialogContent className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>Edit answer</DialogTitle>
          <DialogDescription>The old answer is kept. Your change is saved as a new version.</DialogDescription>
        </DialogHeader>
        <Textarea value={text} onChange={(event) => setText(event.target.value)} rows={10} />
        {errorMessage !== "" ? <p className="rounded-[8px] border border-destructive/20 bg-destructive/[0.08] p-2 text-sm text-destructive">{errorMessage}</p> : null}
        <DialogFooter>
          <Button onClick={handleSave} disabled={isSaving || text.trim() === ""}>
            {isSaving ? <Loader2 className="animate-spin" /> : null}
            Save answer
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
