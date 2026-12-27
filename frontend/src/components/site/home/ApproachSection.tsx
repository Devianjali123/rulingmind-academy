import Link from "next/link";

import { BackgroundOrbs } from "@/components/decor/BackgroundOrbs";
import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { SectionHeading } from "@/components/site/SectionHeading";
import { buttonClasses } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { home } from "@/content/home";

/**
 * 7. Our Teaching Approach: the Academy's three values as a path graphic.
 * No teaching methods, schedules or outcomes are described (not approved).
 */
export function ApproachSection() {
  const { approach } = home;

  return (
    <Section tone="dark" spacing="compact" aria-labelledby="approach-heading">
      <BackgroundOrbs />
      <div aria-hidden="true" className="bg-grid-dark mask-fade pointer-events-none absolute inset-0 -z-10" />
      <Container className="grid items-center gap-10 lg:grid-cols-[1fr_1fr] lg:gap-14">
        <SectionHeading id="approach-heading" eyebrow={approach.eyebrow} heading={approach.heading} tone="dark">
          <p className="mt-4 text-lg leading-relaxed text-white/80">{approach.text}</p>
          <Link href={approach.link.href} className={buttonClasses("outline-light", "md", "mt-6")}>
            <span className="relative inline-flex items-center gap-1.5">
              {approach.link.label}
              <Icon name="arrow-right" className="size-4" />
            </span>
          </Link>
        </SectionHeading>

        <Reveal index={1}>
          <div className="relative">
            {/* Connecting gold line (desktop) */}
            <span
              aria-hidden="true"
              className="rule-gold absolute top-[2.6rem] right-[16%] left-[16%] hidden h-px sm:block"
            />
            <ol className="relative grid gap-4 sm:grid-cols-3">
              {approach.steps.map((step, index) => (
                <li
                  key={step}
                  className="glass-dark relative flex items-center gap-4 rounded-card p-4 sm:flex-col sm:p-5 sm:text-center"
                >
                  <span className="relative grid size-11 shrink-0 place-items-center rounded-full bg-gold font-display text-lg font-semibold text-navy shadow-glow-gold">
                    {index + 1}
                  </span>
                  <span className="font-display text-xl font-semibold">{step}</span>
                </li>
              ))}
            </ol>
          </div>
        </Reveal>
      </Container>
    </Section>
  );
}
