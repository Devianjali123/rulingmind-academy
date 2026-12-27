import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";
import Link from "next/link";

import { Icon } from "@/components/illustrations/Icons";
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

const page = subjectPages.mathematics;
const { sections } = page;

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: page.meta.title,
  description: page.meta.description,
};

/** At a glance: graph-paper sheet with four fact tiles. */
function GlanceSection() {
  const section = sections.glance;
  return (
    <Section tone="light" spacing="compact" aria-labelledby="maths-glance-heading">
      <div aria-hidden="true" className="bg-grid-light mask-fade pointer-events-none absolute inset-0 -z-10" />
      <Container>
        <SectionHeading id="maths-glance-heading" eyebrow={section.eyebrow} heading={section.heading} />
        <ul className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4 lg:gap-5">
          {visible(section.facts).map((fact, index) => (
            <li key={fact.label}>
              <Reveal index={index} className="h-full">
                <div className="group hover-lift relative h-full overflow-hidden rounded-card border border-line bg-white p-5 shadow-soft">
                  <span
                    aria-hidden="true"
                    className="absolute inset-x-0 top-0 h-1 bg-linear-to-r from-gold to-gold-light"
                  />
                  <span
                    aria-hidden="true"
                    className="absolute top-3 right-4 font-display text-sm text-slate-text/50 italic"
                  >
                    ({index + 1})
                  </span>
                  <span className="grid size-10 place-items-center rounded-lg border border-line bg-mist text-navy transition-colors duration-[var(--motion-base)] group-hover:border-gold group-hover:bg-gold/15">
                    <Icon name={fact.icon} className="size-5" />
                  </span>
                  <p className="mt-4 text-xs font-semibold tracking-[0.14em] text-slate-text uppercase">{fact.label}</p>
                  <p className="mt-1 font-medium text-navy">{fact.value}</p>
                </div>
              </Reveal>
            </li>
          ))}
        </ul>
      </Container>
    </Section>
  );
}

/** By board: a comparison table on wider screens, stacked rows on phones. */
function BoardsSection() {
  const section = sections.boards;
  const list = visible(boards);
  return (
    <Section id="boards" tone="mist" spacing="compact" aria-labelledby="maths-boards-heading">
      <Container>
        <SectionHeading id="maths-boards-heading" eyebrow={section.eyebrow} heading={section.heading}>
          <p className="mt-3 text-lg text-slate-text">{section.intro}</p>
        </SectionHeading>

        <Reveal className="mt-6">
          <ul className="overflow-hidden rounded-panel border border-line bg-white shadow-soft">
            {list.map((board) => {
              const style = boardStyles[board.motif];
              return (
                <li key={board.id} className="group relative border-b border-line last:border-b-0">
                  <div className="grid items-center gap-3 p-5 transition-colors duration-[var(--motion-base)] group-hover:bg-mist/60 has-[a:focus-visible]:bg-mist/60 sm:grid-cols-[auto_1fr_auto] sm:gap-6 sm:px-6">
                    <span
                      className={cn(
                        "grid size-12 place-items-center rounded-xl bg-linear-to-br shadow-raised",
                        style.accent,
                        style.iconText,
                      )}
                    >
                      <Icon name={style.icon} className="size-5" />
                    </span>
                    <div>
                      <p className="font-display text-xl font-semibold">{board.name}</p>
                      <p className="mt-0.5 text-sm text-slate-text">{board.fullName}</p>
                    </div>
                    <Link
                      href={board.href}
                      className="inline-flex items-center gap-1.5 text-sm font-semibold text-blue-bright after:absolute after:inset-0 after:z-10"
                    >
                      {section.linkPrefix} {board.name}
                      <Icon name="arrow-right" className="size-4 transition-transform group-hover:translate-x-1" />
                    </Link>
                  </div>
                </li>
              );
            })}
          </ul>
        </Reveal>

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
  return <SubjectCompanion id="maths-related-heading" tone="mist" {...section} />;
}

function OwnMathematicsPage() {
  return (
    <>
      <CmsPageHero hero={page.hero} breadcrumbs={page.breadcrumbs} />
      <OrderedSections
        sections={sections}
        render={{ glance: GlanceSection, boards: BoardsSection, syllabus: SyllabusSection, related: RelatedSection }}
      />
      <CmsCtaBand id="maths-cta-heading" cta={page.cta} />
    </>
  );
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/subjects/mathematics", ownMetadata);

export default function MathematicsPage() {
  return (
    <CmsOr path="/subjects/mathematics">
      <OwnMathematicsPage />
    </CmsOr>
  );
}
