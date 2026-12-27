import { useId } from "react";

import { cn } from "@/lib/cn";

/**
 * PLACEHOLDER - abstract on-brand artwork used until approved real Academy
 * images are provided. It depicts no people, places, results or claims.
 * Marked with data-placeholder="true" so every use can be found and replaced.
 */
export function PlaceholderVisual({ className }: { className?: string }) {
  const uid = useId().replace(/:/g, "");
  const glow = `pv-glow-${uid}`;
  const grid = `pv-grid-${uid}`;
  return (
    <div
      data-placeholder="true"
      aria-hidden="true"
      className={cn("relative aspect-[4/3] overflow-hidden rounded-panel bg-brand-gradient", className)}
    >
      <svg viewBox="0 0 400 300" className="absolute inset-0 size-full" preserveAspectRatio="xMidYMid slice">
        <defs>
          <radialGradient id={glow} cx="70%" cy="30%" r="60%">
            <stop offset="0%" stopColor="#E3C27A" stopOpacity="0.45" />
            <stop offset="100%" stopColor="#E3C27A" stopOpacity="0" />
          </radialGradient>
          <pattern id={grid} width="24" height="24" patternUnits="userSpaceOnUse">
            <path d="M24 0H0V24" fill="none" stroke="#FFFFFF" strokeOpacity="0.07" />
          </pattern>
        </defs>
        <rect width="400" height="300" fill={`url(#${grid})`} />
        <rect width="400" height="300" fill={`url(#${glow})`} />
        <circle cx="280" cy="110" r="70" fill="none" stroke="#C49A42" strokeOpacity="0.7" strokeWidth="1.5" />
        <circle cx="280" cy="110" r="44" fill="none" stroke="#FFFFFF" strokeOpacity="0.25" />
        <path d="M60 230 L160 120 L240 230 Z" fill="none" stroke="#FFFFFF" strokeOpacity="0.35" strokeWidth="1.5" />
        <path d="M40 250 H360" stroke="#C49A42" strokeOpacity="0.5" />
        <text x="96" y="92" fill="#FFFFFF" fillOpacity="0.3" fontSize="28" fontFamily="serif">
          π
        </text>
      </svg>
    </div>
  );
}
