import { Badge } from "@/components/ui/badge";
import { getQuestionStatusColor, getQuestionStatusDotColor, getQuestionStatusLabel } from "@/lib/labels";
import { cn } from "@/lib/utils";
import type { QuestionStatus } from "@/lib/types";

export function QuestionStatusBadge({ status }: { status: QuestionStatus }) {
  return (
    <Badge className={getQuestionStatusColor(status)}>
      <span aria-hidden className={cn("size-1.5 rounded-full", getQuestionStatusDotColor(status))} />
      {getQuestionStatusLabel(status)}
    </Badge>
  );
}
