"use client";

import { useEffect, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { ArrowDown } from "lucide-react";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { listRfps } from "@/lib/api";

const EASE_OUT = [0.16, 1, 0.3, 1] as const;

// Floating circular jump button at bottom-right on the landing page: scrolls smoothly
// to "Your RFPs", and hides once that section is in view so it never overlaps a card.
export function CurrentRfpsButton() {
  const reduceMotion = useReducedMotion();
  const [rfpCount, setRfpCount] = useState<number | null>(null);
  const [isSectionVisible, setIsSectionVisible] = useState(false);

  useEffect(() => {
    listRfps()
      .then((rfps) => setRfpCount(rfps.length))
      .catch(() => setRfpCount(null));
  }, []);

  useEffect(() => {
    const target = document.getElementById("your-rfps");
    if (!target) {
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        const entry = entries[0];
        if (entry) {
          setIsSectionVisible(entry.isIntersecting);
        }
      },
      { threshold: 0.25 },
    );
    observer.observe(target);
    return () => observer.disconnect();
  }, []);

  function scrollToRfps() {
    const target = document.getElementById("your-rfps");
    if (!target) {
      return;
    }
    target.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
  }

  const label = rfpCount === null ? "See current RFPs" : `See current RFPs (${rfpCount})`;

  return (
    <AnimatePresence>
      {!isSectionVisible ? (
        <Tooltip>
          <TooltipTrigger
            render={
              <motion.button
                type="button"
                onClick={scrollToRfps}
                aria-label={label}
                initial={{ opacity: 0, scale: 0.9, y: 10 }}
                animate={{ opacity: 1, scale: 1, y: 0 }}
                exit={{ opacity: 0, scale: 0.9, y: 8 }}
                transition={{ duration: 0.22, ease: EASE_OUT }}
                whileTap={reduceMotion ? undefined : { scale: 0.94 }}
                className="fixed right-5 bottom-5 z-30 flex size-12 items-center justify-center rounded-full border bg-card/95 text-foreground shadow-raised backdrop-blur-sm transition-[border-color,background-color] duration-150 hover:border-foreground/25 hover:bg-card focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none sm:right-6 sm:bottom-6"
              />
            }
          >
            <motion.span
              aria-hidden
              animate={reduceMotion ? undefined : { y: [-2, 3, -2] }}
              transition={
                reduceMotion
                  ? undefined
                  : { duration: 1.6, ease: "easeInOut", repeat: Infinity }
              }
              className="flex items-center justify-center"
            >
              <ArrowDown className="size-5" strokeWidth={1.75} />
            </motion.span>
          </TooltipTrigger>
          <TooltipContent side="left">{label}</TooltipContent>
        </Tooltip>
      ) : null}
    </AnimatePresence>
  );
}
