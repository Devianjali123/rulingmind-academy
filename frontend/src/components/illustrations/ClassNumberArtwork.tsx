import { useId } from "react";

import { PauseOffscreen } from "@/components/motion/PauseOffscreen";
import { cn } from "@/lib/cn";

/**
 * Hero artwork for a class page: the class number inside a slowly turning
 * ring, with its programme band's classes underneath (the current class is
 * marked). Same for every class. Decorative: the page text carries the meaning.
 */
export function ClassNumberArtwork({
  classNumber,
  bandClasses,
  bandName,
  className,
}: {
  classNumber: number;
  bandClasses: readonly number[];
  bandName: string;
  className?: string;
}) {
  const uid = useId().replace(/:/g, "");
  const bg = `cn-bg-${uid}`;
  const gold = `cn-gold-${uid}`;
  const glow = `cn-glow-${uid}`;
  const step = 64;
  const startX = 200 - ((bandClasses.length - 1) * step) / 2;

  return (
    <PauseOffscreen aria-hidden="true" className={cn("relative", className)}>
      <svg viewBox="0 0 400 320" className="block h-auto w-full" role="presentation">
        <defs>
          <linearGradient id={bg} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#163A74" />
            <stop offset="100%" stopColor="#0A1833" />
          </linearGradient>
          <linearGradient id={gold} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#F1DBA6" />
            <stop offset="100%" stopColor="#C49A42" />
          </linearGradient>
          <radialGradient id={glow} cx="0.5" cy="0.5" r="0.5">
            <stop offset="0%" stopColor="#E3C27A" stopOpacity="0.28" />
            <stop offset="100%" stopColor="#E3C27A" stopOpacity="0" />
          </radialGradient>
        </defs>
        <rect x="1" y="1" width="398" height="318" rx="26" fill={`url(#${bg})`} />
        <rect x="1" y="1" width="398" height="318" rx="26" fill="none" stroke="#FFFFFF" strokeOpacity="0.12" />
        <circle cx="200" cy="128" r="110" fill={`url(#${glow})`} />

        <g className="spin-slow" style={{ ["--spin-duration" as string]: "70s" }}>
          <circle
            cx="200"
            cy="128"
            r="84"
            fill="none"
            stroke="#E3C27A"
            strokeOpacity="0.55"
            strokeWidth="1.5"
            strokeDasharray="2 10"
            strokeLinecap="round"
          />
        </g>
        <circle cx="200" cy="128" r="64" fill="#FFFFFF" fillOpacity="0.05" stroke="#FFFFFF" strokeOpacity="0.18" />
        <text
          x="200"
          y="102"
          textAnchor="middle"
          fill="#FFFFFF"
          fillOpacity="0.6"
          fontSize="12"
          letterSpacing="3"
          fontFamily="var(--font-sans), sans-serif"
        >
          CLASS
        </text>
        <text
          x="200"
          y="152"
          textAnchor="middle"
          fill={`url(#${gold})`}
          fontSize="62"
          fontWeight="600"
          fontFamily="var(--font-display), serif"
        >
          {classNumber}
        </text>
        <rect
          x="164"
          y="166"
          width="72"
          height="20"
          rx="10"
          fill="#E3C27A"
          fillOpacity="0.14"
          stroke="#E3C27A"
          strokeOpacity="0.55"
        />
        <text
          x="200"
          y="180"
          textAnchor="middle"
          fill="#E3C27A"
          fontSize="10"
          letterSpacing="1.5"
          fontFamily="var(--font-sans), sans-serif"
        >
          ONLINE
        </text>

        <text
          x="200"
          y="236"
          textAnchor="middle"
          fill="#FFFFFF"
          fillOpacity="0.55"
          fontSize="11"
          letterSpacing="2.5"
          fontFamily="var(--font-sans), sans-serif"
        >
          {bandName.toUpperCase()}
        </text>
        <path d={`M${startX} 270 H${startX + (bandClasses.length - 1) * step}`} stroke="#FFFFFF" strokeOpacity="0.2" />
        {bandClasses.map((n, index) => {
          const x = startX + index * step;
          const isCurrent = n === classNumber;
          return (
            <g key={n}>
              <circle
                cx={x}
                cy="270"
                r={isCurrent ? 17 : 14}
                fill={isCurrent ? `url(#${gold})` : "#0A1833"}
                stroke="#E3C27A"
                strokeOpacity={isCurrent ? 0 : 0.55}
              />
              <text
                x={x}
                y="274.5"
                textAnchor="middle"
                fill={isCurrent ? "#10264D" : "#FFFFFF"}
                fillOpacity={isCurrent ? 1 : 0.8}
                fontSize="12"
                fontWeight="600"
                fontFamily="var(--font-sans), sans-serif"
              >
                {n}
              </text>
            </g>
          );
        })}
      </svg>
    </PauseOffscreen>
  );
}
