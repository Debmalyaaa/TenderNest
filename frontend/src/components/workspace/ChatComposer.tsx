"use client";

import { useState } from "react";
import { ArrowUp } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";

interface ChatComposerProps {
  disabled: boolean;
  placeholder: string;
  onSend: (text: string) => void;
}

// The rounded message box at the bottom. It grows with the text (field-sizing-content) up to a limit.
export function ChatComposer({ disabled, placeholder, onSend }: ChatComposerProps) {
  const [draft, setDraft] = useState("");
  const canSend = !disabled && draft.trim() !== "";

  function send() {
    if (!canSend) {
      return;
    }
    onSend(draft);
    setDraft("");
  }

  function handleKeyDown(event: React.KeyboardEvent<HTMLTextAreaElement>) {
    // Enter sends, Shift+Enter adds a new line.
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send();
    }
  }

  return (
    <div className="flex items-end gap-2 rounded-[18px] border bg-card p-2 pl-4 shadow-raised transition-[border-color,box-shadow] focus-within:border-ring/60 focus-within:ring-3 focus-within:ring-ring/15">
      <Textarea
        value={draft}
        onChange={(event) => setDraft(event.target.value)}
        onKeyDown={handleKeyDown}
        disabled={disabled}
        maxLength={2000}
        rows={1}
        placeholder={placeholder}
        aria-label="Message the assistant"
        className="max-h-52 min-h-10 resize-none border-0 bg-transparent px-0 py-2 text-[15px] shadow-none focus-visible:ring-0 disabled:bg-transparent dark:bg-transparent dark:disabled:bg-transparent"
      />
      <Button
        size="icon"
        aria-label="Send message"
        disabled={!canSend}
        onClick={send}
        className="size-9 shrink-0 rounded-[10px] transition-transform active:scale-95"
      >
        <ArrowUp className="size-4" />
      </Button>
    </div>
  );
}
