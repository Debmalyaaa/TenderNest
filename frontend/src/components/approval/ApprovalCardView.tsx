"use client";

import { useMemo, useState } from "react";
import { Renderer } from "@openuidev/react-lang";
import { toast } from "sonner";

import { SubmittingContext } from "@/components/approval/SubmittingContext";
import { approvalLibrary } from "@/components/approval/openui-library";
import { reviewQuestion } from "@/lib/api";
import {
  CUSTOM_OPTION_ID,
  FIELD_ANSWER_TEXT,
  FIELD_CLIENT_SPECIFIC,
  FIELD_SELECTED_OPTION,
  buildApprovalCardSpec,
} from "@/lib/approval-card-spec";
import type { Question, ReviewAction } from "@/lib/types";

interface ApprovalCardViewProps {
  question: Question;
  onSubmitted: () => void;
}

// OpenUI stores each field as { value, componentType }. Read just the value.
// A field the user never touched is not stored yet, so this returns undefined for it.
function readFormValue(formState: Record<string, unknown> | undefined, fieldName: string): unknown {
  if (!formState) {
    return undefined;
  }
  const field = formState[fieldName] as { value?: unknown } | undefined;
  if (!field) {
    return undefined;
  }
  return field.value;
}

export function ApprovalCardView({ question, onSubmitted }: ApprovalCardViewProps) {
  const [isSubmitting, setIsSubmitting] = useState(false);
  const spec = useMemo(() => buildApprovalCardSpec(question), [question]);

  // Called by the card's buttons (through OpenUI) with the decision and the form values.
  async function handleAction(event: { type: string; params: Record<string, unknown>; formState?: Record<string, unknown> }) {
    if (event.type !== "SubmitReviewDecision") {
      return;
    }
    const decision = event.params.decision as ReviewAction;
    // Untouched means the user kept the option the card opened with.
    const defaultOptionId = question.review_options?.default_option_id ?? CUSTOM_OPTION_ID;
    const selectedOptionId = String(readFormValue(event.formState, FIELD_SELECTED_OPTION) ?? defaultOptionId);
    const answerText = String(readFormValue(event.formState, FIELD_ANSWER_TEXT) ?? "");
    const markClientSpecific = readFormValue(event.formState, FIELD_CLIENT_SPECIFIC) === true;

    // "approve" and "reject" send no text; "edit" sends the option it started from (or "custom") plus the text.
    let optionId = selectedOptionId;
    let text = "";
    if (decision === "edit") {
      text = answerText;
    }
    if (decision === "reject") {
      optionId = "";
    }

    setIsSubmitting(true);
    try {
      await reviewQuestion(Number(event.params.questionId), {
        action: decision,
        option_id: optionId,
        text: text,
        mark_client_specific: markClientSpecific,
      });
      toast.success("Decision saved");
      onSubmitted();
    } catch (error) {
      if (error instanceof Error) {
        toast.error(error.message);
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <SubmittingContext.Provider value={isSubmitting}>
      <Renderer library={approvalLibrary} response={spec} isStreaming={false} onAction={handleAction} />
    </SubmittingContext.Provider>
  );
}
