"use client";

import { useEffect, useRef, useState } from "react";

// Normal pace: characters shown per frame (the browser draws about 60 frames a second).
const CHARACTERS_PER_FRAME = 2;
// When text is waiting, show at least this share of it each frame, so the reveal never lags far behind.
const CATCH_UP_SHARE = 1 / 20;
// After the reply has fully arrived, show the rest faster.
const FINISH_SHARE = 1 / 5;

export interface SmoothText {
  shownText: string;
  addText: (chunk: string) => void;
  // Resolves once everything received is on screen.
  finish: () => Promise<void>;
  reset: () => void;
}

// The model sends its reply in uneven bursts: half a sentence at once, then nothing.
// Instead of printing each burst as it lands, we keep everything received in receivedTextRef
// and reveal it a few characters per frame, so it reads like steady typing.
export function useSmoothText(): SmoothText {
  const [shownText, setShownText] = useState("");
  const receivedTextRef = useRef("");
  const shownLengthRef = useRef(0);
  const frameIdRef = useRef<number | null>(null);
  const isFinishingRef = useRef(false);
  const whenCaughtUpRef = useRef<(() => void) | null>(null);

  // Stop the loop if the page closes mid-reply.
  useEffect(() => {
    return () => {
      if (frameIdRef.current !== null) {
        cancelAnimationFrame(frameIdRef.current);
      }
    };
  }, []);

  // Runs once per frame while there is text waiting to be shown.
  function revealNextCharacters() {
    const waitingCount = receivedTextRef.current.length - shownLengthRef.current;
    if (waitingCount <= 0) {
      frameIdRef.current = null;
      if (whenCaughtUpRef.current !== null) {
        whenCaughtUpRef.current();
        whenCaughtUpRef.current = null;
      }
      return;
    }
    const share = isFinishingRef.current ? FINISH_SHARE : CATCH_UP_SHARE;
    const countThisFrame = Math.max(CHARACTERS_PER_FRAME, Math.ceil(waitingCount * share));
    shownLengthRef.current = Math.min(receivedTextRef.current.length, shownLengthRef.current + countThisFrame);
    setShownText(receivedTextRef.current.slice(0, shownLengthRef.current));
    frameIdRef.current = requestAnimationFrame(revealNextCharacters);
  }

  function addText(chunk: string) {
    receivedTextRef.current += chunk;
    // People who ask their system for less motion get the text at once.
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      shownLengthRef.current = receivedTextRef.current.length;
      setShownText(receivedTextRef.current);
      return;
    }
    if (frameIdRef.current === null) {
      frameIdRef.current = requestAnimationFrame(revealNextCharacters);
    }
  }

  function finish(): Promise<void> {
    isFinishingRef.current = true;
    return new Promise((resolve) => {
      if (frameIdRef.current === null) {
        resolve(); // nothing left to show
      } else {
        whenCaughtUpRef.current = resolve;
      }
    });
  }

  function reset() {
    if (frameIdRef.current !== null) {
      cancelAnimationFrame(frameIdRef.current);
      frameIdRef.current = null;
    }
    receivedTextRef.current = "";
    shownLengthRef.current = 0;
    isFinishingRef.current = false;
    whenCaughtUpRef.current = null;
    setShownText("");
  }

  return { shownText, addText, finish, reset };
}
