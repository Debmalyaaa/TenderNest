"use client";

import { motion } from "motion/react";

import { UI_TRANSITION } from "@/lib/motion";

// The soft background behind the selected option. It slides smoothly from the old choice to the new one,
// because every option of the same card uses the same layoutId.
export function SelectedHighlight({ questionId }: { questionId: string }) {
  return (
    <motion.span
      aria-hidden
      layoutId={`selected-option-${questionId}`}
      className="absolute inset-0 rounded-[10px] bg-primary/[0.06] ring-1 ring-primary/35"
      transition={UI_TRANSITION}
    />
  );
}
