// Friendly names and colours for statuses, in one place.
import type { KbDocType, Question, QuestionStatus, RfpStatus } from "@/lib/types";

export const PROCESSING_STATUSES: RfpStatus[] = [
  "uploaded",
  "parsing",
  "classifying",
  "retrieving",
  "drafting",
];

export function isProcessing(status: RfpStatus): boolean {
  return PROCESSING_STATUSES.includes(status);
}

export const INDUSTRIES = [
  "banking",
  "insurance",
  "retail",
  "healthcare",
  "government",
  "technology",
  "other",
];

export function capitalize(word: string): string {
  if (word === "") {
    return word;
  }
  return word.charAt(0).toUpperCase() + word.slice(1);
}

export function getRfpStatusLabel(status: RfpStatus): string {
  if (isProcessing(status)) {
    return "Processing…";
  }
  if (status === "in_review") {
    return "Needs review";
  }
  if (status === "completed") {
    return "Completed";
  }
  return "Failed";
}

export function getRfpStatusColor(status: RfpStatus): string {
  if (isProcessing(status)) {
    return "border-primary/20 bg-primary/[0.08] text-primary";
  }
  if (status === "in_review") {
    return "border-amber-500/20 bg-amber-500/[0.08] text-amber-800 dark:border-amber-400/20 dark:bg-amber-400/[0.10] dark:text-amber-300";
  }
  if (status === "completed") {
    return "border-emerald-500/20 bg-emerald-500/[0.08] text-emerald-800 dark:border-emerald-400/20 dark:bg-emerald-400/[0.10] dark:text-emerald-300";
  }
  return "border-destructive/20 bg-destructive/[0.08] text-destructive";
}

export function getRfpStatusDotColor(status: RfpStatus): string {
  if (isProcessing(status)) {
    return "bg-primary";
  }
  if (status === "in_review") {
    return "bg-amber-500";
  }
  if (status === "completed") {
    return "bg-emerald-500";
  }
  return "bg-destructive";
}

export function getQuestionStatusLabel(status: QuestionStatus): string {
  if (status === "done_by_ai") {
    return "Done by AI";
  }
  if (status === "needs_review") {
    return "Needs review";
  }
  if (status === "approved") {
    return "Approved";
  }
  if (status === "edited_and_approved") {
    return "Edited & approved";
  }
  if (status === "rejected") {
    return "Rejected";
  }
  return "Pending";
}

export function getQuestionStatusColor(status: QuestionStatus): string {
  if (status === "done_by_ai") {
    return "border-sky-500/20 bg-sky-500/[0.08] text-sky-800 dark:border-sky-400/20 dark:bg-sky-400/[0.10] dark:text-sky-300";
  }
  if (status === "needs_review") {
    return "border-amber-500/20 bg-amber-500/[0.08] text-amber-800 dark:border-amber-400/20 dark:bg-amber-400/[0.10] dark:text-amber-300";
  }
  if (status === "approved" || status === "edited_and_approved") {
    return "border-emerald-500/20 bg-emerald-500/[0.08] text-emerald-800 dark:border-emerald-400/20 dark:bg-emerald-400/[0.10] dark:text-emerald-300";
  }
  if (status === "rejected") {
    return "border-destructive/20 bg-destructive/[0.08] text-destructive";
  }
  return "border-border bg-muted text-muted-foreground";
}

// The small coloured dot next to a question in the sidebar.
export function getQuestionStatusDotColor(status: QuestionStatus): string {
  if (status === "done_by_ai") {
    return "bg-sky-500";
  }
  if (status === "needs_review") {
    return "bg-amber-500";
  }
  if (status === "approved" || status === "edited_and_approved") {
    return "bg-emerald-500";
  }
  if (status === "rejected") {
    return "bg-red-500";
  }
  return "bg-muted-foreground/40";
}

// The client's own number ("5.2") when the file has one, otherwise the position in the file.
export function getQuestionLabel(question: Question): string {
  if (question.question_number !== "") {
    return question.question_number;
  }
  return String(question.order_no);
}

// Where an answer version came from. previousVersion is the RFP version it was carried over from.
export function getAnswerOriginLabel(origin: string, previousVersion: number): string {
  if (origin === "library") {
    return "Library";
  }
  if (origin === "ai") {
    return "AI draft";
  }
  if (origin === "option") {
    return "Picked option";
  }
  if (origin === "custom") {
    return "Written by you";
  }
  if (origin === "chat") {
    return "Rewritten in chat";
  }
  if (origin === "carried_over") {
    return `Carried over from v${previousVersion}`;
  }
  return origin;
}

// The four processing steps, in order, with the RFP status that means "this step is running".
export const PROCESSING_STEPS = [
  { label: "Parsing", statuses: ["uploaded", "parsing"] },
  { label: "Classifying", statuses: ["classifying"] },
  { label: "Searching library", statuses: ["retrieving"] },
  { label: "Drafting answers", statuses: ["drafting"] },
];

export function getCurrentStepIndex(status: RfpStatus): number {
  for (let index = 0; index < PROCESSING_STEPS.length; index++) {
    if (PROCESSING_STEPS[index].statuses.includes(status)) {
      return index;
    }
  }
  return PROCESSING_STEPS.length;
}

// "12 of 18 answered": AI answers plus people's decisions.
export function getAnsweredCount(counts: { done_by_ai: number; resolved: number }): number {
  return counts.done_by_ai + counts.resolved;
}

// "new_commitment" -> "New commitment"
export function getCategoryLabel(category: string): string {
  return capitalize(category.replace(/_/g, " "));
}

export function getKbDocTypeLabel(docType: KbDocType): string {
  if (docType === "past_bid") {
    return "Past bid";
  }
  return "Company document";
}
