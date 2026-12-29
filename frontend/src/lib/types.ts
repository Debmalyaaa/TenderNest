// These types mirror the backend response shapes (app/schemas/*.py).

export type RfpStatus =
  | "uploaded"
  | "parsing"
  | "classifying"
  | "retrieving"
  | "drafting"
  | "in_review"
  | "completed"
  | "failed";

export type QuestionStatus =
  | "pending"
  | "done_by_ai"
  | "needs_review"
  | "approved"
  | "edited_and_approved"
  | "rejected";

export type ReviewAction = "approve" | "edit" | "reject";

export interface QuestionCounts {
  total: number;
  done_by_ai: number;
  needs_review: number;
  resolved: number;
  pending: number;
}

// One knowledge-base match. Stored in question.retrieved_matches and answer.source_refs.
export interface SourceMatch {
  ref_id: string;
  title: string;
  section: string;
  client: string;
  category: string;
  client_specific: boolean;
  score: number | null;
  answer_text: string;
  snippet: string;
  usable: boolean;
  reference_only: boolean;
}

export interface CurrentAnswer {
  text: string;
  origin: string;
  version: number;
  source_refs: SourceMatch[];
  match_score: number | null;
}

// A choice on the approval card. option_id is a ref_id or "ai_draft".
export interface ReviewOption {
  option_id: string;
  text: string;
  source_label: string;
  score: number | null;
  ref_id: string;
  client_specific: boolean;
  other_client_names: string[]; // other clients named in the text
}

// Shown for information only. It can never be selected.
export interface ReferenceMatch {
  text: string;
  source_label: string;
  score: number | null;
  ref_id: string;
  client_specific: boolean;
  other_client_names: string[];
}

export interface ReviewOptions {
  options: ReviewOption[];
  reference_only: ReferenceMatch[];
  default_option_id: string;
}

export interface Question {
  id: number;
  order_no: number;
  question_number: string;
  section: string;
  text: string;
  category: string | null;
  classifier_confidence: number | null;
  status: QuestionStatus;
  review_reason: string | null;
  retrieved_matches: SourceMatch[];
  current_answer: CurrentAnswer | null;
  review_options: ReviewOptions | null;
}

export interface RfpSummary {
  id: number;
  client_name: string;
  client_industry: string;
  file_name: string;
  version: number;
  parent_rfp_id: number | null;
  status: RfpStatus;
  error_message: string | null;
  created_at: string;
  counts: QuestionCounts;
}

export interface RfpDetail extends RfpSummary {
  // Set when a revised upload exists, so the page can link forward.
  newer_version_id: number | null;
  questions: Question[];
}

export interface AnswerHistoryItem {
  version: number;
  text: string;
  origin: string;
  approved_by: string | null;
  created_at: string;
}

export interface ReviewHistoryItem {
  decision: string;
  chosen_option: string | null;
  reviewer: string | null;
  mark_client_specific: boolean;
  created_at: string;
}

export interface QuestionFullDetail extends Question {
  rfp_id: number;
  answer_history: AnswerHistoryItem[];
  review_history: ReviewHistoryItem[];
}

export interface ReviewRequest {
  action: ReviewAction;
  option_id: string;
  text: string;
  mark_client_specific: boolean;
}

export interface SourceContextItem {
  section: string;
  text: string;
}

export interface SourceDetail {
  ref_id: string;
  title: string;
  section: string;
  client: string;
  category: string;
  text: string;
  context: SourceContextItem[];
}

export type ExportFormat = "docx" | "xlsx" | "both";

// One thing that blocks the export, already written in plain words by the backend.
export interface ExportIssue {
  question_id: number | null;
  question_label: string;
  question_text: string;
  problem: string;
  how_to_fix: string;
}

export interface ExportCheck {
  ready: boolean;
  issues: ExportIssue[];
}

export type ChatRole = "user" | "assistant";
export type ChatMessageType = "text" | "welcome" | "completion";

export interface ChatMessage {
  id: number;
  role: ChatRole;
  content: string;
  message_type: ChatMessageType;
  created_at: string;
}

// One Server-Sent Event of a chat reply.
export type ChatStreamEvent =
  | { type: "token"; text: string }
  | { type: "status"; text: string } // the assistant started a tool, e.g. "Searching the answer library…"
  | { type: "done"; answer_changed: boolean };

export interface UsageSummary {
  calls: number;
  input_tokens: number;
  output_tokens: number;
  // null when some model has no price in the backend config
  estimated_cost_usd: number | null;
}

export interface KnowledgeBaseStats {
  documents: number; // entries in the library, in total
  past_bid: number;
  company_doc: number;
  approved_in_app: number; // learned from the RFPs answered in TenderNest
}

export type KbDocType = "past_bid" | "company_doc";
export type KbStatus = "processing" | "ready" | "failed";

export interface KbDocument {
  id: number;
  file_name: string;
  doc_type: KbDocType;
  title: string;
  client_name: string;
  client_aliases: string;
  client_industry: string;
  doc_date: string; // YYYY-MM-DD
  status: KbStatus;
  error_message: string | null;
  entry_count: number;
  created_at: string;
}

// One library entry read from a document.
export interface KbEntry {
  ref_id: string;
  section: string;
  question: string; // for a company document: the section heading
  answer: string;
  category: string;
  client_specific: boolean;
}
