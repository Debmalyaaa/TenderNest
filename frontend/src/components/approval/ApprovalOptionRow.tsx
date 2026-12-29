"use client";

import { useState } from "react";
import { motion } from "motion/react";

import { SelectedHighlight } from "@/components/approval/SelectedHighlight";
import { SourceChip } from "@/components/common/SourceChip";
import { Label } from "@/components/ui/label";
import { RadioGroupItem } from "@/components/ui/radio-group";
import { EASE_SMOOTH } from "@/lib/motion";

const LONG_TEXT_LENGTH = 280;
const SNIPPET_LENGTH = 300; // same length the backend uses for its snippets
// A calm, unhurried ease-out used across the approval card.
export const EASE_OUT = EASE_SMOOTH;

export interface CardOption {
  optionId: string;
  text: string;
  sourceLabel: string;
  scorePercent: number;
  refId: string;
  otherClientNames: string[];
}

// The warning text for an option that names another client. Empty when it does not.
export function describeOtherClients(option: CardOption): string {
  if (option.otherClientNames.length === 0) {
    return "";
  }
  return `Mentions ${option.otherClientNames.join(" and ")} — edit before approving`;
}

// Answer text cut to about 4 lines, with a "show more" link when it is long.
export function ClampedText({ text }: { text: string }) {
  const [isShowingAll, setIsShowingAll] = useState(false);
  const isLong = text.length > LONG_TEXT_LENGTH;

  return (
    <div>
      <p className={`text-[15px] leading-relaxed whitespace-pre-wrap ${isShowingAll ? "" : "line-clamp-4"}`}>
        {text}
      </p>
      {isLong ? (
        <button
          type="button"
          onClick={() => setIsShowingAll(!isShowingAll)}
          className="mt-1 text-xs font-medium text-primary hover:underline"
        >
          {isShowingAll ? "Show less" : "Show more"}
        </button>
      ) : null}
    </div>
  );
}

// The source chip of a card option. AI drafts have no ref_id, so they get a plain label.
export function OptionSource({ option }: { option: CardOption }) {
  if (option.refId === "") {
    return <span className="text-xs text-muted-foreground">{option.sourceLabel}</span>;
  }
  return (
    <SourceChip
      refId={option.refId}
      label={option.sourceLabel}
      score={option.scorePercent > 0 ? option.scorePercent / 100 : null}
      snippet={option.text.slice(0, SNIPPET_LENGTH)}
    />
  );
}

interface ApprovalOptionRowProps {
  option: CardOption;
  isSelected: boolean;
  // Used to give each card its own sliding highlight.
  questionId: string;
  // The row's position, so the rows appear one after another.
  index: number;
  onSelect: (optionId: string) => void;
}

// One choice on the approval card. The whole row is clickable; the radio button keeps keyboard support.
export function ApprovalOptionRow({ option, isSelected, questionId, index, onSelect }: ApprovalOptionRowProps) {
  const inputId = `option-${questionId}-${option.optionId}`;
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0, transition: { duration: 0.4, ease: EASE_OUT, delay: 0.06 + index * 0.05 } }}
      onClick={() => onSelect(option.optionId)}
      className={`relative flex cursor-pointer items-start gap-3 rounded-[10px] border p-3.5 transition-colors duration-150 ${
        isSelected ? "border-primary/50" : "hover:border-foreground/20 hover:bg-accent/40"
      }`}
    >
      {isSelected ? <SelectedHighlight questionId={questionId} /> : null}
      <RadioGroupItem value={option.optionId} id={inputId} className="relative mt-1" />
      <div className="relative min-w-0 flex-1 space-y-2.5">
        <Label htmlFor={inputId} className="sr-only">
          {option.sourceLabel}
        </Label>
        <ClampedText text={option.text} />
        <OptionSource option={option} />
        {option.otherClientNames.length > 0 ? (
          <p className="text-xs font-medium text-amber-700 dark:text-amber-300">{describeOtherClients(option)}</p>
        ) : null}
      </div>
    </motion.div>
  );
}
