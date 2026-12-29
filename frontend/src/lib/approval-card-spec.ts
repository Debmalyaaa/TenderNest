// Turns one question into the OpenUI Lang text that draws its approval card.
// No AI is involved: every value goes through JSON.stringify, so quotes,
// line breaks and special characters in answers can never break the text.
import type { Question } from "@/lib/types";

// The names of the card's form fields (selected option, text, checkbox) in OpenUI's form state.
export const FIELD_SELECTED_OPTION = "selectedOptionId";
export const FIELD_ANSWER_TEXT = "answerText";
export const FIELD_CLIENT_SPECIFIC = "markClientSpecific";

// Option id used for "Write my own".
export const CUSTOM_OPTION_ID = "custom";

function toScorePercent(score: number | null): number {
  if (score === null) {
    return 0; // 0 means "no match score" (AI drafts have none)
  }
  return Math.round(score * 100);
}

export function buildApprovalCardSpec(question: Question): string {
  const options = [];
  const referenceOnly = [];
  let defaultOptionId = CUSTOM_OPTION_ID;

  if (question.review_options !== null) {
    defaultOptionId = question.review_options.default_option_id;
    for (const option of question.review_options.options) {
      options.push({
        optionId: option.option_id,
        text: option.text,
        sourceLabel: option.source_label,
        scorePercent: toScorePercent(option.score),
        refId: option.ref_id,
        otherClientNames: option.other_client_names,
      });
    }
    for (const reference of question.review_options.reference_only) {
      referenceOnly.push({
        text: reference.text,
        sourceLabel: reference.source_label,
        scorePercent: toScorePercent(reference.score),
        refId: reference.ref_id,
        otherClientNames: reference.other_client_names,
      });
    }
  }

  const questionId = String(question.id);
  const lines = [
    `approveAction = Action([@SubmitReviewDecision(${JSON.stringify(questionId)}, "approve")])`,
    `editAction = Action([@SubmitReviewDecision(${JSON.stringify(questionId)}, "edit")])`,
    `rejectAction = Action([@SubmitReviewDecision(${JSON.stringify(questionId)}, "reject")])`,
    "root = ApprovalCard(" +
      [
        JSON.stringify(questionId),
        JSON.stringify(question.question_number),
        JSON.stringify(question.text),
        JSON.stringify(question.review_reason ?? ""),
        JSON.stringify(question.category ?? "general"),
        JSON.stringify(options),
        JSON.stringify(referenceOnly),
        JSON.stringify(defaultOptionId),
        "approveAction",
        "editAction",
        "rejectAction",
      ].join(", ") +
      ")",
  ];
  return lines.join("\n");
}
