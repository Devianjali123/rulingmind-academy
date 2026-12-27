import Link from "next/link";

import { BoardMotif, type BoardMotifName } from "@/components/illustrations/BoardMotif";
import { Icon, type IconName } from "@/components/illustrations/Icons";
import { cn } from "@/lib/cn";

/** Board-specific accents (decorative; not official emblems). */
export const boardStyles: Record<BoardMotifName, { icon: IconName; accent: string; iconText: string; tint: string }> = {
  national: { icon: "columns", accent: "from-navy to-blue-deep", iconText: "text-white", tint: "bg-gold/10" },
  "state-a": {
    icon: "landmark",
    accent: "from-blue-deep to-blue-bright",
    iconText: "text-white",
    tint: "bg-blue-bright/10",
  },
  "state-b": { icon: "book", accent: "from-gold to-gold-light", iconText: "text-navy", tint: "bg-navy/[0.06]" },
};

/**
 * Compact board card. The whole card is one link (stretched link pattern);
 * the card shows the keyboard focus ring.
 */
export function BoardCard({
  name,
  motif,
  href,
  scope,
  linkLabel,
  className,
}: {
  name: string;
  motif: BoardMotifName;
  href: string;
  scope: string;
  linkLabel: string;
  className?: string;
}) {
  const style = boardStyles[motif];
  return (
    <div className={cn("group hover-lift h-full rounded-card", className)}>
      <article className="relative flex h-full flex-col overflow-hidden rounded-card border border-line bg-white p-5 shadow-soft has-[a:focus-visible]:ring-2 has-[a:focus-visible]:ring-blue-bright has-[a:focus-visible]:ring-offset-2 sm:p-6">
        <span aria-hidden="true" className={cn("absolute inset-x-0 top-0 h-1 bg-linear-to-r", style.accent)} />
        <div aria-hidden="true" className={cn("absolute -top-8 -right-8 size-28 rounded-full", style.tint)} />
        <BoardMotif
          motif={motif}
          className="absolute top-2 -right-2 w-28 opacity-80 transition-transform duration-[var(--motion-smooth)] ease-[var(--ease-premium)] group-hover:scale-105"
        />
        <span
          className={cn(
            "relative grid size-10 place-items-center rounded-xl bg-linear-to-br shadow-raised",
            style.accent,
            style.iconText,
          )}
        >
          <Icon name={style.icon} className="size-5" />
        </span>
        <h3 className="mt-5 text-xl font-semibold">
          <Link
            href={href}
            className="after:absolute after:inset-0 after:z-10 after:content-[''] focus-visible:outline-none"
          >
            {name}
          </Link>
        </h3>
        <p className="relative mt-1 text-sm text-slate-text">{scope}</p>
        <span
          aria-hidden="true"
          className="relative mt-auto inline-flex items-center gap-1.5 pt-4 text-sm font-semibold text-blue-bright"
        >
          {linkLabel}
          <Icon
            name="arrow-right"
            className="size-4 transition-transform duration-[var(--motion-base)] group-hover:translate-x-1"
          />
        </span>
      </article>
    </div>
  );
}
