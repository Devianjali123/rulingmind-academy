import { useId, type CSSProperties } from "react";

import { PauseOffscreen } from "@/components/motion/PauseOffscreen";
import { cn } from "@/lib/cn";

/**
 * /faculty hero: a lectern with an open book and a chalkboard of maths and
 * science marks. No people, faces or photographs. Decorative.
 */
export function FacultyArtwork({ className }: { className?: string }) {
  const uid = useId().replace(/:/g, "");
  const bg = `fc-bg-${uid}`;
  const gold = `fc-gold-${uid}`;

  return (
    <PauseOffscreen aria-hidden="true" className={cn("relative", className)}>
      <svg viewBox="0 0 400 320" className="block h-auto w-full" role="presentation">
        <defs>
          <linearGradient id={bg} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#1E4FA3" />
            <stop offset="100%" stopColor="#0A1833" />
          </linearGradient>
          <linearGradient id={gold} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#E3C27A" />
            <stop offset="100%" stopColor="#C49A42" />
          </linearGradient>
        </defs>
        <rect x="1" y="1" width="398" height="318" rx="26" fill={`url(#${bg})`} />
        <rect x="1" y="1" width="398" height="318" rx="26" fill="none" stroke="#FFFFFF" strokeOpacity="0.12" />

        {/* Chalkboard */}
        <rect x="40" y="40" width="320" height="140" rx="14" fill="#0A1833" stroke="#FFFFFF" strokeOpacity="0.25" />
        <text x="66" y="92" fill="#FFFFFF" fillOpacity="0.75" fontSize="22" fontStyle="italic" fontFamily="Georgia, serif">sin²θ + cos²θ = 1</text>
        <path d="M66 140 Q 110 100 150 140 T 234 140" fill="none" stroke="#E3C27A" strokeOpacity="0.8" strokeWidth="2" />
        <g transform="translate(300 128)">
          <g className="spin-slow" style={{ "--spin-duration": "40s" } as CSSProperties}>
            <ellipse rx="30" ry="11" fill="none" stroke="#FFFFFF" strokeOpacity="0.55" />
            <ellipse rx="30" ry="11" transform="rotate(60)" fill="none" stroke="#FFFFFF" strokeOpacity="0.55" />
            <ellipse rx="30" ry="11" transform="rotate(-60)" fill="none" stroke="#FFFFFF" strokeOpacity="0.55" />
          </g>
          <circle r="5" fill="#E3C27A" />
        </g>

        {/* Lectern */}
        <path d="M150 220 L250 220 L238 300 L162 300 Z" fill="#FFFFFF" fillOpacity="0.1" stroke="#FFFFFF" strokeOpacity="0.3" />
        <path d="M128 212 L272 212 L262 226 L138 226 Z" fill={`url(#${gold})`} />

        {/* Open book */}
        <g transform="translate(200 206)">
          <path d="M0 0 C -20 -12 -46 -12 -62 -6 V-2 C -46 -8 -20 -8 0 4 Z" fill="#FFFFFF" />
          <path d="M0 0 C 20 -12 46 -12 62 -6 V-2 C 46 -8 20 -8 0 4 Z" fill="#FFFFFF" fillOpacity="0.85" />
          <path d="M-56 -4 C -40 -10 -20 -10 -4 -2" fill="none" stroke="#10264D" strokeOpacity="0.4" />
          <path d="M56 -4 C 40 -10 20 -10 4 -2" fill="none" stroke="#10264D" strokeOpacity="0.4" />
        </g>

        {/* Mortarboard */}
        <g transform="translate(84 252)">
          <g className="float-symbol" style={{ "--float-duration": "8s" } as CSSProperties}>
            <path d="M0 -14 L30 -2 L0 10 L-30 -2 Z" fill={`url(#${gold})`} />
            <path d="M-16 4 V14 C -8 20 8 20 16 14 V4" fill="none" stroke="#E3C27A" strokeWidth="2" />
            <path d="M24 0 V18" stroke="#E3C27A" strokeWidth="1.6" />
          </g>
        </g>
      </svg>
    </PauseOffscreen>
  );
}
