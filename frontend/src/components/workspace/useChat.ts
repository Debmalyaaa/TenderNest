"use client";

import { useCallback, useEffect, useState } from "react";

import { useSmoothText } from "@/components/workspace/useSmoothText";

import { getChatMessages, sendChatMessage } from "@/lib/api";
import { isProcessing } from "@/lib/labels";
import type { ChatMessage, RfpStatus } from "@/lib/types";

// A question card shown in the chat, and how many chat messages came before it,
// so the card stays in its place between the messages.
export interface OpenedQuestion {
  questionId: number;
  afterMessageCount: number;
}

// What the chat remembers, plus the one action that sends a message.
export interface ChatState {
  messages: ChatMessage[];
  isStreaming: boolean;
  streamingText: string; // the part of the reply shown so far (revealed smoothly, see useSmoothText)
  statusText: string; // what the assistant is doing right now, e.g. "Searching the answer library…"
  statusSteps: string[]; // every step of the latest reply, shown as a small summary above it
  pendingUserText: string; // the user's message, shown at once before it is saved and reloaded
  errorMessage: string;
  openedQuestions: OpenedQuestion[];
  // With a questionId, that question's card is shown under the reply once the reply has finished.
  sendMessage: (text: string, questionId: number | null) => Promise<void>;
}

// Counts the messages that sit between question cards (the welcome message always stays on top).
function countChatMessages(messages: ChatMessage[]): number {
  return messages.filter((message) => message.message_type !== "welcome").length;
}

export function useChat(rfpId: number, rfpStatus: RfpStatus | null, onAnswerChanged: () => void): ChatState {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const smoothText = useSmoothText();
  const [statusText, setStatusText] = useState("");
  const [statusSteps, setStatusSteps] = useState<string[]>([]);
  const [pendingUserText, setPendingUserText] = useState("");
  const [errorMessage, setErrorMessage] = useState("");
  const [openedQuestions, setOpenedQuestions] = useState<OpenedQuestion[]>([]);

  // Returns the loaded messages too, so sendMessage knows where the new card goes.
  const loadMessages = useCallback(async (): Promise<ChatMessage[]> => {
    try {
      const loadedMessages = await getChatMessages(rfpId);
      setMessages(loadedMessages);
      return loadedMessages;
    } catch (error) {
      if (error instanceof Error) {
        setErrorMessage(error.message);
      }
      return [];
    }
  }, [rfpId]);

  // Load the history when the page opens, when processing finishes (the welcome
  // appears then) and when the RFP becomes completed (the completion message appears).
  useEffect(() => {
    const timer = setTimeout(loadMessages, 0);
    return () => clearTimeout(timer);
  }, [loadMessages, rfpStatus]);

  async function sendMessage(text: string, questionId: number | null) {
    const trimmedText = text.trim();
    if (trimmedText === "" || isStreaming || rfpStatus === null || isProcessing(rfpStatus)) {
      return;
    }
    setErrorMessage("");
    setPendingUserText(trimmedText);
    smoothText.reset();
    setStatusText("");
    setStatusSteps([]);
    setIsStreaming(true);
    try {
      const answerChanged = await sendChatMessage(
        rfpId,
        trimmedText,
        (token) => {
          setStatusText(""); // text is arriving, so the step is over
          smoothText.addText(token);
        },
        (status) => {
          setStatusText(status);
          // The same tool can report twice in a row; list it once.
          setStatusSteps((previousSteps) =>
            previousSteps[previousSteps.length - 1] === status ? previousSteps : [...previousSteps, status],
          );
        },
      );
      // Let the smooth reveal reach the last word before the saved message replaces it.
      await smoothText.finish();
      const savedMessages = await getChatMessages(rfpId);
      // No await from here to the end, so React swaps the live reply for the saved one in a single render.
      setMessages(savedMessages);
      if (questionId !== null) {
        const newCard = { questionId: questionId, afterMessageCount: countChatMessages(savedMessages) };
        setOpenedQuestions((previous) => [...previous, newCard]);
      }
      if (answerChanged) {
        onAnswerChanged();
      }
    } catch (error) {
      if (error instanceof Error) {
        setErrorMessage(error.message);
      }
    } finally {
      setIsStreaming(false);
      smoothText.reset();
      setStatusText("");
      setPendingUserText("");
    }
  }

  return {
    messages,
    isStreaming,
    streamingText: smoothText.shownText,
    statusText,
    statusSteps,
    pendingUserText,
    errorMessage,
    openedQuestions,
    sendMessage,
  };
}
