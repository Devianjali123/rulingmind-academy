import { useId, type CSSProperties } from "react";

import { PauseOffscreen } from "@/components/motion/PauseOffscreen";
import { cn } from "@/lib/cn";

/**
 * /subjects/mathematics hero: a light graph-paper sheet with axes, a curve,
 * a right triangle and a compass arc. Decorative; it does not describe
 * syllabus content.
 */
export function MathematicsArtwork({ className }: { className?: string }) {
  const uid = useId().replace(/:/g, "");
  const grid = `ma-grid-${uid}`;
  const sheet = `ma-sheet-${uid}`;

  return (
    <PauseOffscreen aria-hidden="true" className={cn("relative", className)}>
      <svg viewBox="0 0 400 320" className="block h-auto w-full" role="presentation">
        <defs>
          <pattern id={grid} width="20" height="20" patternUnits="userSpaceOnUse">
            <path d="M20 0H0V20" fill="none" stroke="#10264D" strokeOpacity="0.08" />
          </pattern>
          <linearGradient id={sheet} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#FFFFFF" />
            <stop offset="100%" stopColor="#EEF3FB" />
          </linearGradient>
        </defs>
        <rect x="1" y="1" width="398" height="318" rx="26" fill={`url(#${sheet})`} />
        <rect x="1" y="1" width="398" height="318" rx="26" fill={`url(#${grid})`} />
        <rect x="1" y="1" width="398" height="318" rx="26" fill="none" stroke="#10264D" strokeOpacity="0.1" />

        {/* Axes */}
        <path d="M40 220 H368 M120 290 V36" stroke="#10264D" strokeOpacity="0.55" strokeWidth="1.5" />
        <path d="M362 215 l6 5 -6 5 M115 42 l5 -6 5 6" fill="none" stroke="#10264D" strokeOpacity="0.55" strokeWidth="1.5" />

        {/* Curve */}
        <path d="M60 70 Q 170 380 290 60" fill="none" stroke="#1E4FA3" strokeWidth="3" strokeLinecap="round" />
        <circle cx="175" cy="218" r="5" fill="#1E4FA3" />

        {/* Right triangle */}
        <path d="M232 268 H332 V188 Z" fill="#C49A42" fillOpacity="0.14" stroke="#C49A42" strokeWidth="2" strokeLinejoin="round" />
        <path d="M320 268 V256 H332" fill="none" stroke="#C49A42" strokeWidth="1.5" />
        <path d="M258 268 A 26 26 0 0 0 253 252" fill="none" stroke="#10264D" strokeOpacity="0.6" strokeWidth="1.5" />

        {/* Compass arc */}
        <path d="M300 70 A 46 46 0 0 1 352 120" fill="none" stroke="#10264D" strokeOpacity="0.35" strokeDasharray="3 5" />

        <g className="float-symbol" style={{ "--float-duration": "9s" } as CSSProperties}>
          <text x="300" y="58" fill="#C49A42" fontSize="30" fontFamily="Georgia, serif">π</text>
        </g>
        <g className="float-symbol" style={{ "--float-duration": "11s", "--float-delay": "-4s" } as CSSProperties}>
          <text x="46" y="292" fill="#10264D" fillOpacity="0.5" fontSize="20" fontStyle="italic" fontFamily="Georgia, serif">
            a² + b² = c²
          </text>
        </g>
        <text x="58" y="56" fill="#1E4FA3" fillOpacity="0.8" fontSize="18" fontStyle="italic" fontFamily="Georgia, serif">
          y = x²
        </text>
      </svg>
    </PauseOffscreen>
  );
}
