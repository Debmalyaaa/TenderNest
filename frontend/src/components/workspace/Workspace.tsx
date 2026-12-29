"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { motion } from "motion/react";
import { toast } from "sonner";

import { SourcePreviewProvider } from "@/components/common/SourcePreviewProvider";
import { ChatPanel } from "@/components/workspace/ChatPanel";
import { WorkspaceSidebar } from "@/components/workspace/WorkspaceSidebar";
import { WorkspaceTopBar } from "@/components/workspace/WorkspaceTopBar";
import { useChat } from "@/components/workspace/useChat";
import { Skeleton } from "@/components/ui/skeleton";
import { getRfp } from "@/lib/api";
import { getQuestionLabel, isProcessing } from "@/lib/labels";
import { PAGE_TRANSITION } from "@/lib/motion";
import type { RfpDetail } from "@/lib/types";

const POLL_INTERVAL_MS = 2000;
// Same width as Tailwind's "md": below it the sidebar floats over the chat.
const WIDE_SCREEN_QUERY = "(min-width: 768px)";

function isWideScreen(): boolean {
  return window.matchMedia(WIDE_SCREEN_QUERY).matches;
}

export function Workspace({ rfpId }: { rfpId: number }) {
  const [rfp, setRfp] = useState<RfpDetail | null>(null);
  const [errorMessage, setErrorMessage] = useState("");
  // Open on wide screens, closed on phones. Nothing uses it before the RFP has loaded in the browser.
  const [isSidebarOpen, setIsSidebarOpen] = useState(() => typeof window === "undefined" || isWideScreen());
  // The question last clicked in the sidebar (highlighted there).
  const [activeQuestionId, setActiveQuestionId] = useState<number | null>(null);
  // A new object each time, so asking to scroll to the same card twice still works.
  const [focusRequest, setFocusRequest] = useState<{ questionId: number } | null>(null);

  const loadRfp = useCallback(async () => {
    try {
      const loadedRfp = await getRfp(rfpId);
      setRfp(loadedRfp);
      setErrorMessage("");
    } catch (error) {
      if (error instanceof Error) {
        setErrorMessage(error.message);
      }
    }
  }, [rfpId]);

  const chat = useChat(rfpId, rfp === null ? null : rfp.status, loadRfp);

  // Load when the page opens, and poll every 2 seconds while the backend is still working.
  const processing = rfp !== null && isProcessing(rfp.status);
  useEffect(() => {
    // setTimeout 0: load right away, but outside the effect body (React prefers that).
    const firstLoadTimer = setTimeout(loadRfp, 0);
    let pollTimer: ReturnType<typeof setInterval> | null = null;
    if (processing) {
      pollTimer = setInterval(loadRfp, POLL_INTERVAL_MS);
    }
    return () => {
      clearTimeout(firstLoadTimer);
      if (pollTimer !== null) {
        clearInterval(pollTimer);
      }
    };
  }, [processing, loadRfp]);

  // Cmd+B (Mac) or Ctrl+B (Windows) shows or hides the sidebar.
  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "b") {
        event.preventDefault();
        setIsSidebarOpen((wasOpen) => !wasOpen);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  // A question clicked in the sidebar (or "Go to question" in the export dialog) starts a short
  // conversation about it; its card appears under the assistant's reply. A second click just scrolls back.
  function openQuestion(questionId: number) {
    if (rfp === null) {
      return;
    }
    setActiveQuestionId(questionId);
    if (!isWideScreen()) {
      setIsSidebarOpen(false); // on phones the sidebar covers the chat
    }
    const alreadyInChat = chat.openedQuestions.some((opened) => opened.questionId === questionId);
    if (alreadyInChat) {
      setFocusRequest({ questionId });
      return;
    }
    if (isProcessing(rfp.status)) {
      toast.info("You can review questions when processing has finished.");
      return;
    }
    if (chat.isStreaming) {
      toast.info("Please wait until the current reply has finished.");
      return;
    }
    const question = rfp.questions.find((item) => item.id === questionId);
    if (question !== undefined) {
      chat.sendMessage(`Let's review question ${getQuestionLabel(question)}`, questionId);
    }
  }

  if (rfp === null) {
    return (
      <main className="flex h-dvh">
        {errorMessage !== "" ? (
          <div className="m-4 h-fit rounded-[14px] border border-destructive/20 bg-destructive/[0.08] p-4 text-sm text-destructive">
            {errorMessage}{" "}
            <Link href="/" className="underline">
              Back to all RFPs
            </Link>
          </div>
        ) : (
          <>
            <div className="hidden w-[300px] space-y-4 border-r bg-sidebar p-4 md:block">
              <Skeleton className="h-12 w-2/3" />
              <Skeleton className="h-24" />
              <Skeleton className="h-64" />
            </div>
            <div className="mx-auto w-full max-w-[760px] space-y-4 p-6">
              <Skeleton className="h-6 w-1/2" />
              <Skeleton className="h-64 rounded-[14px]" />
            </div>
          </>
        )}
      </main>
    );
  }

  return (
    <SourcePreviewProvider>
      {/* Opening an RFP from the dashboard: the workspace glides in smoothly. */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={PAGE_TRANSITION}
        className="flex h-dvh overflow-hidden bg-background"
      >
        <WorkspaceSidebar
          rfp={rfp}
          isOpen={isSidebarOpen}
          activeQuestionId={activeQuestionId}
          onSelectQuestion={openQuestion}
          onClose={() => setIsSidebarOpen(false)}
        />
        <div className="flex min-w-0 flex-1 flex-col">
          <WorkspaceTopBar
            rfp={rfp}
            isSidebarOpen={isSidebarOpen}
            onToggleSidebar={() => setIsSidebarOpen(!isSidebarOpen)}
            onGoToQuestion={openQuestion}
          />
          <ChatPanel rfp={rfp} chat={chat} onRfpChanged={loadRfp} focusRequest={focusRequest} />
        </div>
      </motion.div>
    </SourcePreviewProvider>
  );
}
