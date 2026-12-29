"use client";

import { useEffect, useRef } from "react";
import { AnimatePresence, motion } from "motion/react";

import { Mascot } from "@/components/common/Mascot";
import { AssistantMessage } from "@/components/workspace/AssistantMessage";
import { ChatComposer } from "@/components/workspace/ChatComposer";
import { ProcessingSteps } from "@/components/workspace/ProcessingSteps";
import { QuestionCard } from "@/components/workspace/QuestionCard";
import { UserMessage } from "@/components/workspace/UserMessage";
import type { ChatState } from "@/components/workspace/useChat";
import { getQuestionLabel, isProcessing } from "@/lib/labels";
import { EASE_SMOOTH } from "@/lib/motion";
import type { RfpDetail } from "@/lib/types";

interface ChatPanelProps {
  rfp: RfpDetail;
  chat: ChatState;
  onRfpChanged: () => void;
  focusRequest: { questionId: number } | null;
}

// The conversation column: messages and question cards in the middle, the message box at the bottom.
export function ChatPanel({ rfp, chat, onRfpChanged, focusRequest }: ChatPanelProps) {
  const scrollAreaRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);
  // True while the user is at the bottom. If they scroll up to read, we stop pulling them down.
  const isFollowingRef = useRef(true);

  const processing = isProcessing(rfp.status);
  const welcomeMessage = chat.messages.find((message) => message.message_type === "welcome");
  const otherMessages = chat.messages.filter((message) => message.message_type !== "welcome");
  const openedQuestionIds = chat.openedQuestions.map((opened) => opened.questionId);
  // Questions waiting for a decision, except ones the user already opened in the conversation
  // (their card sits under the assistant's reply instead).
  const waitingQuestions = rfp.questions.filter(
    (question) => question.status === "needs_review" && !openedQuestionIds.includes(question.id),
  );

  // One card at a time: only the next waiting question is shown, with a short line built from data (no AI call).
  const nextQuestion = waitingQuestions.length > 0 ? waitingQuestions[0] : null;
  const decidedCount = rfp.questions.filter(
    (question) => question.status === "approved" || question.status === "edited_and_approved" || question.status === "rejected",
  ).length;
  const reviewTotal = decidedCount + rfp.questions.filter((question) => question.status === "needs_review").length;
  let nextQuestionIntro = "";
  if (nextQuestion !== null) {
    const opening = decidedCount === 0 ? "Let's start with" : "Done. Next up:";
    const topic = nextQuestion.category !== null ? nextQuestion.category.replace("_", " ") : "general";
    nextQuestionIntro = `${opening} **question ${getQuestionLabel(nextQuestion)}**, a ${topic} question. Question ${decidedCount + 1} of ${reviewTotal} to review.`;
  }

  function handleScroll() {
    const scrollArea = scrollAreaRef.current;
    if (scrollArea === null) {
      return;
    }
    const distanceFromBottom = scrollArea.scrollHeight - scrollArea.scrollTop - scrollArea.clientHeight;
    isFollowingRef.current = distanceFromBottom < 80;
  }

  // Whenever the conversation grows (new words, a card sliding in), stay at the bottom if following.
  // A ResizeObserver catches every kind of growth, so no list of things to watch is needed.
  useEffect(() => {
    const scrollArea = scrollAreaRef.current;
    const content = contentRef.current;
    if (scrollArea === null || content === null) {
      return;
    }
    const observer = new ResizeObserver(() => {
      if (isFollowingRef.current) {
        scrollArea.scrollTop = scrollArea.scrollHeight;
      }
    });
    observer.observe(content);
    return () => observer.disconnect();
  }, []);

  // Sending a message always brings the user back to the bottom.
  useEffect(() => {
    if (chat.isStreaming && scrollAreaRef.current !== null) {
      isFollowingRef.current = true;
      scrollAreaRef.current.scrollTop = scrollAreaRef.current.scrollHeight;
    }
  }, [chat.isStreaming]);

  function renderQuestionCard(questionId: number) {
    const question = rfp.questions.find((item) => item.id === questionId);
    if (question === undefined) {
      return null;
    }
    return (
      <QuestionCard
        key={`opened-${questionId}`}
        question={question}
        rfpVersion={rfp.version}
        onChanged={onRfpChanged}
        focusRequest={focusRequest}
      />
    );
  }

  // Messages and opened question cards, in the order they happened.
  const conversation = [];
  for (let messageCount = 0; messageCount <= otherMessages.length; messageCount++) {
    for (const opened of chat.openedQuestions) {
      if (opened.afterMessageCount === messageCount) {
        conversation.push(renderQuestionCard(opened.questionId));
      }
    }
    if (messageCount < otherMessages.length) {
      const message = otherMessages[messageCount];
      if (message.role === "user") {
        conversation.push(<UserMessage key={message.id} text={message.content} />);
      } else {
        // The newest reply keeps the "2 steps" summary it had while it was being written.
        const isNewestReply = messageCount === otherMessages.length - 1 && !chat.isStreaming;
        conversation.push(
          <AssistantMessage key={message.id} text={message.content} steps={isNewestReply ? chat.statusSteps : []} />,
        );
      }
    }
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div ref={scrollAreaRef} onScroll={handleScroll} className="min-h-0 flex-1 overflow-y-auto">
        <div ref={contentRef} className="mx-auto w-full max-w-[760px] space-y-8 px-4 pt-6 pb-10 sm:px-6">
          {processing ? (
            <div className="flex gap-3">
              <Mascot isThinking className="mt-0.5 size-7" />
              <div className="min-w-0 flex-1 space-y-4">
                <p className="text-[15px] leading-relaxed">
                  I am reading {rfp.file_name} for {rfp.client_name}. Answers will appear here soon.
                </p>
                <ProcessingSteps rfp={rfp} />
              </div>
            </div>
          ) : null}

          {rfp.status === "failed" ? (
            <div className="rounded-[14px] border border-destructive/20 bg-destructive/[0.08] p-4 text-sm text-destructive">
              <p className="font-medium">Processing failed</p>
              <p>{rfp.error_message || "Something went wrong while processing this file."}</p>
            </div>
          ) : null}

          {welcomeMessage ? <AssistantMessage text={welcomeMessage.content} /> : null}

          {/* mode="wait": the decided card leaves before the next one slides in. */}
          <AnimatePresence initial={false} mode="wait">
            {nextQuestion !== null ? (
              <motion.div
                key={`next-${nextQuestion.id}`}
                className="space-y-4"
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.46, ease: EASE_SMOOTH }}
                exit={{ opacity: 0, y: -8, transition: { duration: 0.24, ease: EASE_SMOOTH } }}
              >
                <AssistantMessage text={nextQuestionIntro} />
                <QuestionCard
                  question={nextQuestion}
                  rfpVersion={rfp.version}
                  onChanged={onRfpChanged}
                  focusRequest={focusRequest}
                />
              </motion.div>
            ) : null}
          </AnimatePresence>

          {conversation}

          {chat.isStreaming ? <UserMessage text={chat.pendingUserText} /> : null}
          {chat.isStreaming ? (
            <AssistantMessage
              text={chat.streamingText}
              isWorking
              statusText={chat.statusText}
              steps={chat.statusSteps}
            />
          ) : null}

          {chat.errorMessage !== "" ? (
            <p className="text-sm text-destructive">{chat.errorMessage}</p>
          ) : null}
        </div>
      </div>

      <div className="relative shrink-0 px-4 pb-4 sm:px-6">
        {/* A soft fade so messages slide under the message box instead of being cut off. */}
        <div className="pointer-events-none absolute inset-x-0 -top-8 h-8 bg-linear-to-t from-background to-transparent" />
        <div className="mx-auto w-full max-w-[760px] space-y-3">
          <ChatComposer
            disabled={chat.isStreaming || processing}
            placeholder={processing ? "Available when processing finishes" : "Ask why a question was flagged, or ask for a rewrite…"}
            onSend={(text) => chat.sendMessage(text, null)}
          />
          <p className="text-center text-[11px] text-muted-foreground">
            Pricing, legal and security answers always need a person
          </p>
        </div>
      </div>
    </div>
  );
}
