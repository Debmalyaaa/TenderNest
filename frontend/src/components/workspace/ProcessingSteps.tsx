import { Check, Loader2 } from "lucide-react";

import { PROCESSING_STEPS, getCurrentStepIndex } from "@/lib/labels";
import type { RfpDetail } from "@/lib/types";

// The four processing steps: done ones get a tick, the current one shimmers.
export function ProcessingSteps({ rfp }: { rfp: RfpDetail }) {
  const currentStepIndex = getCurrentStepIndex(rfp.status);

  return (
    <div className="space-y-3 rounded-[14px] border bg-card p-4 shadow-card">
      <ol className="space-y-2">
        {PROCESSING_STEPS.map((step, index) => {
          const isDone = index < currentStepIndex;
          const isCurrent = index === currentStepIndex;
          let labelClass = "text-muted-foreground";
          if (isCurrent) {
            labelClass = "text-shimmer font-medium";
          } else if (isDone) {
            labelClass = "";
          }
          return (
            <li key={step.label} className="flex items-center gap-2.5 text-sm">
              {isDone ? (
                <span className="flex size-4 items-center justify-center rounded-full bg-emerald-500 text-white">
                  <Check className="size-3" />
                </span>
              ) : null}
              {isCurrent ? <Loader2 className="size-4 animate-spin text-primary" /> : null}
              {!isDone && !isCurrent ? <span className="size-4 rounded-full border" /> : null}
              <span className={labelClass}>{step.label}</span>
            </li>
          );
        })}
      </ol>
      <p className="font-mono text-xs text-muted-foreground tabular-nums">
        {rfp.counts.total} questions found · {rfp.counts.done_by_ai} done by AI · {rfp.counts.needs_review} need review
      </p>
    </div>
  );
}
