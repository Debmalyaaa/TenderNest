"use client";

import { FileText } from "lucide-react";

import { useSourcePreview } from "@/components/common/SourcePreviewContext";

interface SourceChipProps {
  refId: string;
  label: string;
  score: number | null;
  snippet: string;
}

// A small pill: "Past bid: ICICI Bank 2025, section 4.2 · 83%". Click opens the source preview.
export function SourceChip({ refId, label, score, snippet }: SourceChipProps) {
  const { openSource } = useSourcePreview();

  function handleClick(event: React.MouseEvent) {
    // The chip sits inside clickable rows; do not also select the row.
    event.stopPropagation();
    openSource(refId, snippet, score);
  }

  return (
    <button
      type="button"
      onClick={handleClick}
      aria-label={`Show source: ${label}`}
      className="inline-flex max-w-full items-center gap-1.5 rounded-[6px] border bg-background/70 px-2 py-1 text-xs text-muted-foreground transition-colors hover:border-foreground/25 hover:bg-accent/50 hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
    >
      <FileText className="size-3 shrink-0" />
      <span className="truncate">{label}</span>
      {score !== null ? <span className="font-mono text-[11px] text-foreground tabular-nums">{Math.round(score * 100)}%</span> : null}
    </button>
  );
}
