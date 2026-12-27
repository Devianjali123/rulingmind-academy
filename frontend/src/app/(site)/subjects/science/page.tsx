import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";
import Link from "next/link";
import type { CSSProperties } from "react";

import { BackgroundOrbs } from "@/components/decor/BackgroundOrbs";
import { Icon } from "@/components/illustrations/Icons";
import { PauseOffscreen } from "@/components/motion/PauseOffscreen";
import { Reveal } from "@/components/motion/Reveal";
import { boardStyles } from "@/components/site/cards/BoardCard";
import { CmsCtaBand, CmsPageHero, OrderedSections } from "@/components/site/CmsBlocks";
import { PendingContent } from "@/components/site/PendingContent";
import { SectionHeading } from "@/components/site/SectionHeading";
import { SubjectCompanion } from "@/components/site/SubjectCompanion";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { boardDisclaimer, boards, visible } from "@/content/academics";
import { subjectPages } from "@/content/pages/subjects";
import { cn } from "@/lib/cn";

const page = subjectPages.science;
const { sections } = page;

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: page.meta.title,
  description: page.meta.description,
};

/** Decorative orbit at the centre of the "at a glance" constellation. */
function GlanceOrbit({ label }: { label: string }) {
  return (
    <PauseOffscreen aria-hidden="true" className="relative mx-auto hidden size-56 lg:block">
      <svg viewBox="0 0 220 220" className="absolute inset-0 size-full" role="presentation">
        <circle cx="110" cy="110" r="104" fill="none" stroke="#FFFFFF" strokeOpacity="0.1" />
        <g className="spin-slow" style={{ "--spin-duration": "60s" } as CSSProperties}>
          <circle
            cx="110"
            cy="110"
            r="86"
            fill="none"
            stroke="#C49A42"
            strokeOpacity="0.5"
            strokeDasharray="2 8"
            strokeLinecap="round"
          />
          <circle cx="196" cy="110" r="5" fill="#E3C27A" />
          <circle cx="24" cy="110" r="3" fill="#FFFFFF" fillOpacity="0.7" />
        </g>
        <circle cx="110" cy="110" r="62" fill="#FFFFFF" fillOpacity="0.05" stroke="#FFFFFF" strokeOpacity="0.2" />
      </svg>
      <div className="absolute inset-0 grid place-items-center text-center">
        <div>
          <p className="font-display text-5xl font-bold text-gold-gradient">10</p>
          <p className="mt-1 text-sm font-semibold tracking-[0.16em] text-white/70 uppercase">{label}</p>
        </div>
      </div>
    </PauseOffscreen>
  );
}

/** At a glance: dark "lab" panel, facts arranged around a central orbit. */
function GlanceSection() {
  const section = sections.glance;
  const facts = visible(section.facts);
  const half = Math.ceil(facts.length / 2);
  const columns = [facts.slice(0, half), facts.slice(half)];

  const factCard = (fact: (typeof facts)[number], index: number, align: "left" | "right") => (
    <li key={fact.label}>
      <Reveal index={index} className="h-full">
        <div
          className={cn(
            "glass-dark flex h-full items-center gap-4 rounded-card p-5",
            align === "left" && "lg:flex-row-reverse lg:text-right",
          )}
        >
          <span className="grid size-11 shrink-0 place-items-center rounded-full bg-gold/15 text-gold-light ring-1 ring-gold/40">
            <Icon name={fact.icon} className="size-5" />
          </span>
          <div>
            <p className="text-xs font-semibold tracking-[0.14em] text-gold-light uppercase">{fact.label}</p>
            <p className="mt-1 font-medium">{fact.value}</p>
          </div>
        </div>
      </Reveal>
    </li>
  );

  return (
    <Section tone="dark" spacing="compact" aria-labelledby="science-glance-heading">
      <BackgroundOrbs />
      <div aria-hidden="true" className="bg-grid-dark mask-fade pointer-events-none absolute inset-0 -z-10" />
      <Container>
        <SectionHeading
          id="science-glance-heading"
          eyebrow={section.eyebrow}
          heading={section.heading}
          tone="dark"
          align="center"
        />
        <div className="mt-7 grid items-center gap-4 lg:grid-cols-[1fr_auto_1fr] lg:gap-8">
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-1">
            {columns[0].map((fact, index) => factCard(fact, index, "left"))}
          </ul>
          <GlanceOrbit label={page.hero.title} />
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-1">
            {columns[1].map((fact, index) => factCard(fact, index + half, "right"))}
          </ul>
        </div>
      </Container>
    </Section>
  );
}

