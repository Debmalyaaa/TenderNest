"use client";

import { useEffect, useState } from "react";
import { ChevronDown } from "lucide-react";

import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { getQuestion } from "@/lib/api";
import { getAnswerOriginLabel } from "@/lib/labels";
import type { AnswerHistoryItem, Question } from "@/lib/types";

interface AnswerHistoryProps {
  question: Question;
  rfpVersion: number;
}

export function AnswerHistory({ question, rfpVersion }: AnswerHistoryProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [history, setHistory] = useState<AnswerHistoryItem[]>([]);
  const [errorMessage, setErrorMessage] = useState("");

  // Load when the section is opened, and again after the answer changes (new version number).
  const currentVersion = question.current_answer?.version;
  useEffect(() => {
    if (!isOpen) {
      return;
    }
    getQuestion(question.id)
      .then((detail) => {
        setHistory(detail.answer_history);
        setErrorMessage("");
      })
      .catch((error: Error) => setErrorMessage(error.message));
  }, [isOpen, question.id, currentVersion]);

  return (
    <Collapsible open={isOpen} onOpenChange={setIsOpen}>
      <CollapsibleTrigger className="flex items-center gap-1 text-xs font-medium text-muted-foreground hover:text-foreground">
        <ChevronDown className={`size-3.5 transition-transform ${isOpen ? "rotate-180" : ""}`} />
        Answer history
      </CollapsibleTrigger>
      <CollapsibleContent className="mt-2 space-y-2">
        {errorMessage !== "" ? <p className="text-xs text-destructive">{errorMessage}</p> : null}
        {history.map((item) => (
          <div key={item.version} className="rounded-[10px] border bg-background p-3">
            <p className="text-xs text-muted-foreground">
              <span className="font-mono font-medium text-foreground">v{item.version}</span>
              {" · "}
              {getAnswerOriginLabel(item.origin, rfpVersion - 1)}
              {item.approved_by ? ` · ${item.approved_by}` : ""}
              {" · "}
              {new Date(item.created_at).toLocaleString()}
            </p>
            <p className="mt-1 whitespace-pre-wrap text-sm">{item.text}</p>
          </div>
        ))}
      </CollapsibleContent>
    </Collapsible>
  );
}
