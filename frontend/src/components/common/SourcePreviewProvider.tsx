"use client";

import { useState } from "react";

import { SourcePreviewContext } from "@/components/common/SourcePreviewContext";
import { SourcePreviewDialog } from "@/components/common/SourcePreviewDialog";

// Remembers which source is open and draws the preview dialog for the whole page.
export function SourcePreviewProvider({ children }: { children: React.ReactNode }) {
  const [openedRefId, setOpenedRefId] = useState<string | null>(null);
  const [openedSnippet, setOpenedSnippet] = useState("");
  const [openedScore, setOpenedScore] = useState<number | null>(null);

  function openSource(refId: string, snippet: string, score: number | null) {
    setOpenedSnippet(snippet);
    setOpenedScore(score);
    setOpenedRefId(refId);
  }

  return (
    <SourcePreviewContext.Provider value={{ openSource: openSource }}>
      {children}
      <SourcePreviewDialog
        refId={openedRefId}
        snippet={openedSnippet}
        score={openedScore}
        onClose={() => setOpenedRefId(null)}
      />
    </SourcePreviewContext.Provider>
  );
}
