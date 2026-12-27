import type { ReactNode } from "react";

import { Icon } from "@/components/illustrations/Icons";
import { cn } from "@/lib/cn";

/**
 * Clearly labelled placeholder for information that management has not yet
 * approved (policies, contact details, syllabus details, faculty, ...).
 * Search the code for <PendingContent to find every placeholder.
 */
export function PendingContent({
  title,
  children,
  label = "Awaiting approval",
  className,
}: {
  title: string;
  children: ReactNode;
  label?: string;
  className?: string;
}) {
  return (
    <div
      data-pending-content="true"
      className={cn(
        "relative overflow-hidden rounded-panel border border-dashed border-gold/60 bg-white p-6 shadow-soft sm:p-8",
        className,
      )}
    >
      <div aria-hidden="true" className="bg-grid-light mask-fade absolute inset-0 -z-0" />
      <div className="relative flex flex-col gap-5 sm:flex-row sm:items-start">
        <div className="grid size-12 shrink-0 place-items-center rounded-2xl bg-navy text-gold-light">
          <Icon name="document" className="size-7" />
        </div>
        <div>
          <p className="inline-flex items-center gap-2 rounded-full bg-gold/15 px-3 py-1 text-xs font-semibold tracking-[0.14em] text-gold-deep uppercase">
            <span aria-hidden="true" className="size-1.5 rounded-full bg-gold" />
            {label}
          </p>
          <h2 className="mt-3 text-2xl font-semibold sm:text-3xl">{title}</h2>
          <div className="mt-3 max-w-2xl leading-relaxed text-slate-text">{children}</div>
        </div>
      </div>
    </div>
  );
}
