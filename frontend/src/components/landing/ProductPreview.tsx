"use client";

import { motion } from "motion/react";

import { Mascot } from "@/components/common/Mascot";
import { Stamp, type StampKind } from "@/components/common/Stamp";
import { EASE_SMOOTH } from "@/lib/motion";
import { cn } from "@/lib/utils";

// A static picture of the review screen, built in code, with questions from the sample HSBC RFP.
// It shows what the page promises: each question gets a clear status, and pricing waits for a person.
const QUESTIONS: { number: string; text: string; stamp: StampKind }[] = [
  { number: "1.1", text: "Company overview and banking experience", stamp: "reused" },
  { number: "2.4", text: "24x7 team that also covers UK hours", stamp: "drafted" },
  { number: "3.3", text: "Commit to 99.99% availability", stamp: "drafted" },
  { number: "4.1", text: "Backup frequency and retention", stamp: "reused" },
  { number: "5.3", text: "Breach notification within 2 hours", stamp: "needsYou" },
  { number: "6.3", text: "Annual fee", stamp: "needsYou" },
  { number: "7.2", text: "Crèche facilities", stamp: "noMatch" },
];
const OPEN_QUESTION = "6.3";

export function ProductPreview() {
  return (
    <div className="overflow-hidden rounded-t-[14px] border border-b-0 border-black/10 bg-card text-card-foreground shadow-raised dark:border-white/12">
      <div className="flex h-10 items-center justify-between border-b px-4 font-mono text-xs text-muted-foreground">
        <span>hsbc_rfp.pdf</span>
        <span className="tabular-nums">18 of 30 answered</span>
      </div>

      <div className="grid grid-cols-[minmax(0,1fr)] md:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
        <ol className="min-w-0 border-b py-2 md:border-r md:border-b-0">
          {QUESTIONS.map((question, index) => {
            const isSelected = question.number === OPEN_QUESTION;
            return (
              <li
                key={question.number}
                className={cn(
                  "relative flex h-10 items-center gap-3 px-4 text-sm",
                  isSelected && "bg-accent/70 font-medium",
                )}
              >
                {isSelected ? (
                  <span aria-hidden className="absolute inset-y-2 left-0 w-[2px] rounded-r-full bg-primary" />
                ) : null}
                <span className="w-7 shrink-0 font-mono text-xs font-normal text-muted-foreground tabular-nums">
                  {question.number}
                </span>
                <span className="min-w-0 flex-1 truncate">{question.text}</span>
                {/* Subtle staggered reveal on load, level on the same status column. */}
                <motion.span
                  initial={{ opacity: 0, y: 4 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.38, ease: EASE_SMOOTH, delay: 0.14 + index * 0.045 }}
                  className="w-[88px] shrink-0"
                >
                  <Stamp kind={question.stamp} />
                </motion.span>
              </li>
            );
          })}
        </ol>

        <div className="min-w-0 space-y-4 p-5">
          <div className="space-y-1">
            <p className="font-mono text-xs text-muted-foreground">6.3 · Pricing</p>
            <p className="font-medium">Provide your annual fee for application support and managed services</p>
          </div>

          <div className="flex gap-3 rounded-[10px] bg-muted p-3 text-sm">
            <Mascot className="size-6 shrink-0" />
            <p className="text-muted-foreground">
              The library only has prices agreed with other clients. They are shown for reference and can&apos;t be
              used for HSBC.
            </p>
          </div>

          <div className="space-y-2 text-sm">
            <div className="flex items-center justify-between rounded-[10px] border p-3 text-muted-foreground">
              <span>ICICI Bank, 2025 price</span>
              <span className="font-mono text-xs">Reference only</span>
            </div>
            <div className="flex items-center justify-between rounded-[10px] border border-primary/50 bg-primary/[0.06] p-3">
              <span>Write a new answer</span>
              <span className="size-2 rounded-full bg-primary" />
            </div>
          </div>

          <div className="flex justify-end gap-2">
            <span className="inline-flex h-8 items-center rounded-[8px] border px-3 text-sm font-medium">
              Skip for now
            </span>
            <span className="inline-flex h-8 items-center rounded-[8px] bg-primary px-3 text-sm font-medium text-primary-foreground">
              Write answer
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
