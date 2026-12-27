import { useId } from "react";

import { cn } from "@/lib/cn";

/**
 * Subject illustrations (abstract SVG, decorative). 16:10 artwork panels
 * for Mathematics and Science cards. No people, places or claims.
 */
export function SubjectArt({ subject, className }: { subject: "math" | "science"; className?: string }) {
  const uid = useId().replace(/:/g, "");
  const glow = `sa-glow-${uid}`;
  const grid = `sa-grid-${uid}`;

  return (
    <svg
      viewBox="0 0 480 300"
      aria-hidden="true"
      className={cn("block h-full w-full", className)}
      preserveAspectRatio="xMidYMid slice"
    >
      <defs>
        <radialGradient id={glow} cx={subject === "math" ? "78%" : "24%"} cy="30%" r="60%">
          <stop offset="0%" stopColor="#E3C27A" stopOpacity="0.4" />
          <stop offset="100%" stopColor="#E3C27A" stopOpacity="0" />
        </radialGradient>
        <pattern id={grid} width="24" height="24" patternUnits="userSpaceOnUse">
          <path d="M24 0H0V24" fill="none" stroke="#FFFFFF" strokeOpacity="0.06" />
        </pattern>
      </defs>
      <rect width="480" height="300" fill={`url(#${grid})`} />
      <rect width="480" height="300" fill={`url(#${glow})`} />
      {subject === "math" ? <MathScene /> : <ScienceScene />}
    </svg>
  );
}

function MathScene() {
  return (
    <g fill="none" strokeLinecap="round" strokeLinejoin="round">
      {/* Circle with inscribed triangle and radius */}
      <circle cx="150" cy="150" r="92" stroke="#FFFFFF" strokeOpacity="0.5" strokeWidth="1.6" />
      <path d="M150 58 L230 196 L70 196 Z" stroke="#E3C27A" strokeWidth="2" />
      <path d="M150 150 L230 196" stroke="#FFFFFF" strokeOpacity="0.5" strokeDasharray="4 5" />
      <circle cx="150" cy="150" r="4" fill="#E3C27A" stroke="none" />
      {/* Coordinate grid with straight line */}
      <path d="M290 230 H440 M300 240 V80" stroke="#FFFFFF" strokeOpacity="0.4" strokeWidth="1.4" />
      <path d="M306 216 L430 100" stroke="#C49A42" strokeWidth="2.4" />
      <circle cx="348" cy="177" r="4" fill="#FFFFFF" stroke="none" />
      <circle cx="400" cy="128" r="4" fill="#FFFFFF" stroke="none" />
      {/* Symbols */}
      <text x="326" y="70" fill="#FFFFFF" fillOpacity="0.75" stroke="none" fontSize="26" fontFamily="Georgia, serif" fontStyle="italic">
        y = mx + c
      </text>
      <text x="58" y="270" fill="#E3C27A" stroke="none" fontSize="30" fontFamily="Georgia, serif">
        π
      </text>
    </g>
  );
}

function ScienceScene() {
  return (
    <g fill="none" strokeLinecap="round" strokeLinejoin="round">
      {/* Conical flask */}
      <path d="M118 70 V128 L70 228 Q64 244 82 244 H200 Q218 244 212 228 L164 128 V70" stroke="#FFFFFF" strokeOpacity="0.65" strokeWidth="2" />
      <path d="M110 70 H172" stroke="#FFFFFF" strokeOpacity="0.65" strokeWidth="2" />
      <path d="M90 200 Q120 190 141 200 T192 200 L208 232 Q212 240 200 240 H82 Q70 240 74 232 Z" fill="#C49A42" fillOpacity="0.35" stroke="none" />
      <circle cx="128" cy="176" r="5" stroke="#E3C27A" strokeWidth="1.5" />
      <circle cx="150" cy="156" r="3.5" stroke="#E3C27A" strokeWidth="1.5" />
      {/* Simple circuit: cell, bulb */}
      <path d="M280 90 H430 V210 H280 Z" stroke="#FFFFFF" strokeOpacity="0.45" strokeWidth="1.6" />
      <rect x="334" y="86" width="26" height="8" fill="#163A74" stroke="none" />
      <path d="M340 78 V102 M352 84 V96" stroke="#E3C27A" strokeWidth="2.4" />
      <circle cx="430" cy="150" r="18" fill="#163A74" stroke="#E3C27A" strokeWidth="2" />
      <path d="M422 150 q4 -8 8 0 t8 0" stroke="#E3C27A" strokeWidth="1.6" />
      {/* Molecule */}
      <g stroke="#FFFFFF" strokeOpacity="0.6" strokeWidth="1.6">
        <path d="M330 250 L360 236 L390 250" />
        <circle cx="360" cy="236" r="10" fill="#C49A42" fillOpacity="0.5" />
        <circle cx="326" cy="252" r="6" />
        <circle cx="394" cy="252" r="6" />
      </g>
    </g>
  );
}
