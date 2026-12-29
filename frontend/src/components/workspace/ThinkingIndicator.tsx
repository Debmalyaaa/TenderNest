import { AiStatus } from "@/components/ui/ai-status";

// Picks Rare UI's AiStatus state (its icon and animation) from the step the backend reported.
// The labels come from TOOL_STATUS_LABELS in app/services/chat_service.py.
function pickState(label: string): string {
  if (label.startsWith("Searching")) {
    return "researching";
  }
  if (label.startsWith("Saving")) {
    return "writing";
  }
  return "analyzing"; // reading or checking a question
}

interface ThinkingIndicatorProps {
  // The backend's status step, e.g. "Searching the answer library…". Empty when there is none.
  statusText: string;
  // True once the reply text has started to stream in.
  isWriting: boolean;
}

// The live "what it is doing" line, Rare UI's Inline AI Status (components/ui/ai-status.tsx):
// an animated icon per state, a shimmering label that swaps softly, and a seconds counter.
export function ThinkingIndicator({ statusText, isWriting }: ThinkingIndicatorProps) {
  let state = "thinking";
  let label = "Thinking";
  if (statusText !== "") {
    state = pickState(statusText);
    label = statusText;
  } else if (isWriting) {
    state = "writing";
    label = "Writing";
  }
  return <AiStatus state={state} label={label} aria-live="polite" className="h-7" />;
}
