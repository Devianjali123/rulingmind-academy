import Link from "next/link";

import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { home } from "@/content/home";

/** 8. How to Get Started: three informational steps. No form, no application process. */
export function GettingStartedSection() {
  const { gettingStarted } = home;

  return (
    <Section tone="light" spacing="compact" aria-labelledby="getting-started-heading">
      <Container>
        <SectionHeading
          id="getting-started-heading"
          eyebrow={gettingStarted.eyebrow}
          heading={gettingStarted.heading}
        />

        <div className="relative mt-8">
          <span
            aria-hidden="true"
            className="absolute top-12 right-[12%] left-[12%] hidden h-px border-t border-dashed border-gold/60 md:block"
          />
          <ol className="relative grid gap-4 md:grid-cols-3 lg:gap-5">
            {gettingStarted.steps.map((step, index) => (
              <li key={step.title} className="relative">
                <Reveal index={index} className="h-full">
                  <div className="group flex h-full flex-col rounded-card border border-line bg-white p-5 shadow-soft sm:p-6">
                    <span className="relative grid size-12 place-items-center rounded-full border-2 border-gold bg-white font-display text-xl font-semibold text-navy transition-colors duration-[var(--motion-base)] group-hover:bg-gold">
                      {index + 1}
                    </span>
                    <h3 className="mt-4 text-lg leading-snug font-semibold">{step.title}</h3>
                    <p className="mt-2 text-[0.95rem] leading-relaxed text-slate-text">{step.text}</p>
                    <Link
                      href={step.link.href}
                      className="mt-auto inline-flex items-center gap-1.5 pt-4 text-sm font-semibold text-blue-bright"
                    >
                      {step.link.label}
                      <Icon name="arrow-right" className="size-4 transition-transform group-hover:translate-x-1" />
                    </Link>
                  </div>
                </Reveal>
              </li>
            ))}
          </ol>
        </div>
      </Container>
    </Section>
  );
}
