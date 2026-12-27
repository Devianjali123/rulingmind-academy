import { cn } from "@/lib/cn";

/**
 * PLACEHOLDER text wordmark until the official RULINGMIND Academy logo is
 * provided. Decorative "R" monogram plus the brand name as real text.
 */
export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-3", className)}>
      <span
        aria-hidden="true"
        className="grid size-9 place-items-center rounded-lg border border-gold/70 bg-navy font-display text-lg font-bold text-gold"
      >
        R
      </span>
      <span className="leading-none">
        <span className="block text-sm font-extrabold tracking-[0.14em]">RULINGMIND</span>
        <span className="mt-1 block text-[0.65rem] font-semibold tracking-[0.32em] text-gold-light uppercase">
          Academy
        </span>
      </span>
    </span>
  );
}
