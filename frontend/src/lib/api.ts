// Every backend call lives in this one file.
import type {
  ChatMessage,
  ChatStreamEvent,
  ExportCheck,
  ExportFormat,
  KbDocument,
  KbEntry,
  KnowledgeBaseStats,
  QuestionFullDetail,
  RfpDetail,
  RfpSummary,
  ReviewRequest,
  SourceDetail,
  UsageSummary,
} from "@/lib/types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");

// An error that remembers the HTTP status, so screens can react to 404 or 503.
export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

const SERVER_UNREACHABLE_MESSAGE = "Can't reach the TenderNest server. Is it running?";

// The one place that turns a failed response into a sentence a bid manager can read.
// Never returns JSON or technical text. FastAPI sends errors as {"detail": ...}.
async function readErrorMessage(response: Response): Promise<string> {
  try {
    const body = await response.json();
    if (typeof body.detail === "string") {
      return body.detail;
    }
    // A 422 means some fields were wrong: detail is a list like [{"loc": ["body", "client_name"], ...}].
    if (response.status === 422 && Array.isArray(body.detail)) {
      const fieldNames = body.detail.map((problem: { loc?: unknown[] }) =>
        String(problem.loc?.[problem.loc.length - 1] ?? "").replace(/_/g, " "),
      );
      return `Some fields are missing or invalid: ${fieldNames.filter(Boolean).join(", ")}`;
    }
  } catch {
    // The body was not JSON: fall through to the generic messages below.
  }
  if (response.status >= 500) {
    return "Something went wrong on the server. Please try again.";
  }
  return "Something went wrong. Please try again.";
}

async function sendRequest<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, options);
  } catch {
    throw new ApiError(SERVER_UNREACHABLE_MESSAGE, 0);
  }
  if (!response.ok) {
    throw new ApiError(await readErrorMessage(response), response.status);
  }
  return (await response.json()) as T;
}

export function getUsage(): Promise<UsageSummary> {
  return sendRequest<UsageSummary>("/usage");
}

export function listRfps(): Promise<RfpSummary[]> {
  return sendRequest<RfpSummary[]>("/rfps", { cache: "no-store" });
}

export function getRfp(rfpId: number): Promise<RfpDetail> {
  return sendRequest<RfpDetail>(`/rfps/${rfpId}`, { cache: "no-store" });
}

export function uploadRfp(file: File, clientName: string, clientIndustry: string): Promise<{ rfp_id: number }> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("client_name", clientName);
  formData.append("client_industry", clientIndustry);
  return sendRequest<{ rfp_id: number }>("/rfps", { method: "POST", body: formData });
}

export function uploadNewVersion(rfpId: number, file: File): Promise<{ rfp_id: number }> {
  const formData = new FormData();
  formData.append("file", file);
  return sendRequest<{ rfp_id: number }>(`/rfps/${rfpId}/versions`, { method: "POST", body: formData });
}

export function getQuestion(questionId: number): Promise<QuestionFullDetail> {
  return sendRequest<QuestionFullDetail>(`/questions/${questionId}`, { cache: "no-store" });
}

export function reviewQuestion(questionId: number, review: ReviewRequest): Promise<unknown> {
  return sendRequest<unknown>(`/questions/${questionId}/review`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(review),
  });
}

export function getSource(refId: string): Promise<SourceDetail> {
  return sendRequest<SourceDetail>(`/sources/${encodeURIComponent(refId)}`);
}

// Asks the server whether the export can start. Call this before buildExportUrl.
export function checkExport(rfpId: number): Promise<ExportCheck> {
  return sendRequest<ExportCheck>(`/rfps/${rfpId}/export/check`, { cache: "no-store" });
}

// Not a fetch: the browser downloads from this address. Only use it after checkExport said ready.
export function buildExportUrl(rfpId: number, format: ExportFormat): string {
  return `${API_URL}/rfps/${rfpId}/export?format=${format}`;
}

export function getChatMessages(rfpId: number): Promise<ChatMessage[]> {
  return sendRequest<ChatMessage[]>(`/rfps/${rfpId}/chat`, { cache: "no-store" });
}

// Sends one chat message and reads the reply as it streams in.
// onToken is called with each piece of text, onStatus when the assistant starts a step
// (like searching the library). Returns true when an answer was changed.
export async function sendChatMessage(
  rfpId: number,
  text: string,
  onToken: (token: string) => void,
  onStatus: (status: string) => void,
): Promise<boolean> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/rfps/${rfpId}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text }),
    });
  } catch {
    throw new ApiError(SERVER_UNREACHABLE_MESSAGE, 0);
  }
  if (!response.ok || response.body === null) {
    throw new ApiError(await readErrorMessage(response), response.status);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let answerChanged = false;

  while (true) {
    let chunk: ReadableStreamReadResult<Uint8Array>;
    try {
      chunk = await reader.read();
    } catch {
      throw new ApiError(SERVER_UNREACHABLE_MESSAGE, 0); // the connection dropped mid-reply
    }
    const { done, value } = chunk;
    if (done) {
      break;
    }
    buffer += decoder.decode(value, { stream: true });

    // Events end with a blank line. The last part may be half-received, so keep it in the buffer.
    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";
    for (const part of parts) {
      if (!part.startsWith("data: ")) {
        continue;
      }
      const event = JSON.parse(part.slice("data: ".length)) as ChatStreamEvent;
      if (event.type === "token") {
        onToken(event.text);
      } else if (event.type === "status") {
        onStatus(event.text);
      } else {
        answerChanged = event.answer_changed;
      }
    }
  }
  return answerChanged;
}

export function renameRfp(rfpId: number, clientName: string): Promise<RfpSummary> {
  return sendRequest<RfpSummary>(`/rfps/${rfpId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ client_name: clientName }),
  });
}

export function deleteRfp(rfpId: number): Promise<{ deleted: boolean }> {
  return sendRequest<{ deleted: boolean }>(`/rfps/${rfpId}`, { method: "DELETE" });
}

export function getKnowledgeBaseStats(): Promise<KnowledgeBaseStats> {
  return sendRequest<KnowledgeBaseStats>("/knowledge-base/stats", { cache: "no-store" });
}

export function listKbDocuments(): Promise<KbDocument[]> {
  return sendRequest<KbDocument[]>("/knowledge-base/documents", { cache: "no-store" });
}

export function uploadKbDocument(file: File, fields: Record<string, string>): Promise<KbDocument> {
  const formData = new FormData();
  formData.append("file", file);
  for (const [name, value] of Object.entries(fields)) {
    formData.append(name, value);
  }
  return sendRequest<KbDocument>("/knowledge-base/documents", { method: "POST", body: formData });
}

export function getKbDocumentEntries(documentId: number): Promise<KbEntry[]> {
  return sendRequest<KbEntry[]>(`/knowledge-base/documents/${documentId}/entries`, { cache: "no-store" });
}

export function deleteKbDocument(documentId: number): Promise<{ deleted: boolean }> {
  return sendRequest<{ deleted: boolean }>(`/knowledge-base/documents/${documentId}`, { method: "DELETE" });
}
