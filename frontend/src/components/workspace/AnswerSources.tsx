import { SourceChip } from "@/components/common/SourceChip";
import type { SourceMatch } from "@/lib/types";

// The source chips of one answer. Written-by-hand answers have none.
export function AnswerSources({ sourceRefs }: { sourceRefs: SourceMatch[] }) {
  if (sourceRefs.length === 0) {
    return null;
  }
  return (
    <div className="flex flex-wrap gap-1.5">
      {sourceRefs.map((source) => (
        <SourceChip
          key={source.ref_id}
          refId={source.ref_id}
          label={`${source.title}, section ${source.section}`}
          score={source.score}
          snippet={source.snippet}
        />
      ))}
    </div>
  );
}
