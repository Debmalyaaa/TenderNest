"use client";

import { useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion } from "motion/react";
import { ArrowLeft, FileText } from "lucide-react";

import { ClientMonogram } from "@/components/common/ClientMonogram";
import { RfpStatusBadge } from "@/components/common/RfpStatusBadge";
import { ThemeToggle } from "@/components/common/ThemeToggle";
import { SidebarQuestionButton } from "@/components/workspace/SidebarQuestionButton";
import { AnimatedCounter } from "@/components/ui/animated-counter";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { capitalize } from "@/lib/labels";
import { EASE_SMOOTH } from "@/lib/motion";
import { cn } from "@/lib/utils";
import type { Question, QuestionStatus, RfpDetail } from "@/lib/types";

export const SIDEBAR_WIDTH = 300;

// The question filters. An empty statuses list means every question.
const QUESTION_TABS: { value: string; label: string; statuses: QuestionStatus[]; dotColor: string }[] = [
  { value: "needs_review", label: "Needs review", statuses: ["needs_review"], dotColor: "bg-amber-500" },
  { value: "done_by_ai", label: "Done by AI", statuses: ["done_by_ai"], dotColor: "bg-sky-500" },
  {
    value: "resolved",
    label: "Resolved",
    statuses: ["approved", "edited_and_approved", "rejected"],
    dotColor: "bg-emerald-500",
  },
  { value: "all", label: "All", statuses: [], dotColor: "bg-muted-foreground/40" },
];

// The questions one filter shows, in document order. Filtering happens here only: no request to the server.
function getTabQuestions(questions: Question[], statuses: QuestionStatus[]): Question[] {
  let tabQuestions = questions;
  if (statuses.length > 0) {
    tabQuestions = questions.filter((question) => statuses.includes(question.status));
  }
  return [...tabQuestions].sort((first, second) => first.id - second.id);
}

interface WorkspaceSidebarProps {
  rfp: RfpDetail;
  isOpen: boolean;
  activeQuestionId: number | null;
  onSelectQuestion: (questionId: number) => void;
  onClose: () => void;
}

export function WorkspaceSidebar({ rfp, isOpen, activeQuestionId, onSelectQuestion, onClose }: WorkspaceSidebarProps) {
  const [selectedTab, setSelectedTab] = useState(rfp.counts.needs_review > 0 ? "needs_review" : "all");

  return (
    <>
      {/* On phones the sidebar floats over the chat; tapping the dimmed area closes it. */}
      <AnimatePresence>
        {isOpen ? (
          <motion.div
            aria-hidden
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 z-30 bg-black/25 backdrop-blur-[2px] md:hidden"
          />
        ) : null}
      </AnimatePresence>

      <motion.aside
        id="workspace-sidebar"
        aria-label="RFP and its questions"
        initial={false}
        animate={{ width: isOpen ? SIDEBAR_WIDTH : 0 }}
        transition={{ duration: 0.42, ease: EASE_SMOOTH }}
        // inert: a closed sidebar cannot be reached with the keyboard.
        inert={!isOpen}
        className={cn(
          "fixed inset-y-0 left-0 z-40 shrink-0 overflow-hidden bg-sidebar text-sidebar-foreground md:relative md:z-auto",
          isOpen && "border-r border-sidebar-border",
        )}
      >
        <motion.div
          initial={false}
          animate={{ opacity: isOpen ? 1 : 0 }}
          transition={{ duration: isOpen ? 0.36 : 0.2, ease: EASE_SMOOTH, delay: isOpen ? 0.08 : 0 }}
          className="flex h-full flex-col"
          style={{ width: SIDEBAR_WIDTH }}
        >
          <div className="px-4 pt-4">
            <Link
              href="/"
              className="inline-flex items-center gap-1.5 rounded-md text-sm text-muted-foreground transition-colors outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <ArrowLeft className="size-4" />
              All RFPs
            </Link>
          </div>

          {/* The client's "branding": monogram, name, industry, file and status. */}
          <div className="space-y-3 px-4 pt-5 pb-4">
            <div className="flex items-center gap-3">
              <ClientMonogram clientName={rfp.client_name} className="size-12 text-lg" />
              <div className="min-w-0">
                <h2 className="truncate text-lg leading-tight font-medium tracking-[-0.015em]">{rfp.client_name}</h2>
                <p className="text-sm text-muted-foreground">
                  {capitalize(rfp.client_industry || "other")} · <span className="font-mono text-xs">v{rfp.version}</span>
                </p>
              </div>
            </div>
            <p className="flex items-center gap-1.5 font-mono text-xs text-muted-foreground">
              <FileText className="size-3.5 shrink-0" />
              <span className="truncate">{rfp.file_name}</span>
            </p>
            <RfpStatusBadge status={rfp.status} />
          </div>

          {/* Each count is also a filter: click it (or use the arrow keys) to list those questions below. */}
          <Tabs
            value={selectedTab}
            onValueChange={(value) => setSelectedTab(String(value))}
            className="min-h-0 flex-1 gap-3"
          >
            <TabsList aria-label="Filter questions" className="mx-4 grid w-auto grid-cols-2 gap-2 bg-transparent p-0 group-data-horizontal/tabs:h-auto">
              {QUESTION_TABS.map((tab) => (
                <TabsTrigger
                  key={tab.value}
                  value={tab.value}
                  className="h-auto min-h-14 flex-col items-start justify-start gap-0.5 rounded-[10px] border-sidebar-border bg-card/60 px-3 py-2 text-left hover:border-foreground/20 hover:bg-card data-active:border-primary/50 data-active:bg-card data-active:shadow-card"
                >
                  <span className="flex items-center gap-1.5 text-xs font-normal text-muted-foreground">
                    <span aria-hidden className={cn("size-1.5 rounded-full", tab.dotColor)} />
                    {tab.label}
                  </span>
                  <AnimatedCounter
                    value={getTabQuestions(rfp.questions, tab.statuses).length}
                    className="font-mono text-lg font-normal text-foreground tabular-nums"
                  />
                </TabsTrigger>
              ))}
            </TabsList>
            {QUESTION_TABS.map((tab) => {
              const tabQuestions = getTabQuestions(rfp.questions, tab.statuses);
              return (
                <TabsContent key={tab.value} value={tab.value} className="min-h-0 overflow-y-auto px-2 pb-2">
                  {tabQuestions.length === 0 ? (
                    <p className="px-3 py-6 text-center text-xs text-muted-foreground">Nothing here.</p>
                  ) : null}
                  {tabQuestions.map((question) => (
                    <SidebarQuestionButton
                      key={question.id}
                      question={question}
                      isActive={question.id === activeQuestionId}
                      onSelect={onSelectQuestion}
                    />
                  ))}
                </TabsContent>
              );
            })}
          </Tabs>

          <div className="flex items-center justify-between border-t border-sidebar-border px-3 py-2">
            <ThemeToggle />
            <span className="flex items-center gap-1 text-[11px] text-muted-foreground">
              <kbd className="rounded-[4px] border bg-background/70 px-1 py-0.5 font-mono text-[10px] leading-none">⌘B</kbd>
              <span>/</span>
              <kbd className="rounded-[4px] border bg-background/70 px-1 py-0.5 font-mono text-[10px] leading-none">Ctrl+B</kbd>
              <span>to hide</span>
            </span>
          </div>
        </motion.div>
      </motion.aside>
    </>
  );
}
