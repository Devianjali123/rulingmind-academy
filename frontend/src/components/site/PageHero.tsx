import type { ReactNode } from "react";

import { BackgroundOrbs } from "@/components/decor/BackgroundOrbs";
import { Icon } from "@/components/illustrations/Icons";
import { PauseOffscreen } from "@/components/motion/PauseOffscreen";
import { Breadcrumbs } from "@/components/site/Breadcrumbs";
import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { Section } from "@/components/ui/Section";
import type { HeroPattern } from "@/content/types";
import { cn } from "@/lib/cn";
import { stagger } from "@/lib/stagger";

/** Background pattern per page, so heroes share a system but not one look. */
const patternClass: Record<HeroPattern, string> = {
  grid: "bg-grid-dark mask-fade",
  rings: "bg-rings-dark mask-fade-right",
  dots: "bg-dots-dark mask-fade",
  diagonal: "bg-diagonal-dark mask-fade-right",
  waves: "bg-waves-dark mask-fade-bottom",
};

/**
 * Compact premium header for inner pages (about 220–320px on desktop,
 * 170–300px on phones, growing only when the content needs it).
 * - Breadcrumbs, eyebrow, title, intro, actions and fact chips.
 * - `visual` (optional) sits beside the text from the lg breakpoint, at a
 *   capped size so it never makes the hero taller; it is hidden below lg.
 * - Fact chips sit on the same row as the actions (desktop only).
 * - Decorative loops pause while the hero is off-screen (PauseOffscreen).
 */
export function PageHero({
  eyebrow,
  title,
  intro,
  visual,
  breadcrumbs,
  children,
  className,
  pattern = "grid",
  highlights,
}: {
  eyebrow: string;
  title: string;
  intro?: string;
  visual?: ReactNode;
  /** Kept for compatibility: the visual is always hidden below lg now. */
  hideVisualOnPhones?: boolean;
  breadcrumbs?: readonly { label: string; href?: string }[];
  children?: ReactNode;
  className?: string;
  pattern?: HeroPattern;
  /** Short fact chips beside the buttons (approved facts only). */
  highlights?: readonly string[];
}) {
  const hasActions = Boolean(children) || (highlights && highlights.length > 0);
  return (
    <Section tone="dark" spacing="none" aria-labelledby="page-heading" className={cn("page-hero hero-y", className)}>
      <PauseOffscreen aria-hidden="true" className="pointer-events-none absolute inset-0 -z-10">
        <BackgroundOrbs drift />
        <div className={cn("absolute inset-0", patternClass[pattern])} />
        <div className="hero-sheen absolute inset-0" />
      </PauseOffscreen>
      <div aria-hidden="true" className="rule-gold absolute inset-x-0 bottom-0 h-px opacity-60" />

      <Container
        className={cn("grid items-center gap-8", visual ? "lg:grid-cols-[minmax(0,1fr)_auto] xl:gap-12" : undefined)}
      >
        <div className="max-w-[52rem]">
          {breadcrumbs && (
            <div className="animate-entrance mb-2 sm:mb-3" style={stagger(0)}>
              <Breadcrumbs items={breadcrumbs} />
            </div>
          )}
          <div className="animate-entrance" style={stagger(0)}>
            <Eyebrow className="text-gold-light">{eyebrow}</Eyebrow>
          </div>
          <h1
            id="page-heading"
            className="animate-entrance mt-2 text-[1.75rem] leading-[1.1] font-semibold sm:text-4xl lg:text-[2.625rem]"
            style={stagger(1)}
          >
            {title}
          </h1>
          <span
            aria-hidden="true"
            className="hero-underline mt-2.5 block h-[3px] w-16 rounded-full bg-linear-to-r from-gold to-gold-light"
          />
          {intro && (
            <p
              className="animate-entrance mt-2.5 max-w-2xl text-base leading-relaxed text-white/80 sm:text-[1.0625rem]"
              style={stagger(2)}
            >
              {intro}
            </p>
          )}
          {hasActions && (
            <div
              className="animate-entrance mt-4 flex flex-wrap items-center gap-x-5 gap-y-3 sm:mt-5"
              style={stagger(3)}
            >
              {children}
              {highlights && highlights.length > 0 && (
                <ul className="flex flex-wrap gap-2 max-lg:hidden">
                  {highlights.map((item) => (
                    <li
                      key={item}
                      className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/[0.06] px-3 py-1 text-[0.8125rem] font-medium text-white/90"
                    >
                      <Icon name="check" className="size-3.5 text-gold-light" />
                      {item}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
        {visual && (
          <div
            className="hero-visual-frame animate-entrance w-[17.5rem] max-lg:hidden xl:w-[19.5rem]"
            style={stagger(2)}
          >
            {visual}
          </div>
        )}
      </Container>
    </Section>
  );
}
