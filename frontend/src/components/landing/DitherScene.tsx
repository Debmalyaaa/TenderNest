"use client";

import { Dithering } from "@paper-design/shaders-react";
import { useReducedMotion } from "motion/react";
import { useTheme } from "next-themes";

// The hero's backdrop: a slow, pixel-dithered field in pilot cobalt (shaders.paper.design).
// Pixels on purpose: it matches Pilot, the pixel-art mascot.
export function DitherScene({ children }: { children: React.ReactNode }) {
  const { resolvedTheme } = useTheme();
  const reduceMotion = useReducedMotion();
  const isDark = resolvedTheme === "dark";

  return (
    <div className="relative isolate overflow-hidden rounded-[20px] bg-[#2f48c0] dark:bg-[#141c40]">
      <Dithering
        className="absolute inset-0 -z-10"
        style={{ width: "100%", height: "100%" }}
        colorBack={isDark ? "#141c40" : "#2f48c0"}
        colorFront={isDark ? "#22337a" : "#4a68e3"}
        shape="warp"
        type="4x4"
        size={3}
        speed={reduceMotion ? 0 : 0.18}
      />
      {children}
    </div>
  );
}