/** By board: periodic-table style tiles with the board name as the large heading. */
function BoardsSection() {
  const section = sections.boards;
  return (
    <Section id="boards" tone="mist" spacing="compact" aria-labelledby="science-boards-heading">
      <Container>
        <SectionHeading id="science-boards-heading" eyebrow={section.eyebrow} heading={section.heading}>
          <p className="mt-3 text-lg text-slate-text">{section.intro}</p>
        </SectionHeading>
        <ul className="mt-6 grid gap-4 sm:grid-cols-3 lg:gap-5">
          {visible(boards).map((board, index) => {
            const style = boardStyles[board.motif];
            return (
              <li key={board.id}>
                <Reveal index={index} className="h-full">
                  <div className="group hover-lift h-full rounded-card">
                    <article className="relative flex h-full flex-col overflow-hidden rounded-card border border-line bg-white p-5 shadow-soft has-[a:focus-visible]:ring-2 has-[a:focus-visible]:ring-blue-bright has-[a:focus-visible]:ring-offset-2 sm:p-6">
                      <span
                        aria-hidden="true"
                        className={cn("absolute inset-x-0 top-0 h-1.5 bg-linear-to-r", style.accent)}
                      />
                      <div aria-hidden="true" className="flex items-start justify-between text-sm text-slate-text">
                        <span className="font-semibold">{index + 1}</span>
                        <span className="font-display italic">10</span>
                      </div>
                      <h3 className="mt-5 font-display text-3xl leading-tight font-bold text-navy transition-colors duration-[var(--motion-base)] group-hover:text-gold-dark lg:text-4xl">
                        {board.name}
                      </h3>
                      <span
                        aria-hidden="true"
                        className={cn("mt-3 block h-0.5 w-10 rounded-full bg-linear-to-r", style.accent)}
                      />
                      <p className="mt-3 text-sm text-slate-text">{board.fullName}</p>
                      <Link
                        href={board.href}
                        className="mt-auto inline-flex items-center gap-1.5 pt-4 text-sm font-semibold text-blue-bright after:absolute after:inset-0 after:z-10"
                      >
                        {section.linkPrefix} {board.name}
                        <Icon name="arrow-right" className="size-4 transition-transform group-hover:translate-x-1" />
                      </Link>
                    </article>
                  </div>
                </Reveal>
              </li>
            );
          })}
        </ul>
        {section.disclaimerVisible && (
          <p className="mt-6 flex max-w-3xl gap-3 text-sm leading-relaxed text-slate-text">
            <Icon name="document" className="size-5 shrink-0 text-gold-dark" />
            {boardDisclaimer}
          </p>
        )}
      </Container>
    </Section>
  );
}

function SyllabusSection() {
  const section = sections.syllabus;
  return (
    <Section tone="light" spacing="compact" aria-label={section.title}>
      <Container>
        <Reveal>
          <PendingContent title={section.title}>
            <p>{section.text}</p>
          </PendingContent>
        </Reveal>
      </Container>
    </Section>
  );
}

function RelatedSection() {
  const section = sections.related;
  return <SubjectCompanion id="science-related-heading" tone="mist" {...section} />;
}

function OwnSciencePage() {
  return (
    <>
      <CmsPageHero hero={page.hero} breadcrumbs={page.breadcrumbs} />
      <OrderedSections
        sections={sections}
        render={{ glance: GlanceSection, boards: BoardsSection, syllabus: SyllabusSection, related: RelatedSection }}
      />
      <CmsCtaBand id="science-cta-heading" cta={page.cta} />
    </>
  );
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/subjects/science", ownMetadata);

export default function SciencePage() {
  return (
    <CmsOr path="/subjects/science">
      <OwnSciencePage />
    </CmsOr>
  );
}
