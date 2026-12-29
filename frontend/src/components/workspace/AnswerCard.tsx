import { Badge } from "@/components/ui/badge";
import { QuestionStatusBadge } from "@/components/common/QuestionStatusBadge";
import { AnswerHistory } from "@/components/workspace/AnswerHistory";
import { AnswerSources } from "@/components/workspace/AnswerSources";
import { EditAnswerDialog } from "@/components/workspace/EditAnswerDialog";
import { getCategoryLabel, getQuestionLabel } from "@/lib/labels";
import type { Question } from "@/lib/types";

const EDITABLE_STATUSES = ["done_by_ai", "approved", "edited_and_approved"];

interface AnswerCardProps {
  question: Question;
  rfpVersion: number;
  onChanged: () => void;
}

// A read-only card for a question that already has an answer (done by AI or decided by a person).
export function AnswerCard({ question, rfpVersion, onChanged }: AnswerCardProps) {
  const answer = question.current_answer;
  const canEdit = EDITABLE_STATUSES.includes(question.status);

  return (
    <div className="space-y-4 rounded-[14px] border bg-card p-5 shadow-card">
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge variant="outline" className="font-mono">Q {getQuestionLabel(question)}</Badge>
        <QuestionStatusBadge status={question.status} />
        {question.category ? <Badge variant="outline">{getCategoryLabel(question.category)}</Badge> : null}
      </div>
      <p className="text-base leading-snug font-medium">{question.text}</p>

      {answer ? (
        <div className="space-y-3 rounded-[10px] bg-muted/60 p-4">
          <p className="text-[15px] leading-relaxed whitespace-pre-wrap">{answer.text}</p>
          <AnswerSources sourceRefs={answer.source_refs} />
        </div>
      ) : null}

      {!answer && question.status === "rejected" ? (
        <p className="text-sm text-muted-foreground">Rejected. This will be exported as “To be discussed with the client.”</p>
      ) : null}
      {question.status === "pending" ? <p className="text-sm text-muted-foreground">Still being processed…</p> : null}

      {canEdit || answer ? (
        <div className="flex flex-wrap items-start justify-between gap-3 border-t pt-4">
          {answer ? <AnswerHistory question={question} rfpVersion={rfpVersion} /> : <span />}
          {canEdit ? <EditAnswerDialog question={question} onSaved={onChanged} /> : null}
        </div>
      ) : null}
    </div>
  );
}
