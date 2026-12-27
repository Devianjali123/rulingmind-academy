import { useId, type CSSProperties } from "react";

import { PauseOffscreen } from "@/components/motion/PauseOffscreen";
import { cn } from "@/lib/cn";

/**
 * Abstract academic artwork for the homepage hero (SVG + two glass chips).
 * Depicts no people, places, results or claims. Decorative: aria-hidden.
 * Gentle loops (orbit spin, chip float) pause off-screen, stop in lite mode
 * and with reduced motion.
 */
export function HeroArtwork({ className }: { className?: string }) {
  const uid = useId().replace(/:/g, "");
  const bg = `ha-bg-${uid}`;
  const glow = `ha-glow-${uid}`;
  const grid = `ha-grid-${uid}`;
  const curve = `ha-curve-${uid}`;

  return (
    <PauseOffscreen aria-hidden="true" data-placeholder="true" className={cn("relative", className)}>
      <svg viewBox="0 0 520 400" className="block h-auto w-full" role="presentation">
        <defs>
          <linearGradient id={bg} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#163A74" />
            <stop offset="100%" stopColor="#0A1833" />
          </linearGradient>
          <radialGradient id={glow} cx="72%" cy="28%" r="55%">
            <stop offset="0%" stopColor="#E3C27A" stopOpacity="0.38" />
            <stop offset="100%" stopColor="#E3C27A" stopOpacity="0" />
          </radialGradient>
          <pattern id={grid} width="26" height="26" patternUnits="userSpaceOnUse">
            <path d="M26 0H0V26" fill="none" stroke="#FFFFFF" strokeOpacity="0.06" />
          </pattern>
          <linearGradient id={curve} x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#E3C27A" />
            <stop offset="100%" stopColor="#C49A42" />
          </linearGradient>
        </defs>

        {/* Panel */}
        <rect x="1" y="1" width="518" height="398" rx="28" fill={`url(#${bg})`} />
        <rect x="1" y="1" width="518" height="398" rx="28" fill={`url(#${grid})`} />
        <rect x="1" y="1" width="518" height="398" rx="28" fill={`url(#${glow})`} />
        <rect x="1" y="1" width="518" height="398" rx="28" fill="none" stroke="#FFFFFF" strokeOpacity="0.12" />

        {/* Graph: axes + parabola */}
        <g transform="translate(46 70)">
          <path d="M0 200 H230 M20 0 V220" stroke="#FFFFFF" strokeOpacity="0.35" strokeWidth="1.5" />
          <path d="M220 196 l10 4 -10 4 M16 10 l4 -10 4 10" fill="none" stroke="#FFFFFF" strokeOpacity="0.35" strokeWidth="1.5" />
          <path d="M34 30 Q120 330 206 30" fill="none" stroke={`url(#${curve})`} strokeWidth="3" strokeLinecap="round" />
          <circle cx="120" cy="180" r="5" fill="#E3C27A" />
          <circle cx="62" cy="96" r="3.5" fill="#FFFFFF" fillOpacity="0.8" />
          <circle cx="178" cy="96" r="3.5" fill="#FFFFFF" fillOpacity="0.8" />
          <path d="M62 96 H178" stroke="#FFFFFF" strokeOpacity="0.25" strokeDasharray="4 6" />
        </g>

        {/* Right triangle with right-angle mark */}
        <g transform="translate(300 222)">
          <path d="M0 120 H150 V10 Z" fill="#FFFFFF" fillOpacity="0.04" stroke="#FFFFFF" strokeOpacity="0.55" strokeWidth="1.5" />
          <path d="M136 120 V106 H150" fill="none" stroke="#E3C27A" strokeWidth="1.5" />
          <path d="M34 120 A34 34 0 0 0 31 97" fill="none" stroke="#E3C27A" strokeWidth="1.5" />
          <text x="44" y="112" fill="#E3C27A" fontSize="15" fontFamily="Georgia, serif" fontStyle="italic">θ</text>
        </g>

        {/* Atom (slow orbit) */}
        <g transform="translate(400 108)">
          <g className="spin-slow" style={{ "--spin-duration": "60s" } as CSSProperties}>
            <ellipse rx="62" ry="22" fill="none" stroke="#FFFFFF" strokeOpacity="0.45" strokeWidth="1.5" />
            <ellipse rx="62" ry="22" fill="none" stroke="#FFFFFF" strokeOpacity="0.45" strokeWidth="1.5" transform="rotate(60)" />
            <ellipse rx="62" ry="22" fill="none" stroke="#FFFFFF" strokeOpacity="0.45" strokeWidth="1.5" transform="rotate(-60)" />
            <circle cx="62" cy="0" r="4" fill="#E3C27A" />
            <circle cx="-31" cy="-54" r="4" fill="#FFFFFF" />
          </g>
          <circle r="10" fill="#C49A42" />
          <circle r="16" fill="#C49A42" fillOpacity="0.25" />
        </g>

        {/* Compass arc + dots */}
        <path d="M300 60 A120 120 0 0 1 300 300" fill="none" stroke="#C49A42" strokeOpacity="0.35" strokeDasharray="2 8" strokeLinecap="round" />
        <circle cx="40" cy="44" r="3" fill="#E3C27A" fillOpacity="0.8" />
        <circle cx="486" cy="362" r="3" fill="#E3C27A" fillOpacity="0.8" />
      </svg>

      {/* Glass formula chips (real Class 10 identities, decorative) */}
      <div
        className="float-symbol glass-dark absolute top-[6%] left-[38%] rounded-xl px-3.5 py-2 font-display text-sm text-white shadow-raised sm:text-base"
        style={{ "--float-duration": "8s" } as CSSProperties}
      >
        sin²θ + cos²θ = 1
      </div>
      <div
        className="float-symbol glass-dark absolute bottom-[7%] left-[7%] rounded-xl px-3.5 py-2 font-display text-sm text-white shadow-raised sm:text-base"
        style={{ "--float-duration": "10s", "--float-delay": "-4s" } as CSSProperties}
      >
        2H₂ + O₂ → 2H₂O
      </div>
    </PauseOffscreen>
  );
}
