import Link from "next/link";

import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { programmes, visible } from "@/content/academics";
import { classSelector as copy } from "@/content/classes";
import { cn } from "@/lib/cn";

/**
 * All seven classes (6–12) grouped by programme band. Every class tile has
 * the same size, colours and weight and links to its class page. `current`
 * marks the page's own class (a gold ring; nothing else changes).
 */
export function ClassSelector({
  current,
  tone = "light",
  className,
}: {
  current?: number;
  tone?: "light" | "dark";
  className?: string;
}) {
  const dark = tone === "dark";
  const bands = visible(programmes);
  return (
    <div className={cn("grid gap-4 lg:grid-cols-[3fr_2fr_2fr] lg:gap-5", className)}>
      {bands.map((band, bandIndex) => (
        <Reveal key={band.id} index={bandIndex} className="h-full">
          <section
            aria-label={`${band.name} programme, ${band.classes}`}
            className={cn(
              "relative h-full overflow-hidden rounded-panel p-3 sm:p-4",
              dark ? "border border-white/10 bg-white/[0.05]" : "border border-line bg-white shadow-soft",
            )}
          >
            <span aria-hidden="true" className="accent-bar absolute inset-x-0 top-0 h-1" />
            <header className="flex items-baseline justify-between gap-2 px-1 pt-1 pb-3">
              <h3 className={cn("text-xl font-semibold", dark && "text-white")}>{band.name}</h3>
              <p
                className={cn(
                  "text-xs font-semibold tracking-[0.12em] whitespace-nowrap uppercase",
                  dark ? "text-gold-light" : "text-gold-dark",
                )}
              >
                {band.classes}
              </p>
            </header>
            <ul className={cn("grid gap-2.5", band.classLevels.length === 3 ? "grid-cols-3" : "grid-cols-2")}>
              {band.classLevels.map((level) => {
                const here = current === level.number;
                return (
                  <li key={level.number}>
                    <Link
                      href={level.href}
                      aria-current={here ? "page" : undefined}
                      className={cn(
                        "class-tile group relative flex h-full flex-col items-start overflow-hidden rounded-card p-3 sm:p-4",
                        dark
                          ? "border border-white/15 bg-white/[0.06] text-white"
                          : "border border-line bg-linear-to-b from-white to-mist text-navy",
                        here && (dark ? "ring-2 ring-gold-light" : "ring-2 ring-gold ring-offset-2 ring-offset-white"),
                      )}
                    >
                      <span
                        className={cn(
                          "text-[0.65rem] font-semibold tracking-[0.16em] uppercase",
                          dark ? "text-white/65" : "text-slate-text",
                        )}
                      >
                        {copy.classLabel}
                      </span>
                      <span className="class-tile-number font-display text-4xl leading-none font-semibold sm:text-5xl">
                        {level.number}
                      </span>
                      <span
                        className={cn(
                          "mt-2.5 inline-flex items-center gap-1 text-[0.7rem] font-semibold max-sm:sr-only",
                          dark ? "text-gold-light" : "text-gold-dark",
                        )}
                      >
                        {copy.linkLabel}
                        <Icon
                          name="arrow-right"
                          className="size-3.5 transition-transform duration-[var(--motion-base)] group-hover:translate-x-0.5"
                        />
                      </span>
                      {here && <span className="sr-only"> ({copy.currentLabel})</span>}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </section>
        </Reveal>
      ))}
    </div>
  );
}
