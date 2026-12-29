"use client";

import { motion } from "motion/react";

import { getQuestionLabel, getQuestionStatusDotColor, getQuestionStatusLabel } from "@/lib/labels";
import { UI_TRANSITION } from "@/lib/motion";
import { cn } from "@/lib/utils";
import type { Question } from "@/lib/types";

interface SidebarQuestionButtonProps {
  question: Question;
  isActive: boolean;
  onSelect: (questionId: number) => void;
}

// One row in the sidebar: status dot, question number and the first line of the question.
export function SidebarQuestionButton({ question, isActive, onSelect }: SidebarQuestionButtonProps) {
  return (
    <button
      type="button"
      onClick={() => onSelect(question.id)}
      aria-current={isActive ? "true" : undefined}
      title={question.text}
      className="relative flex min-h-9 w-full items-start gap-2.5 rounded-[8px] px-2.5 py-2 text-left text-sm transition-colors outline-none hover:bg-sidebar-accent/60 focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      {/* The active row's background slides from row to row (same layoutId everywhere). */}
      {isActive ? (
        <motion.span
          layoutId="active-sidebar-question"
          aria-hidden
          className="absolute inset-0 rounded-[8px] bg-sidebar-accent"
          transition={UI_TRANSITION}
        />
      ) : null}
      <span aria-hidden className={cn("relative mt-1.5 size-2 shrink-0 rounded-full", getQuestionStatusDotColor(question.status))} />
      <span className="relative w-9 shrink-0 truncate font-mono text-xs text-muted-foreground leading-5">
        {getQuestionLabel(question)}
      </span>
      <span className="relative min-w-0 flex-1 truncate">{question.text}</span>
      <span className="sr-only">, {getQuestionStatusLabel(question.status)}</span>
    </button>
  );
}
