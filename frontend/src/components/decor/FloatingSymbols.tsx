import type { CSSProperties } from "react";

import { PauseOffscreen } from "@/components/motion/PauseOffscreen";
import { cn } from "@/lib/cn";

/**
 * Slowly floating maths/science symbols behind a hero (decorative only).
 * - CSS transform animation; a few symbols, no canvas, no particles.
 * - Hidden below md, in lite mode and with reduced motion (.decor-optional).
 * - Paused while off-screen (PauseOffscreen).
 */
const symbols = [
  { glyph: "π", className: "top-[14%] left-[4%] text-5xl", delay: "0s", duration: "9s" },
  { glyph: "√x", className: "bottom-[14%] left-[2%] text-3xl", delay: "-3s", duration: "11s" },
  { glyph: "Σ", className: "top-[10%] right-[46%] text-4xl", delay: "-6s", duration: "10s" },
  { glyph: "H₂O", className: "bottom-[8%] right-[48%] text-2xl", delay: "-2s", duration: "12s" },
] as const;

export function FloatingSymbols({ className }: { className?: string }) {
  return (
    <PauseOffscreen
      aria-hidden="true"
      className={cn("decor-optional pointer-events-none absolute inset-0 -z-10 hidden md:block", className)}
    >
      {symbols.map((symbol) => (
        <span
          key={symbol.glyph}
          className={cn("float-symbol absolute font-display text-white/15 select-none", symbol.className)}
          style={{ "--float-delay": symbol.delay, "--float-duration": symbol.duration } as CSSProperties}
        >
          {symbol.glyph}
        </span>
      ))}
    </PauseOffscreen>
  );
}
