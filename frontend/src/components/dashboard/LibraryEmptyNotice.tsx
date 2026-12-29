"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";

import { Mascot } from "@/components/common/Mascot";

import { getKnowledgeBaseStats } from "@/lib/api";

// A small notice above the RFP grid while the answer library has nothing in it.
export function LibraryEmptyNotice() {
  const [isLibraryEmpty, setIsLibraryEmpty] = useState(false);

  useEffect(() => {
    getKnowledgeBaseStats()
      .then((stats) => setIsLibraryEmpty(stats.documents === 0))
      .catch(() => setIsLibraryEmpty(false)); // the notice is optional: stay hidden on errors
  }, []);

  if (!isLibraryEmpty) {
    return null;
  }
  return (
    <Link
      href="/knowledge-base"
      className="mb-6 flex items-center gap-3 rounded-[12px] border bg-card px-4 py-3 text-sm transition-colors hover:bg-accent/50 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
    >
      <Mascot className="size-6" />
      <span className="flex-1">
        <span className="font-medium">The answer library is empty</span>
        <span className="text-muted-foreground"> · TenderNest can only reuse answers you upload first</span>
      </span>
      <ArrowRight className="size-4 text-muted-foreground" />
    </Link>
  );
}
