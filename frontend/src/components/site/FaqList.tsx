import { Icon } from "@/components/illustrations/Icons";
import { cn } from "@/lib/cn";

/**
 * FAQ accordion built on native <details>/<summary>: keyboard accessible
 * (Tab to a question, Enter or Space to open/close), works without
 * JavaScript, announced correctly by screen readers.
 * CSS only: the chevron rotates and the answer fades in (globals.css §9).
 *
 * Optional per item: `id` (deep link, e.g. /faq#fees) and
 * `status: "awaiting"`, which shows the `awaitingLabel` badge.
 */
export function FaqList({
  items,
  awaitingLabel,
  className,
}: {
  items: readonly { question: string; answer: string; id?: string; status?: "confirmed" | "awaiting" }[];
  awaitingLabel?: string;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "divide-y divide-line overflow-hidden rounded-card border border-line bg-white shadow-soft",
        className,
      )}
    >
      {items.map((item) => {
        const awaiting = item.status === "awaiting" && awaitingLabel;
        return (
          <details key={item.question} id={item.id} className="faq-item group scroll-mt-24">
            <summary className="flex cursor-pointer list-none items-center justify-between gap-4 px-5 py-4 text-left font-semibold transition-colors duration-[var(--motion-base)] hover:bg-mist sm:px-6 [&::-webkit-details-marker]:hidden">
              <span className="flex flex-col gap-1.5 sm:flex-row sm:items-center sm:gap-3">
                <span>{item.question}</span>
                {awaiting && (
                  <span className="inline-flex w-fit shrink-0 items-center gap-1.5 rounded-full bg-gold/15 px-2.5 py-0.5 text-[0.7rem] font-semibold tracking-[0.1em] text-gold-deep uppercase">
                    <span aria-hidden="true" className="size-1.5 rounded-full bg-gold" />
                    {awaitingLabel}
                  </span>
                )}
              </span>
              <span
                aria-hidden="true"
                className="grid size-8 shrink-0 place-items-center rounded-full bg-mist text-navy transition-transform duration-[var(--motion-base)] ease-[var(--ease-premium)] group-open:rotate-90 group-open:bg-gold/20"
              >
                <Icon name="arrow-right" className="size-4" />
              </span>
            </summary>
            <div className="faq-answer px-5 pb-5 leading-relaxed text-slate-text sm:px-6">{item.answer}</div>
          </details>
        );
      })}
    </div>
  );
}
