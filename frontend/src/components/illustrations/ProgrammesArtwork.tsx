import { useId, type CSSProperties } from "react";

import { PauseOffscreen } from "@/components/motion/PauseOffscreen";
import { cn } from "@/lib/cn";

/**
 * /programmes hero: a rising staircase of classes 6–12, every class drawn
 * the same way and tinted by its programme band. Decorative: the page text
 * carries the information.
 */
export function ProgrammesArtwork({ className }: { className?: string }) {
  const uid = useId().replace(/:/g, "");
  const bg = `pg-bg-${uid}`;
  const gold = `pg-gold-${uid}`;

  const classes = [6, 7, 8, 9, 10, 11, 12];
  const bandTint = (n: number) => (n <= 8 ? "#5B7FC7" : n <= 10 ? "#E3C27A" : "#9FB4DE");

  return (
    <PauseOffscreen aria-hidden="true" className={cn("relative", className)}>
      <svg viewBox="0 0 400 320" className="block h-auto w-full" role="presentation">
        <defs>
          <linearGradient id={bg} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#163A74" />
            <stop offset="100%" stopColor="#0A1833" />
          </linearGradient>
          <linearGradient id={gold} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#E3C27A" />
            <stop offset="100%" stopColor="#C49A42" />
          </linearGradient>
        </defs>
        <rect x="1" y="1" width="398" height="318" rx="26" fill={`url(#${bg})`} />
        <rect x="1" y="1" width="398" height="318" rx="26" fill="none" stroke="#FFFFFF" strokeOpacity="0.12" />
        <path d="M36 262 H364" stroke="#FFFFFF" strokeOpacity="0.2" />

        {classes.map((n, index) => {
          const x = 44 + index * 46;
          const height = 46 + index * 26;
          const y = 262 - height;
          return (
            <g key={n}>
              <rect
                x={x}
                y={y}
                width="34"
                height={height}
                rx="8"
                fill={`url(#${gold})`}
                fillOpacity="0.16"
                stroke={bandTint(n)}
                strokeOpacity="0.75"
              />
              <rect x={x} y={y} width="34" height="6" rx="3" fill={bandTint(n)} fillOpacity="0.9" />
              <text
                x={x + 17}
                y="286"
                textAnchor="middle"
                fill="#FFFFFF"
                fillOpacity="0.85"
                fontSize="14"
                fontWeight={600}
                fontFamily="Georgia, serif"
              >
                {n}
              </text>
            </g>
          );
        })}

        {/* Spark above the staircase */}
        <g transform="translate(330 44)">
          <g className="float-symbol" style={{ "--float-duration": "7s" } as CSSProperties}>
            <circle r="22" fill="#E3C27A" fillOpacity="0.18" />
            <path d="M0 -11 L3 -3 L11 0 L3 3 L0 11 L-3 3 L-11 0 L-3 -3 Z" fill="#E3C27A" />
          </g>
        </g>

        {/* Band brackets */}
        {[
          { from: 0, to: 2, tint: "#5B7FC7" },
          { from: 3, to: 4, tint: "#E3C27A" },
          { from: 5, to: 6, tint: "#9FB4DE" },
        ].map((band) => (
          <path
            key={band.from}
            d={`M${44 + band.from * 46} 302 H${78 + band.to * 46}`}
            stroke={band.tint}
            strokeOpacity="0.8"
            strokeWidth="3"
            strokeLinecap="round"
          />
        ))}
      </svg>
    </PauseOffscreen>
  );
}
