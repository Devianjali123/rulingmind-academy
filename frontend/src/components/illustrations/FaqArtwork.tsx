import { useId, type CSSProperties } from "react";

import { PauseOffscreen } from "@/components/motion/PauseOffscreen";
import { cn } from "@/lib/cn";

/**
 * /faq hero: a question bubble and an answer bubble with a stack of
 * collapsed accordion rows. Decorative.
 */
export function FaqArtwork({ className }: { className?: string }) {
  const uid = useId().replace(/:/g, "");
  const bg = `fq-bg-${uid}`;
  const gold = `fq-gold-${uid}`;

  return (
    <PauseOffscreen aria-hidden="true" className={cn("relative", className)}>
      <svg viewBox="0 0 400 320" className="block h-auto w-full" role="presentation">
        <defs>
          <linearGradient id={bg} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#163A74" />
            <stop offset="100%" stopColor="#0A1833" />
          </linearGradient>
          <linearGradient id={gold} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#E3C27A" />
            <stop offset="100%" stopColor="#C49A42" />
          </linearGradient>
        </defs>
        <rect x="1" y="1" width="398" height="318" rx="26" fill={`url(#${bg})`} />
        <rect x="1" y="1" width="398" height="318" rx="26" fill="none" stroke="#FFFFFF" strokeOpacity="0.12" />

        {/* Accordion rows */}
        {[180, 218, 256].map((y, index) => (
          <g key={y}>
            <rect x="40" y={y} width="320" height="28" rx="10" fill="#FFFFFF" fillOpacity={index === 0 ? 0.16 : 0.07} />
            <rect x="56" y={y + 11} width={index === 0 ? 150 : 120 + index * 20} height="6" rx="3" fill="#FFFFFF" fillOpacity="0.5" />
            <path
              d={`M336 ${y + 10} l5 5 5 -5`}
              fill="none"
              stroke="#E3C27A"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              transform={index === 0 ? `rotate(180 341 ${y + 14})` : undefined}
            />
          </g>
        ))}

        {/* Question bubble */}
        <g transform="translate(120 92)">
          <g className="float-symbol" style={{ "--float-duration": "8s" } as CSSProperties}>
            <path d="M-56 -40 h112 a14 14 0 0 1 14 14 v44 a14 14 0 0 1 -14 14 h-78 l-20 18 v-18 h-14 a14 14 0 0 1 -14 -14 v-44 a14 14 0 0 1 14 -14z" fill={`url(#${gold})`} />
            <text y="16" textAnchor="middle" fill="#10264D" fontSize="48" fontWeight="700" fontFamily="Georgia, serif">?</text>
          </g>
        </g>

        {/* Answer bubble */}
        <g transform="translate(282 104)">
          <g className="float-symbol" style={{ "--float-duration": "9s", "--float-delay": "-3s" } as CSSProperties}>
            <path d="M-60 -34 h120 a14 14 0 0 1 14 14 v36 a14 14 0 0 1 -14 14 h-14 v16 l-18 -16 h-88 a14 14 0 0 1 -14 -14 v-36 a14 14 0 0 1 14 -14z" fill="#FFFFFF" />
            <rect x="-48" y="-16" width="96" height="7" rx="3.5" fill="#10264D" fillOpacity="0.7" />
            <rect x="-48" y="0" width="70" height="7" rx="3.5" fill="#10264D" fillOpacity="0.35" />
            <circle cx="40" cy="4" r="9" fill="#10264D" />
            <path d="M36 4 l3 3 5 -6" fill="none" stroke="#E3C27A" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </g>
        </g>
      </svg>
    </PauseOffscreen>
  );
}
