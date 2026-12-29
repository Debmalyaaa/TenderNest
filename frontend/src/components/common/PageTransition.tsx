"use client";

import { motion } from "motion/react";

import { PAGE_TRANSITION } from "@/lib/motion";

// Smooth page entrance used across route changes. Reduced-motion preferences are handled globally by MotionConfig.
export function PageTransition({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={PAGE_TRANSITION}
      className={className}
    >
      {children}
    </motion.div>
  );
}
