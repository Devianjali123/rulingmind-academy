import { useId, type CSSProperties } from "react";

import { PauseOffscreen } from "@/components/motion/PauseOffscreen";
import { cn } from "@/lib/cn";

/**
 * /teaching-method hero: a winding path rising through three stations
 * (Explore, Achieve, Lead) to a flag. Decorative; no method is depicted.
 */
export function TeachingArtwork({ className }: { className?: string }) {
  const uid = useId().replace(/:/g, "");
  const bg = `tm-bg-${uid}`;
  const gold = `tm-gold-${uid}`;

  const stations = [
    { x: 86, y: 250, label: "Explore", n: 1 },
    { x: 230, y: 176, label: "Achieve", n: 2 },
    { x: 150, y: 92, label: "Lead", n: 3 },
  ];

  return (
    <PauseOffscreen aria-hidden="true" className={cn("relative", className)}>
      <svg viewBox="0 0 400 320" className="block h-auto w-full" role="presentation">
        <defs>
          <linearGradient id={bg} x1="0" y1="1" x2="1" y2="0">
            <stop offset="0%" stopColor="#0A1833" />
            <stop offset="100%" stopColor="#1E4FA3" />
          </linearGradient>
          <linearGradient id={gold} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#E3C27A" />
            <stop offset="100%" stopColor="#C49A42" />
          </linearGradient>
        </defs>
        <rect x="1" y="1" width="398" height="318" rx="26" fill={`url(#${bg})`} />
        <rect x="1" y="1" width="398" height="318" rx="26" fill="none" stroke="#FFFFFF" strokeOpacity="0.12" />

        {/* Hills */}
        <path d="M1 260 Q 120 210 220 250 T 399 230 V292 Q399 319 372 319 H28 Q1 319 1 292 Z" fill="#FFFFFF" fillOpacity="0.04" />

        {/* Path */}
        <path
          d="M40 290 C 60 270, 70 262, 86 250 S 300 220, 230 176 S 90 140, 150 92 S 300 60, 318 52"
          fill="none"
          stroke="#FFFFFF"
          strokeOpacity="0.12"
          strokeWidth="14"
          strokeLinecap="round"
        />
        <path
          d="M40 290 C 60 270, 70 262, 86 250 S 300 220, 230 176 S 90 140, 150 92 S 300 60, 318 52"
          fill="none"
          stroke={`url(#${gold})`}
          strokeWidth="2.5"
          strokeDasharray="6 8"
          strokeLinecap="round"
        />

        {stations.map((station) => (
          <g key={station.label} transform={`translate(${station.x} ${station.y})`}>
            <circle r="20" fill="#E3C27A" fillOpacity="0.16" />
            <circle r="13" fill={`url(#${gold})`} />
            <text y="5" textAnchor="middle" fill="#10264D" fontSize="13" fontWeight="700" fontFamily="Georgia, serif">
              {station.n}
            </text>
            <text x="26" y="5" fill="#FFFFFF" fillOpacity="0.85" fontSize="15" fontFamily="Georgia, serif">
              {station.label}
            </text>
          </g>
        ))}

        {/* Flag */}
        <g transform="translate(318 52)">
          <path d="M0 0 V-34" stroke="#FFFFFF" strokeOpacity="0.8" strokeWidth="2" strokeLinecap="round" />
          <g className="float-symbol" style={{ "--float-duration": "5s" } as CSSProperties}>
            <path d="M1 -34 H28 L21 -26 L28 -18 H1 Z" fill={`url(#${gold})`} />
          </g>
        </g>
      </svg>
    </PauseOffscreen>
  );
}
