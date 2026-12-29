import { cn } from "@/lib/utils";

// TenderNest's status mark: crisp, level geometric state glyph + calm label, aligned on a single column.
const STAMP_STYLES = {
  reused: {
    label: "Reused",
    textClass: "text-foreground/85",
    iconClass: "text-primary",
  },
  drafted: {
    label: "Drafted",
    textClass: "text-muted-foreground",
    iconClass: "text-sky-600/80 dark:text-sky-400/80",
  },
  needsYou: {
    label: "Needs you",
    textClass: "text-amber-700 dark:text-amber-300",
    iconClass: "text-amber-600 dark:text-amber-400",
  },
  noMatch: {
    label: "No match",
    textClass: "text-muted-foreground/75",
    iconClass: "text-muted-foreground/50",
  },
  approved: {
    label: "Approved",
    textClass: "text-emerald-700 dark:text-emerald-300",
    iconClass: "text-emerald-600 dark:text-emerald-400",
  },
} as const;

export type StampKind = keyof typeof STAMP_STYLES;

function StampGlyph({ kind, className }: { kind: StampKind; className?: string }) {
  if (kind === "reused" || kind === "approved") {
    return (
      <svg viewBox="0 0 16 16" aria-hidden className={cn("size-3.5 shrink-0", className)}>
        <circle cx="8" cy="8" r="6" fill="currentColor" fillOpacity="0.14" stroke="currentColor" strokeWidth="1.4" />
        <path
          d="M5.5 8.2L7.2 9.8L10.5 6.3"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.4"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    );
  }
  if (kind === "drafted") {
    return (
      <svg viewBox="0 0 16 16" aria-hidden className={cn("size-3.5 shrink-0", className)}>
        <circle cx="8" cy="8" r="6" fill="none" stroke="currentColor" strokeWidth="1.4" strokeOpacity="0.45" />
        <path d="M8 4A4 4 0 0 1 8 12Z" fill="currentColor" />
      </svg>
    );
  }
  if (kind === "needsYou") {
    return (
      <svg viewBox="0 0 16 16" aria-hidden className={cn("size-3.5 shrink-0", className)}>
        <circle cx="8" cy="8" r="6" fill="currentColor" fillOpacity="0.14" stroke="currentColor" strokeWidth="1.4" />
        <circle cx="8" cy="8" r="2.2" fill="currentColor" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 16 16" aria-hidden className={cn("size-3.5 shrink-0", className)}>
      <circle
        cx="8"
        cy="8"
        r="6"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.4"
        strokeDasharray="2.4 2.4"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function Stamp({ kind, className }: { kind: StampKind; className?: string }) {
  const style = STAMP_STYLES[kind];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 text-xs font-medium leading-none whitespace-nowrap",
        style.textClass,
        className,
      )}
    >
      <StampGlyph kind={kind} className={style.iconClass} />
      <span>{style.label}</span>
    </span>
  );
}
