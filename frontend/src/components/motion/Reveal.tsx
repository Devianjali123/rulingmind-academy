"use client";

import { useEffect, useRef, type ComponentPropsWithoutRef, type CSSProperties } from "react";

import { observeReveal } from "@/lib/reveal-observer";

type RevealProps = ComponentPropsWithoutRef<"div"> & {
  /** Position in a staggered group (0, 1, 2 ...). Items beyond 6 appear together. */
  index?: number;
};

/**
 * Fades and slides its content in once when scrolled into view.
 * - Content is server-rendered and visible without JavaScript.
 * - Reduced motion: opacity only. Lite mode: shorter distance and stagger.
 * - CSS fail-safe shows the content after 2.5s if this script never runs.
 */
export function Reveal({ index = 0, style, ...props }: RevealProps) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = ref.current;
    return element ? observeReveal(element) : undefined;
  }, []);

  return (
    <div
      ref={ref}
      data-reveal=""
      suppressHydrationWarning
      style={{ "--i": index, ...style } as CSSProperties}
      {...props}
    />
  );
}
