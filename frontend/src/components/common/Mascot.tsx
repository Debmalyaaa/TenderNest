import { cn } from "@/lib/utils";

// "Pilot", TenderNest's own pixel-art mascot: a small bot with goggles on its cap and a scarf.
// Each string is one row of 16 pixels. Letters pick the colour; "." is empty.
// "E" pixels are the eyes and "A" pixels the antenna light; they are drawn separately so CSS can animate them.
const PIXELS = [
  ".......AA.......",
  ".......KK.......",
  "....KKKKKKKK....",
  "...KCCCCCCCCK...",
  "..KCDGGDDGGDCK..",
  "..KWWWWWWWWWWK..",
  ".KKWEEWWWWEEWKK.",
  ".KCWEEWWWWEEWCK.",
  ".KKWWWWWWWWWWKK.",
  "..KWWWWKKWWWWK..",
  "..KWWWWWWWWWWK..",
  "...KKKKKKKKKK...",
  "....KCCCCCCK....",
  "...KCCCCCCCCK...",
  "...KKKKKKKKKK...",
  "................",
];

const COLORS: Record<string, string> = {
  K: "#171923", // ink outline
  E: "#171923", // eyes
  C: "#3a5bd9", // pilot cobalt, the brand accent
  A: "#f2b544", // antenna light, a warm signal lamp
  D: "#2a43a8", // deeper cobalt (goggle strap)
  G: "#dfe7ff", // goggle lenses
  W: "#ffffff", // face
};

interface MascotProps {
  // Idle: blinks now and then. Thinking: the eyes scan left and right and the antenna pulses.
  isThinking?: boolean;
  className?: string;
}

export function Mascot({ isThinking = false, className }: MascotProps) {
  const bodyPixels = [];
  const eyePixels = [];
  const antennaPixels = [];

  for (let row = 0; row < PIXELS.length; row++) {
    for (let column = 0; column < PIXELS[row].length; column++) {
      const letter = PIXELS[row][column];
      if (letter === ".") {
        continue;
      }
      const pixel = <rect key={`${row}-${column}`} x={column} y={row} width={1} height={1} fill={COLORS[letter]} />;
      if (letter === "E") {
        eyePixels.push(pixel);
      } else if (letter === "A") {
        antennaPixels.push(pixel);
      } else {
        bodyPixels.push(pixel);
      }
    }
  }

  return (
    <svg
      viewBox="0 0 16 16"
      aria-hidden
      // crispEdges keeps the pixels sharp instead of blurring their edges.
      shapeRendering="crispEdges"
      className={cn("size-8 shrink-0", isThinking ? "mascot-thinking" : "mascot-idle", className)}
    >
      {bodyPixels}
      <g className="mascot-antenna">{antennaPixels}</g>
      <g className="mascot-eyes">{eyePixels}</g>
    </svg>
  );
}
