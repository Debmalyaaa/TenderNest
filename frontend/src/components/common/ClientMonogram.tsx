import { cn } from "@/lib/utils";

// "HSBC" -> "HS", "Acme Health Group" -> "AH". Brackets and other symbols are ignored.
function getInitials(clientName: string): string {
  const lettersOnly = clientName.replace(/[^\p{L}\p{N}\s]/gu, "");
  const words = lettersOnly.trim().split(/\s+/).filter((word) => word !== "");
  if (words.length === 0) {
    return "?";
  }
  if (words.length === 1) {
    return words[0].slice(0, 2).toUpperCase();
  }
  return (words[0][0] + words[1][0]).toUpperCase();
}

// A generated "logo" for a client: its initials in a quiet tile. No real logos, no colour coding.
export function ClientMonogram({ clientName, className }: { clientName: string; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        "inline-flex size-10 shrink-0 items-center justify-center rounded-[10px] border bg-muted font-mono text-sm text-foreground",
        className,
      )}
    >
      {getInitials(clientName)}
    </span>
  );
}
