"use client";

import { useEffect, useState } from "react";
import NumberFlow from "@number-flow/react";

import { getKnowledgeBaseStats, listRfps } from "@/lib/api";
import { getAnsweredCount } from "@/lib/labels";

interface Totals {
  rfps: number;
  answered: number;
  waiting: number;
  library: number;
}

// The quiet row of figures next to "Your RFPs". NumberFlow (number-flow.barvian.me) rolls each digit into place.
export function Ledger() {
  const [totals, setTotals] = useState<Totals>({ rfps: 0, answered: 0, waiting: 0, library: 0 });

  useEffect(() => {
    Promise.all([listRfps(), getKnowledgeBaseStats()])
      .then(([rfps, stats]) =>
        setTotals({
          rfps: rfps.length,
          answered: rfps.reduce((sum, rfp) => sum + getAnsweredCount(rfp.counts), 0),
          waiting: rfps.reduce((sum, rfp) => sum + rfp.counts.needs_review, 0),
          library: stats.past_bid + stats.company_doc,
        }),
      )
      .catch(() => {}); // the figures are extra: on an error they just stay at 0
  }, []);

  const figures = [
    { label: "RFPs", value: totals.rfps },
    { label: "Answered", value: totals.answered },
    { label: "Waiting on you", value: totals.waiting },
    { label: "Library entries", value: totals.library },
  ];

  return (
    <dl className="flex flex-wrap gap-x-8 gap-y-3">
      {figures.map((figure) => (
        <div key={figure.label}>
          <dt className="text-xs text-muted-foreground">{figure.label}</dt>
          <dd className="font-mono text-xl tabular-nums">
            <NumberFlow value={figure.value} />
          </dd>
        </div>
      ))}
    </dl>
  );
}
