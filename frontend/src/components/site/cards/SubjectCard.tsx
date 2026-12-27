import Link from "next/link";

import { Icon } from "@/components/illustrations/Icons";
import { SubjectArt } from "@/components/illustrations/SubjectArt";
import { cn } from "@/lib/cn";

/**
 * Compact subject card: illustration thumbnail (image reveal + zoom on
 * hover) beside the text on wider screens, above it on phones.
 * One stretched link per card.
 */
export function SubjectCard({
  name,
  symbol,
  level,
  href,
  linkLabel,
  tags,
  tagsLabel,
  className,
}: {
  name: string;
  symbol: "math" | "science";
  level: string;
  href: string;
  linkLabel: string;
  tags?: readonly string[];
  tagsLabel?: string;
  className?: string;
}) {
  return (
    <div className={cn("group hover-lift h-full rounded-card", className)}>
      <article className="relative grid h-full overflow-hidden rounded-card border border-line bg-white shadow-soft has-[a:focus-visible]:ring-2 has-[a:focus-visible]:ring-blue-bright has-[a:focus-visible]:ring-offset-2 sm:grid-cols-[0.9fr_1.1fr]">
        <div className="zoom-on-hover relative aspect-[5/2] overflow-hidden bg-brand-gradient sm:aspect-auto sm:min-h-44">
          <div className="image-reveal h-full">
            <SubjectArt subject={symbol} />
          </div>
          <span className="absolute top-3 left-3 rounded-full bg-gold px-2.5 py-0.5 text-[0.7rem] font-bold tracking-[0.14em] text-navy uppercase shadow-raised">
            {level}
          </span>
        </div>
        <div className="flex flex-col p-5 sm:p-6">
          <h3 className="text-2xl font-semibold">
            <Link
              href={href}
              className="after:absolute after:inset-0 after:z-10 after:content-[''] focus-visible:outline-none"
            >
              {name}
            </Link>
          </h3>
          {tags && tags.length > 0 && (
            <ul className="mt-3 flex flex-wrap gap-1.5" aria-label={tagsLabel ? `${tagsLabel}: ${name}` : undefined}>
              {tags.map((tag) => (
                <li key={tag} className="rounded-full border border-line bg-mist px-2.5 py-0.5 text-xs text-navy">
                  {tag}
                </li>
              ))}
            </ul>
          )}
          <span
            aria-hidden="true"
            className="mt-auto inline-flex items-center gap-1.5 pt-4 text-sm font-semibold text-blue-bright"
          >
            {linkLabel}
            <Icon
              name="arrow-right"
              className="size-4 transition-transform duration-[var(--motion-base)] group-hover:translate-x-1"
            />
          </span>
        </div>
      </article>
    </div>
  );
}
