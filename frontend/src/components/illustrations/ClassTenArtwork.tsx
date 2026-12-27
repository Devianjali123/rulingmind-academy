import { useId, type CSSProperties } from "react";

import { PauseOffscreen } from "@/components/motion/PauseOffscreen";
import { cn } from "@/lib/cn";

/**
 * Abstract "Class 10" composition for /class-10: a large 10 inside orbit
 * rings with maths and science marks. Decorative (aria-hidden). The orbit
 * rotates slowly, pauses off-screen, and stops in lite / reduced modes.
 */
export function ClassTenArtwork({ className }: { className?: string }) {
  const uid = useId().replace(/:/g, "");
  const bg = `c10-bg-${uid}`;
  const glow = `c10-glow-${uid}`;
  const num = `c10-num-${uid}`;

  return (
    <PauseOffscreen aria-hidden="true" data-placeholder="true" className={cn("relative", className)}>
      <svg viewBox="0 0 400 320" className="block h-auto w-full" role="presentation">
        <defs>
          <linearGradient id={bg} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#163A74" />
            <stop offset="100%" stopColor="#0A1833" />
          </linearGradient>
          <radialGradient id={glow} cx="50%" cy="48%" r="50%">
            <stop offset="0%" stopColor="#E3C27A" stopOpacity="0.35" />
            <stop offset="100%" stopColor="#E3C27A" stopOpacity="0" />
          </radialGradient>
          <linearGradient id={num} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#E3C27A" />
            <stop offset="100%" stopColor="#C49A42" />
          </linearGradient>
        </defs>
        <rect x="1" y="1" width="398" height="318" rx="26" fill={`url(#${bg})`} />
        <rect x="1" y="1" width="398" height="318" rx="26" fill={`url(#${glow})`} />
        <rect x="1" y="1" width="398" height="318" rx="26" fill="none" stroke="#FFFFFF" strokeOpacity="0.12" />

        <g transform="translate(200 160)">
          <circle r="118" fill="none" stroke="#FFFFFF" strokeOpacity="0.12" />
          <g className="spin-slow" style={{ "--spin-duration": "70s" } as CSSProperties}>
            <circle r="96" fill="none" stroke="#C49A42" strokeOpacity="0.55" strokeDasharray="2 9" strokeLinecap="round" />
            <circle cx="96" cy="0" r="5" fill="#E3C27A" />
            <circle cx="-68" cy="-68" r="3.5" fill="#FFFFFF" />
          </g>
          <circle r="66" fill="#FFFFFF" fillOpacity="0.04" stroke="#FFFFFF" strokeOpacity="0.25" />
          <text y="30" textAnchor="middle" fill={`url(#${num})`} fontSize="92" fontWeight="700" fontFamily="Georgia, serif">
            10
          </text>
        </g>

        {/* Corner marks: maths (left) and science (right) */}
        <text x="34" y="64" fill="#FFFFFF" fillOpacity="0.5" fontSize="26" fontFamily="Georgia, serif">π</text>
        <text x="30" y="286" fill="#FFFFFF" fillOpacity="0.45" fontSize="20" fontFamily="Georgia, serif" fontStyle="italic">x²</text>
        <g transform="translate(352 58)" fill="none" stroke="#FFFFFF" strokeOpacity="0.5" strokeWidth="1.4">
          <ellipse rx="18" ry="7" />
          <ellipse rx="18" ry="7" transform="rotate(60)" />
          <ellipse rx="18" ry="7" transform="rotate(-60)" />
        </g>
        <path d="M352 262 v18 l-12 22 h24 l-12 -22" fill="none" stroke="#E3C27A" strokeOpacity="0.7" strokeWidth="1.5" strokeLinejoin="round" />
      </svg>
    </PauseOffscreen>
  );
}
