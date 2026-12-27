import { cn } from "@/lib/cn";

/**
 * Abstract decorative motifs that make the three board cards visually
 * distinct. They are NOT board logos or official emblems.
 */
export type BoardMotifName = "national" | "state-a" | "state-b";

export function BoardMotif({ motif, className }: { motif: BoardMotifName; className?: string }) {
  return (
    <svg viewBox="0 0 160 120" aria-hidden="true" className={cn("block", className)} fill="none" strokeLinecap="round">
      {motif === "national" && (
        <g>
          <circle cx="112" cy="46" r="34" stroke="#C49A42" strokeOpacity="0.55" strokeWidth="1.5" />
          <circle cx="112" cy="46" r="20" stroke="#10264D" strokeOpacity="0.25" strokeWidth="1.5" />
          {Array.from({ length: 12 }, (_, i) => {
            const a = (i * Math.PI) / 6;
            return (
              <path
                key={i}
                d={`M${112 + Math.cos(a) * 22} ${46 + Math.sin(a) * 22} L${112 + Math.cos(a) * 32} ${46 + Math.sin(a) * 32}`}
                stroke="#C49A42"
                strokeOpacity="0.5"
              />
            );
          })}
          <path d="M20 104 H150" stroke="#10264D" strokeOpacity="0.12" />
        </g>
      )}
      {motif === "state-a" && (
        <g>
          <path d="M70 100 L110 30 L150 100 Z" stroke="#1E4FA3" strokeOpacity="0.45" strokeWidth="1.5" />
          <path d="M90 100 L120 50 L150 100" stroke="#C49A42" strokeOpacity="0.6" strokeWidth="1.5" />
          <circle cx="62" cy="34" r="10" stroke="#C49A42" strokeOpacity="0.6" strokeWidth="1.5" />
          <path d="M20 104 H150" stroke="#10264D" strokeOpacity="0.12" />
        </g>
      )}
      {motif === "state-b" && (
        <g>
          {[0, 1, 2, 3].map((i) => (
            <path
              key={i}
              d={`M40 ${40 + i * 16} Q80 ${26 + i * 16} 120 ${40 + i * 16} T200 ${40 + i * 16}`}
              stroke={i % 2 ? "#C49A42" : "#163A74"}
              strokeOpacity={i % 2 ? 0.55 : 0.35}
              strokeWidth="1.5"
            />
          ))}
          <path d="M20 104 H150" stroke="#10264D" strokeOpacity="0.12" />
        </g>
      )}
    </svg>
  );
}
