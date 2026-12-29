"use client";

import { action, createLibrary, defineAction, defineComponent } from "@openuidev/react-lang";
import { z } from "zod/v4";

import { ApprovalCardBody } from "@/components/approval/ApprovalCardBody";

// What happens when a button on the card is pressed. The page listens for it in onAction.
const submitReviewDecision = defineAction({
  name: "SubmitReviewDecision",
  description: "Send the bid manager's decision for one question to the backend",
  params: z.object({
    questionId: z.string(),
    decision: z.enum(["approve", "edit", "reject"]),
  }),
});

// Order matters: OpenUI Lang passes these values by position.
const approvalCard = defineComponent({
  name: "ApprovalCard",
  description: "A card where the bid manager approves, edits or rejects the answer to one question",
  props: z.object({
    questionId: z.string(),
    questionNumber: z.string(),
    questionText: z.string(),
    flagReason: z.string(),
    category: z.string(),
    options: z.array(
      z.object({
        optionId: z.string(),
        text: z.string(),
        sourceLabel: z.string(),
        scorePercent: z.number(),
        refId: z.string(),
        otherClientNames: z.array(z.string()),
      }),
    ),
    referenceOnly: z.array(
      z.object({
        text: z.string(),
        sourceLabel: z.string(),
        scorePercent: z.number(),
        refId: z.string(),
        otherClientNames: z.array(z.string()),
      }),
    ),
    defaultOptionId: z.string(),
    approveAction: action(),
    editAction: action(),
    rejectAction: action(),
  }),
  component: ({ props }) => (
    <ApprovalCardBody
      questionId={props.questionId}
      questionNumber={props.questionNumber}
      questionText={props.questionText}
      flagReason={props.flagReason}
      category={props.category}
      options={props.options.map((option) => ({ ...option }))}
      referenceOnly={props.referenceOnly.map((reference) => ({ ...reference, optionId: reference.refId }))}
      defaultOptionId={props.defaultOptionId}
      approveAction={props.approveAction}
      editAction={props.editAction}
      rejectAction={props.rejectAction}
    />
  ),
});

// Created once, at module level (parsers remember libraries by identity).
export const approvalLibrary = createLibrary({
  root: "ApprovalCard",
  components: [approvalCard],
  actions: [submitReviewDecision],
});
