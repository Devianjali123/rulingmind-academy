import type { ComponentPropsWithoutRef } from "react";

import { cn } from "@/lib/cn";

type Tone = "light" | "mist" | "dark";

type SectionProps = ComponentPropsWithoutRef<"section"> & {
  tone?: Tone;
  spacing?: "default" | "compact" | "none";
};

const tones: Record<Tone, string> = {
  light: "bg-white text-navy",
  mist: "bg-mist text-navy",
  dark: "bg-brand-gradient text-white",
};

/** Vertical rhythm from shared tokens (globals.css §11: --section-y…). */
const spacings = {
  default: "section-y",
  compact: "section-y-compact",
  none: "",
} as const;

/**
 * Page section with a consistent vertical rhythm and colour tone.
 * Dark sections set data-tone="dark" so focus rings switch to gold.
 * `data-surface` lets CSS tighten the gap between same-tone neighbours.
 */
export function Section({ tone = "light", spacing = "default", className, ...props }: SectionProps) {
  return (
    <section
      data-tone={tone === "dark" ? "dark" : undefined}
      data-surface={spacing === "none" ? undefined : tone}
      className={cn("relative isolate overflow-hidden", tones[tone], spacings[spacing], className)}
      {...props}
    />
  );
}
