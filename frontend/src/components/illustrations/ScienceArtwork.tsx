import { useId, type CSSProperties } from "react";

import { PauseOffscreen } from "@/components/motion/PauseOffscreen";
import { cn } from "@/lib/cn";

/**
 * /subjects/science hero: an atom with slowly turning orbits, a flask, a
 * wave and a leaf on a dark "lab" panel. Decorative; it does not describe
 * syllabus content.
 */
export function ScienceArtwork({ className }: { className?: string }) {
  const uid = useId().replace(/:/g, "");
  const bg = `sc-bg-${uid}`;
  const glow = `sc-glow-${uid}`;
  const liquid = `sc-liquid-${uid}`;

  return (
    <PauseOffscreen aria-hidden="true" className={cn("relative", className)}>
      <svg viewBox="0 0 400 320" className="block h-auto w-full" role="presentation">
        <defs>
          <linearGradient id={bg} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#0A1833" />
            <stop offset="100%" stopColor="#1E4FA3" />
          </linearGradient>
          <radialGradient id={glow} cx="36%" cy="44%" r="45%">
            <stop offset="0%" stopColor="#E3C27A" stopOpacity="0.32" />
            <stop offset="100%" stopColor="#E3C27A" stopOpacity="0" />
          </radialGradient>
          <linearGradient id={liquid} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#E3C27A" />
            <stop offset="100%" stopColor="#C49A42" />
          </linearGradient>
        </defs>
        <rect x="1" y="1" width="398" height="318" rx="26" fill={`url(#${bg})`} />
        <rect x="1" y="1" width="398" height="318" rx="26" fill={`url(#${glow})`} />
        <rect x="1" y="1" width="398" height="318" rx="26" fill="none" stroke="#FFFFFF" strokeOpacity="0.12" />

        {/* Atom */}
        <g transform="translate(146 140)">
          {[0, 60, -60].map((angle, index) => (
            <g key={angle} transform={`rotate(${angle})`}>
              <g className="spin-slow" style={{ "--spin-duration": `${36 + index * 12}s` } as CSSProperties}>
                <ellipse rx="92" ry="32" fill="none" stroke="#FFFFFF" strokeOpacity="0.35" strokeWidth="1.4" />
                <circle cx="92" cy="0" r="5" fill="#E3C27A" />
              </g>
            </g>
          ))}
          <circle r="16" fill={`url(#${liquid})`} />
          <circle r="28" fill="#E3C27A" fillOpacity="0.12" />
        </g>

        {/* Flask */}
        <g transform="translate(300 150)" strokeLinejoin="round">
          <path d="M-14 -50 V-12 L-46 52 Q-50 62 -38 62 H38 Q50 62 46 52 L14 -12 V-50" fill="#FFFFFF" fillOpacity="0.06" stroke="#FFFFFF" strokeOpacity="0.6" strokeWidth="1.8" />
          <path d="M-30 22 H30 L44 52 Q47 60 38 60 H-38 Q-47 60 -44 52 Z" fill={`url(#${liquid})`} fillOpacity="0.85" />
          <path d="M-20 -50 H20" stroke="#FFFFFF" strokeOpacity="0.6" strokeWidth="1.8" strokeLinecap="round" />
          <g className="float-symbol" style={{ "--float-duration": "6s" } as CSSProperties}>
            <circle cx="-6" cy="10" r="4" fill="none" stroke="#E3C27A" />
            <circle cx="8" cy="-4" r="3" fill="none" stroke="#E3C27A" strokeOpacity="0.7" />
          </g>
        </g>

        {/* Wave */}
        <path
          d="M40 272 q 20 -24 40 0 t 40 0 t 40 0 t 40 0 t 40 0"
          fill="none"
          stroke="#E3C27A"
          strokeOpacity="0.7"
          strokeWidth="2"
          strokeLinecap="round"
        />

        {/* Leaf */}
        <g transform="translate(330 264) rotate(-30)">
          <path d="M0 -22 Q 18 0 0 22 Q -18 0 0 -22 Z" fill="#FFFFFF" fillOpacity="0.12" stroke="#FFFFFF" strokeOpacity="0.55" strokeWidth="1.4" />
          <path d="M0 -18 V20" stroke="#FFFFFF" strokeOpacity="0.55" strokeWidth="1.2" />
        </g>
      </svg>
    </PauseOffscreen>
  );
}
