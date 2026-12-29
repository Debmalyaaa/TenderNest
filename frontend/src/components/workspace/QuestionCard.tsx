"use client";

import { useEffect, useRef, useState } from "react";
import { motion } from "motion/react";

import { ApprovalCardView } from "@/components/approval/ApprovalCardView";
import { AnswerCard } from "@/components/workspace/AnswerCard";
import { EASE_SMOOTH, ITEM_TRANSITION } from "@/lib/motion";
import { cn } from "@/lib/utils";
import type { Question } from "@/lib/types";

interface QuestionCardProps {
  question: Question;
  rfpVersion: number;
  onChanged: () => void;
  // When it names this question, the card scrolls into view and glows for a moment.
  focusRequest: { questionId: number } | null;
}

// A question inside the chat: the approval card while it needs a decision, the answer card after.
export function QuestionCard({ question, rfpVersion, onChanged, focusRequest }: QuestionCardProps) {
  const cardRef = useRef<HTMLDivElement>(null);
  const [isHighlighted, setIsHighlighted] = useState(false);

  useEffect(() => {
    if (focusRequest === null || focusRequest.questionId !== question.id) {
      return;
    }
    // setTimeout: a dialog or the phone sidebar may still be closing; wait a moment so the scroll is not blocked.
    const scrollTimer = setTimeout(() => {
      cardRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      setIsHighlighted(true);
    }, 150);
    const fadeTimer = setTimeout(() => setIsHighlighted(false), 1800);
    return () => {
      clearTimeout(scrollTimer);
      clearTimeout(fadeTimer);
    };
  }, [focusRequest, question.id]);

  return (
    <motion.div
      ref={cardRef}
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, transition: { duration: 0.24, ease: EASE_SMOOTH } }}
      transition={ITEM_TRANSITION}
      className={cn(
        "scroll-mt-4 rounded-[14px] transition-shadow duration-500",
        isHighlighted && "ring-2 ring-primary/40 ring-offset-4 ring-offset-background",
      )}
    >
      {question.status === "needs_review" ? (
        <ApprovalCardView question={question} onSubmitted={onChanged} />
      ) : (
        <AnswerCard question={question} rfpVersion={rfpVersion} onChanged={onChanged} />
      )}
    </motion.div>
  );
}
