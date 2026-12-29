"use client";

import { useEffect, useState } from "react";

import { getUsage } from "@/lib/api";
import type { UsageSummary } from "@/lib/types";

// A tiny line under the Upload button: how many AI calls so far and the estimated cost.
export function UsageIndicator() {
  const [usage, setUsage] = useState<UsageSummary | null>(null);

  useEffect(() => {
    getUsage()
      .then(setUsage)
      .catch(() => setUsage(null)); // the indicator is optional: stay hidden on errors
  }, []);

  if (usage === null) {
    return null;
  }

  let costText = "cost unknown";
  if (usage.estimated_cost_usd !== null) {
    costText = `~$${usage.estimated_cost_usd.toFixed(2)}`;
  }
  return (
    <p className="text-xs text-muted-foreground">
      AI usage: {usage.calls.toLocaleString("en-US")} calls · {costText}
    </p>
  );
}
