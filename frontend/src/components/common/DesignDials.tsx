"use client";

import { useEffect, useState } from "react";
import { DialRoot, useDialKit } from "dialkit";
import "dialkit/styles.css";

// DialKit (dialkit.dev): a small panel, in development only, to tune the brand live.
// Each dial writes a CSS variable on <html>; globals.css reads them. Copy the values you like into globals.css.
export function DesignDials() {
  const [isDesktop, setIsDesktop] = useState(false);

  const dials = useDialKit("TenderNest theme", {
    accentHue: [264, 0, 360],
    radius: [10, 0, 20],
    paperWarmth: [0.006, 0, 0.03],
  });

  useEffect(() => {
    const media = window.matchMedia("(min-width: 1280px)");
    const sync = () => setIsDesktop(media.matches);
    sync();
    media.addEventListener("change", sync);
    return () => media.removeEventListener("change", sync);
  }, []);

  useEffect(() => {
    const root = document.documentElement.style;
    root.setProperty("--accent-hue", String(dials.accentHue));
    root.setProperty("--radius", `${dials.radius / 16}rem`);
    root.setProperty("--paper-chroma", String(dials.paperWarmth));
  }, [dials.accentHue, dials.radius, dials.paperWarmth]);

  return isDesktop ? <DialRoot defaultOpen={false} /> : null;
}
