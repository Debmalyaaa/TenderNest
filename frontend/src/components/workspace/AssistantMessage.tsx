"use client";

import ReactMarkdown from "react-markdown";
import { AnimatePresence, motion } from "motion/react";

import { Mascot } from "@/components/common/Mascot";
import { StepsSummary } from "@/components/workspace/StepsSummary";
import { ThinkingIndicator } from "@/components/workspace/ThinkingIndicator";
import { cn } from "@/lib/utils";

interface AssistantMessageProps {
  text: string;
  // True while the reply is still being written.
  isWorking?: boolean;
  // The step the assistant is on right now, e.g. "Searching the answer library…".
  statusText?: string;
  // The steps it took, shown as a small "2 steps" line above the text.
  steps?: string[];
}

// Grow and shrink smoothly instead of jumping when the status line or the steps line comes and goes.
const SLIDE_IN = {
  initial: { opacity: 0, height: 0 },
  animate: { opacity: 1, height: "auto" },
  exit: { opacity: 0, height: 0 },
  transition: { duration: 0.2, ease: [0.16, 1, 0.3, 1] as const },
};

// One reply from the assistant. The same layout is used while it is thinking, while the text
// streams in and after it is saved, so nothing moves when one phase turns into the next.
export function AssistantMessage({ text, isWorking = false, statusText = "", steps = [] }: AssistantMessageProps) {
  // The status line stays for the whole reply: thinking, then each tool step, then writing.
  const showStatus = isWorking;
  const showSteps = text !== "" && steps.length > 0;

  return (
    <div className="flex gap-3">
      <Mascot isThinking={isWorking} className="mt-0.5 size-7" />
      <div className="min-w-0 flex-1">
        <AnimatePresence initial={false}>
          {showSteps ? (
            <motion.div key="steps" {...SLIDE_IN} className="overflow-hidden">
              <StepsSummary steps={steps} />
            </motion.div>
          ) : null}
        </AnimatePresence>
        {text !== "" ? (
          <div
            className={cn(
              "chat-markdown text-[15px] leading-relaxed break-words",
              isWorking && statusText === "" && "streaming-text",
            )}
          >
            <ReactMarkdown>{text}</ReactMarkdown>
          </div>
        ) : null}
        <AnimatePresence initial={false}>
          {showStatus ? (
            <motion.div key="status" {...SLIDE_IN} className="overflow-hidden">
              <ThinkingIndicator
                statusText={statusText}
                // After a tool step the model is writing, even in the frame before its first words show.
                isWriting={text !== "" || steps.length > 0}
              />
            </motion.div>
          ) : null}
        </AnimatePresence>
      </div>
    </div>
  );
}
