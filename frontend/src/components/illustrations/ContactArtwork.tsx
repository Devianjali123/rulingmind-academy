import { useId, type CSSProperties } from "react";

import { PauseOffscreen } from "@/components/motion/PauseOffscreen";
import { cn } from "@/lib/cn";

/**
 * /contact hero: four channel badges (phone, email, address, social)
 * linked by dotted lines to a central envelope. No real contact details.
 * Decorative.
 */
export function ContactArtwork({ className }: { className?: string }) {
  const uid = useId().replace(/:/g, "");
  const bg = `ct-bg-${uid}`;
  const gold = `ct-gold-${uid}`;
  const glow = `ct-glow-${uid}`;

  const nodes = [
    { x: 78, y: 84, d: "M-7 -9h4l2 5-3 2a10 10 0 0 0 6 6l2-3 5 2v4a2 2 0 0 1-2 2A17 17 0 0 1-9-7a2 2 0 0 1 2-2z" },
    { x: 322, y: 84, d: "M-11 -7h22v14h-22z M-11 -6l11 8 11-8" },
    { x: 78, y: 248, d: "M0 11s-8-7-8-13a8 8 0 0 1 16 0c0 6-8 13-8 13z M0 -5a2.5 2.5 0 1 0 0.01 0" },
    { x: 322, y: 248, d: "M-8 0a3 3 0 1 0 0.01 0 M8 -8a3 3 0 1 0 0.01 0 M8 8a3 3 0 1 0 0.01 0 M-5.5 -1.5 5.5 -6.5 M-5.5 1.5 5.5 6.5" },
  ];

  return (
    <PauseOffscreen aria-hidden="true" className={cn("relative", className)}>
      <svg viewBox="0 0 400 320" className="block h-auto w-full" role="presentation">
        <defs>
          <linearGradient id={bg} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#1E4FA3" />
            <stop offset="100%" stopColor="#0A1833" />
          </linearGradient>
          <linearGradient id={gold} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#E3C27A" />
            <stop offset="100%" stopColor="#C49A42" />
          </linearGradient>
          <radialGradient id={glow} cx="50%" cy="50%" r="45%">
            <stop offset="0%" stopColor="#E3C27A" stopOpacity="0.3" />
            <stop offset="100%" stopColor="#E3C27A" stopOpacity="0" />
          </radialGradient>
        </defs>
        <rect x="1" y="1" width="398" height="318" rx="26" fill={`url(#${bg})`} />
        <rect x="1" y="1" width="398" height="318" rx="26" fill={`url(#${glow})`} />
        <rect x="1" y="1" width="398" height="318" rx="26" fill="none" stroke="#FFFFFF" strokeOpacity="0.12" />

        {nodes.map((node) => (
          <path
            key={`l-${node.x}-${node.y}`}
            d={`M200 166 L${node.x} ${node.y}`}
            stroke="#E3C27A"
            strokeOpacity="0.5"
            strokeWidth="1.5"
            strokeDasharray="2 7"
            strokeLinecap="round"
          />
        ))}

        <g transform="translate(200 160)">
          <g className="spin-slow" style={{ "--spin-duration": "70s" } as CSSProperties}>
            <circle r="76" fill="none" stroke="#FFFFFF" strokeOpacity="0.18" strokeDasharray="1 9" strokeLinecap="round" />
          </g>
          <rect x="-52" y="-36" width="104" height="72" rx="12" fill="#FFFFFF" />
          <path d="M-52 -30 L0 8 L52 -30" fill="none" stroke="#10264D" strokeOpacity="0.35" strokeWidth="2" />
          <rect x="-52" y="-36" width="104" height="72" rx="12" fill="none" stroke={`url(#${gold})`} strokeWidth="3" />
        </g>

        {nodes.map((node, index) => (
          <g key={`n-${node.x}-${node.y}`} transform={`translate(${node.x} ${node.y})`}>
            <g className="float-symbol" style={{ "--float-duration": `${7 + index}s`, "--float-delay": `-${index * 1.5}s` } as CSSProperties}>
              <circle r="30" fill="#FFFFFF" fillOpacity="0.08" stroke="#FFFFFF" strokeOpacity="0.25" />
              <circle r="21" fill={`url(#${gold})`} />
              <path d={node.d} fill="none" stroke="#10264D" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
            </g>
          </g>
        ))}
      </svg>
    </PauseOffscreen>
  );
}
