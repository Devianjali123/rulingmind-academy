import Link from "next/link";

import { Icon } from "@/components/illustrations/Icons";
import type { ClassLevel } from "@/content/academics";

/**
 * Programme band card. All three bands share one style: name, class range,
 * a short note and a link chip for every class in the band. No admission or
 * enrol buttons.
 */
export function ProgrammeCard({
  name,
  classes,
  note,
  classLevels,
}: {
  name: string;
  classes: string;
  note: string;
  classLevels?: readonly ClassLevel[];
}) {
  return (
    <article className="card-premium relative flex h-full flex-col overflow-hidden rounded-card border border-line bg-white p-5 text-navy shadow-soft sm:p-6">
      <span aria-hidden="true" className="accent-bar absolute inset-x-0 top-0 h-1" />
      <p className="text-xs font-semibold tracking-[0.14em] text-gold-dark uppercase">{classes}</p>
      <h3 className="mt-1.5 text-2xl font-semibold">{name}</h3>
      <p className="mt-2 text-sm leading-relaxed text-slate-text">{note}</p>
      {classLevels && classLevels.length > 0 && (
        <ul aria-label={`${name}: ${classes}`} className="mt-auto flex flex-wrap gap-2 pt-5">
          {classLevels.map((level) => (
            <li key={level.number}>
              <Link
                href={level.href}
                className="group inline-flex min-h-9 items-center gap-1.5 rounded-full border border-navy/15 bg-mist px-3 text-sm font-semibold text-navy transition-[background-color,border-color,color] duration-[var(--motion-base)] hover:border-gold hover:bg-gold/10"
              >
                Class {level.number}
                <Icon
                  name="arrow-right"
                  className="size-3.5 text-gold-dark transition-transform duration-[var(--motion-base)] group-hover:translate-x-0.5"
                />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </article>
  );
}
