import type { QuestionCounts } from "@/lib/types";

// "Done by AI 8 · Needs review 4 · Approved 2"
export function CountsRow({ counts }: { counts: QuestionCounts }) {
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
      <span>
        Done by AI <strong className="font-mono font-normal text-sky-700 tabular-nums dark:text-sky-300">{counts.done_by_ai}</strong>
      </span>
      <span>
        Needs review <strong className="font-mono font-normal text-amber-700 tabular-nums dark:text-amber-300">{counts.needs_review}</strong>
      </span>
      <span>
        Approved <strong className="font-mono font-normal text-emerald-700 tabular-nums dark:text-emerald-300">{counts.resolved}</strong>
      </span>
    </div>
  );
}
