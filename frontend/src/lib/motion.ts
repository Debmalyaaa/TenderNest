// Shared motion language: calm, unhurried ease-out curves so transitions glide instead of snapping.
export const EASE_SMOOTH = [0.22, 1, 0.36, 1] as const;

export const PAGE_TRANSITION = {
  duration: 0.52,
  ease: EASE_SMOOTH,
} as const;

export const ITEM_TRANSITION = {
  duration: 0.48,
  ease: EASE_SMOOTH,
} as const;

export const UI_TRANSITION = {
  duration: 0.34,
  ease: EASE_SMOOTH,
} as const;
