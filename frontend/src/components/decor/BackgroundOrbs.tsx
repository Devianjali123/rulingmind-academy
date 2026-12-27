import { cn } from "@/lib/cn";

/**
 * Soft blurred orbs for layered depth on dark sections. Static by default;
 * `drift` adds a very slow transform-only movement (off for reduced motion).
 * The third orb is optional and hidden in lite mode.
 */
export function BackgroundOrbs({ drift = false, className }: { drift?: boolean; className?: string }) {
  const motion = drift ? "animate-gradient-drift" : "";
  return (
    <div aria-hidden="true" className={cn("pointer-events-none absolute inset-0 -z-10 overflow-hidden", className)}>
      <div className={cn("absolute -top-32 -left-24 size-[28rem] rounded-full bg-blue-bright/40 blur-3xl", motion)} />
      <div
        className={cn("absolute -right-32 -bottom-40 size-[32rem] rounded-full bg-gold/20 blur-3xl", motion)}
        style={{ animationDelay: "-8s" }}
      />
      <div className="decor-optional absolute top-1/3 left-1/2 size-[22rem] -translate-x-1/2 rounded-full bg-blue-deep/50 blur-3xl" />
    </div>
  );
}
