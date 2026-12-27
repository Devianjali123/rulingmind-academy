import type { ComponentPropsWithoutRef } from "react";

import { cn } from "@/lib/cn";

type GlassCardProps = ComponentPropsWithoutRef<"div"> & {
  /** "dark" for use on navy/gradient sections, "light" on white/mist sections. */
  tone?: "dark" | "light";
  /** Adds hover lift and shadow (pointer devices only). */
  interactive?: boolean;
};

/**
 * Glass-effect card with a subtle border. Falls back to a solid surface in
 * lite mode, without backdrop-filter support, or with reduced transparency.
 */
export function GlassCard({ tone = "light", interactive = false, className, ...props }: GlassCardProps) {
  return (
    <div
      className={cn(
        "rounded-card p-6 sm:p-8",
        tone === "dark" ? "glass-dark text-white" : "glass-light text-navy shadow-soft",
        interactive && "hover-lift",
        className,
      )}
      {...props}
    />
  );
}
