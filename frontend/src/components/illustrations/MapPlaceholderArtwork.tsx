import { useId } from "react";

import { cn } from "@/lib/cn";

/**
 * Abstract map placeholder: soft grid, flowing contour lines and a dashed
 * pin with a question mark. It is NOT a map of any real place (decorative;
 * the page states that the location is awaiting approval).
 */
export function MapPlaceholderArtwork({ className }: { className?: string }) {
  const uid = useId().replace(/:/g, "");
  const bg = `mp-bg-${uid}`;
  const grid = `mp-grid-${uid}`;
  const glow = `mp-glow-${uid}`;
  return (
    <svg aria-hidden="true" viewBox="0 0 600 360" preserveAspectRatio="xMidYMid slice" className={cn("block h-full w-full", className)} role="presentation">
      <defs>
        <linearGradient id={bg} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#EEF3FB" />
          <stop offset="100%" stopColor="#F8F3E7" />
        </linearGradient>
        <pattern id={grid} width="28" height="28" patternUnits="userSpaceOnUse">
          <path d="M28 0H0V28" fill="none" stroke="#10264D" strokeOpacity="0.06" />
        </pattern>
        <radialGradient id={glow} cx="0.5" cy="0.5" r="0.5">
          <stop offset="0%" stopColor="#C49A42" stopOpacity="0.28" />
          <stop offset="100%" stopColor="#C49A42" stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect width="600" height="360" fill={`url(#${bg})`} />
      <rect width="600" height="360" fill={`url(#${grid})`} />
      <g fill="none" stroke="#1E4FA3" strokeOpacity="0.12" strokeWidth="1.5">
        <path d="M-20 90 C120 40 220 150 340 100 S540 40 640 90" />
        <path d="M-20 150 C110 110 230 210 350 160 S550 110 640 160" />
        <path d="M-20 250 C140 210 240 300 380 250 S560 210 640 260" />
        <path d="M-20 310 C150 280 260 350 400 310 S560 290 640 320" />
      </g>
      <g fill="none" stroke="#10264D" strokeOpacity="0.1" strokeWidth="10" strokeLinecap="round">
        <path d="M60 360 C120 260 180 220 300 200 S480 150 560 0" />
      </g>
      <circle cx="300" cy="180" r="120" fill={`url(#${glow})`} />
      <g className="float-gentle">
        <circle cx="300" cy="206" r="34" fill="none" stroke="#C49A42" strokeOpacity="0.6" strokeDasharray="5 6" />
        <path
          d="M300 120c-24 0-42 18-42 41 0 30 42 66 42 66s42-36 42-66c0-23-18-41-42-41Z"
          fill="#FFFFFF"
          stroke="#C49A42"
          strokeWidth="2"
          strokeDasharray="6 5"
        />
        <text x="300" y="172" textAnchor="middle" fill="#C49A42" fontSize="34" fontWeight="600" fontFamily="var(--font-display), serif">
          ?
        </text>
      </g>
    </svg>
  );
}
