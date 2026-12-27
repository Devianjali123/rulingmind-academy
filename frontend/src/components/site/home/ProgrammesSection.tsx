import Link from "next/link";

import { Icon } from "@/components/illustrations/Icons";
import { ClassSelector } from "@/components/site/ClassSelector";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { home } from "@/content/home";

/**
 * 4. Programmes and classes: the three bands with all seven classes (6–12).
 * Each class links to its page; all seven classes are presented equally.
 */
export function ProgrammesSection() {
  const { programmes: section } = home;

  return (
    <Section id="classes" tone="light" spacing="compact" aria-labelledby="programmes-heading" className="scroll-mt-20">
      <div
        aria-hidden="true"
        className="bg-dots-light mask-fade pointer-events-none absolute inset-0 -z-10 opacity-70"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute top-10 left-1/2 -z-10 size-[26rem] -translate-x-1/2 rounded-full bg-gold/10 blur-3xl"
      />
      <Container>
        <div className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
          <SectionHeading id="programmes-heading" eyebrow={section.eyebrow} heading={section.heading}>
            <p className="mt-3 text-lg text-slate-text">{section.intro}</p>
          </SectionHeading>
          <Link
            href={section.link.href}
            className="group inline-flex shrink-0 items-center gap-1.5 text-sm font-semibold text-blue-bright hover:text-navy"
          >
            <span className="link-underline">{section.link.label}</span>
            <Icon name="arrow-right" className="size-4 transition-transform group-hover:translate-x-1" />
          </Link>
        </div>
        <ClassSelector className="mt-6" />
      </Container>
    </Section>
  );
}
