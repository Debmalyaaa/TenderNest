"use client";

import { createContext, useContext } from "react";

// Any source pill, anywhere in the page, calls openSource to show the source preview.
// SourcePreviewProvider supplies the real function; the default does nothing.
export interface SourcePreviewContextValue {
  // score is the match score from 0 to 1, or null when there is none.
  openSource: (refId: string, snippet: string, score: number | null) => void;
}

export const SourcePreviewContext = createContext<SourcePreviewContextValue>({
  openSource: () => {},
});

export function useSourcePreview(): SourcePreviewContextValue {
  return useContext(SourcePreviewContext);
}
