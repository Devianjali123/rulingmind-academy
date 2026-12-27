import type { ComponentPropsWithoutRef } from "react";

import { cn } from "@/lib/cn";

/** Small uppercase label above a heading, with a gold accent line. */
export function Eyebrow({ className, children, ...props }: ComponentPropsWithoutRef<"p">) {
  return (
    <p
      className={cn(
        "inline-flex items-center gap-3 text-xs font-semibold tracking-[0.18em] uppercase",
        "before:h-px before:w-8 before:bg-gold",
        className,
      )}
      {...props}
    >
      {children}
    </p>
  );
}
