import { useId, type CSSProperties } from "react";

import { PauseOffscreen } from "@/components/motion/PauseOffscreen";
import { cn } from "@/lib/cn";

/**
 * /about hero: a compass rose inside a slowly turning orbit, with the three
 * values (Explore, Achieve, Lead) as connected points. Decorative.
 */
export function AboutArtwork({ className }: { className?: string }) {
  const uid = useId().replace(/:/g, "");
  const bg = `ab-bg-${uid}`;
  const glow = `ab-glow-${uid}`;
  const gold = `ab-gold-${uid}`;

  const points = [
    { x: 92, y: 226, label: "Explore" },
    { x: 200, y: 92, label: "Achieve" },
    { x: 308, y: 226, label: "Lead" },
  ];

  return (
    <PauseOffscreen aria-hidden="true" className={cn("relative", className)}>
      <svg viewBox="0 0 400 320" className="block h-auto w-full" role="presentation">
        <defs>
          <linearGradient id={bg} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#1E4FA3" />
            <stop offset="100%" stopColor="#0A1833" />
          </linearGradient>
          <radialGradient id={glow} cx="50%" cy="55%" r="55%">
            <stop offset="0%" stopColor="#E3C27A" stopOpacity="0.3" />
            <stop offset="100%" stopColor="#E3C27A" stopOpacity="0" />
          </radialGradient>
          <linearGradient id={gold} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#E3C27A" />
            <stop offset="100%" stopColor="#C49A42" />
          </linearGradient>
        </defs>
        <rect x="1" y="1" width="398" height="318" rx="26" fill={`url(#${bg})`} />
        <rect x="1" y="1" width="398" height="318" rx="26" fill={`url(#${glow})`} />
        <rect x="1" y="1" width="398" height="318" rx="26" fill="none" stroke="#FFFFFF" strokeOpacity="0.12" />

        {/* Orbit */}
        <g transform="translate(200 180)">
          <circle r="124" fill="none" stroke="#FFFFFF" strokeOpacity="0.08" />
          <g className="spin-slow" style={{ "--spin-duration": "80s" } as CSSProperties}>
            <circle r="104" fill="none" stroke="#C49A42" strokeOpacity="0.45" strokeDasharray="2 10" strokeLinecap="round" />
            <circle cx="0" cy="-104" r="4" fill="#E3C27A" />
          </g>
        </g>

        {/* Value triangle */}
        <path
          d={`M${points[0].x} ${points[0].y} L${points[1].x} ${points[1].y} L${points[2].x} ${points[2].y} Z`}
          fill="#FFFFFF"
          fillOpacity="0.04"
          stroke="#E3C27A"
          strokeOpacity="0.55"
          strokeWidth="1.4"
        />

        {/* Compass rose */}
        <g transform="translate(200 180)">
          <circle r="34" fill="#0A1833" stroke="#FFFFFF" strokeOpacity="0.3" />
          <path d="M0 -28 L7 0 L0 28 L-7 0 Z" fill={`url(#${gold})`} />
          <path d="M-28 0 L0 -6 L28 0 L0 6 Z" fill="#FFFFFF" fillOpacity="0.55" />
          <circle r="3.5" fill="#0A1833" />
        </g>

        {points.map((point) => (
          <g key={point.label} transform={`translate(${point.x} ${point.y})`}>
            <circle r="17" fill="#E3C27A" fillOpacity="0.15" />
            <circle r="9" fill={`url(#${gold})`} />
            <text
              y={point.y < 150 ? -26 : 36}
              textAnchor="middle"
              fill="#FFFFFF"
              fillOpacity="0.85"
              fontSize="15"
              fontFamily="Georgia, serif"
            >
              {point.label}
            </text>
          </g>
        ))}
      </svg>
    </PauseOffscreen>
  );
}
