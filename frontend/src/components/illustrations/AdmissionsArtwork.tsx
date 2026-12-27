import { useId, type CSSProperties } from "react";

import { PauseOffscreen } from "@/components/motion/PauseOffscreen";
import { cn } from "@/lib/cn";

/**
 * /admissions hero: a clipboard checklist. The top rows are ticked
 * (confirmed); the lower rows are dashed (awaiting approval). Decorative.
 */
export function AdmissionsArtwork({ className }: { className?: string }) {
  const uid = useId().replace(/:/g, "");
  const bg = `ad-bg-${uid}`;
  const gold = `ad-gold-${uid}`;

  const rows = [
    { y: 112, done: true, w: 124 },
    { y: 150, done: true, w: 100 },
    { y: 188, done: true, w: 112 },
    { y: 226, done: false, w: 92 },
    { y: 264, done: false, w: 108 },
  ];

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
        <circle cx="330" cy="70" r="90" fill="#E3C27A" fillOpacity="0.08" />

        {/* Clipboard */}
        <rect x="104" y="64" width="192" height="236" rx="16" fill="#FFFFFF" />
        <rect x="160" y="50" width="80" height="28" rx="10" fill={`url(#${gold})`} />
        <circle cx="200" cy="58" r="4" fill="#10264D" />

        {rows.map((row) => (
          <g key={row.y}>
            {row.done ? (
              <>
                <circle cx="134" cy={row.y} r="11" fill="#10264D" />
                <path d={`M128 ${row.y} l4 4 8 -8`} fill="none" stroke="#E3C27A" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
                <rect x="156" y={row.y - 4} width={row.w} height="8" rx="4" fill="#10264D" fillOpacity="0.75" />
              </>
            ) : (
              <>
                <circle cx="134" cy={row.y} r="10" fill="none" stroke="#C49A42" strokeWidth="2" strokeDasharray="3 4" />
                <rect x="156" y={row.y - 4} width={row.w} height="8" rx="4" fill="none" stroke="#10264D" strokeOpacity="0.3" strokeDasharray="4 4" />
              </>
            )}
          </g>
        ))}

        {/* Hourglass badge: awaiting approval */}
        <g transform="translate(318 236)">
          <g className="float-symbol" style={{ "--float-duration": "7s" } as CSSProperties}>
            <circle r="30" fill={`url(#${gold})`} />
            <path d="M-10 -14 H10 M-10 14 H10 M-8 -14 C-8 -2 8 2 8 14 M8 -14 C8 -2 -8 2 -8 14" fill="none" stroke="#10264D" strokeWidth="2.2" strokeLinecap="round" />
          </g>
        </g>
        <text x="40" y="290" fill="#FFFFFF" fillOpacity="0.5" fontSize="40" fontWeight="700" fontFamily="Georgia, serif">10</text>
      </svg>
    </PauseOffscreen>
  );
}
