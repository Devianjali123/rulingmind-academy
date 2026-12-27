import type { CSSProperties } from "react";

/** Style for an item in a staggered CSS entrance group (used with `animate-entrance`). */
export function stagger(index: number): CSSProperties {
  return { "--i": index } as CSSProperties;
}
