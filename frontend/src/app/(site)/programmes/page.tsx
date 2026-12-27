import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";
import Link from "next/link";
import type { CSSProperties } from "react";

import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { ProgrammeCard } from "@/components/site/cards/ProgrammeCard";
import { CmsCtaBand, CmsPageHero, OrderedSections } from "@/components/site/CmsBlocks";
import { PendingContent } from "@/components/site/PendingContent";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { programmes, visible } from "@/content/academics";
import { programmesPage } from "@/content/pages/programmes";

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: programmesPage.meta.title,
  description: programmesPage.meta.description,
};

const { sections } = programmesPage;

/** Roadmap: a Class 6–12 track split into the three bands, each with its card. */
function RoadmapSection() {
  const section = sections.roadmap;
  const bands = visible(programmes);
  const columns = bands.map((band) => `${band.classLevels.length}fr`).join(" ");

  return (
    <Section tone="light" spacing="compact" aria-labelledby="prog-roadmap-heading">
      <Container>
        <SectionHeading id="prog-roadmap-heading" eyebrow={section.eyebrow} heading={section.heading}>
          <p className="mt-3 text-lg text-slate-text">{section.intro}</p>
        </SectionHeading>

        <div
          className="mt-7 grid gap-x-4 gap-y-8 md:[grid-template-columns:var(--cols)]"
          style={{ "--cols": columns } as CSSProperties}
        >
          {bands.map((band, bandIndex) => (
            <Reveal key={band.id} index={bandIndex} className="flex flex-col">
              {/* Track with class nodes (all equal) */}
              <div className="relative">
                <span
                  aria-hidden="true"
                  className="track-line absolute top-5 right-0 left-0 h-1 rounded-full md:-mx-2"
                />
                <ul aria-label={`${band.name}: ${band.classes}`} className="relative flex justify-around">
                  {band.classLevels.map((classLevel) => (
                    <li key={classLevel.number}>
                      <Link href={classLevel.href} className="group flex flex-col items-center rounded-full p-0.5">
                        <span className="track-node grid size-11 place-items-center rounded-full border-2 border-gold/70 bg-white font-display text-lg font-semibold text-navy shadow-soft">
                          <span className="sr-only">{section.classLabel} </span>
                          {classLevel.number}
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="mt-5 flex-1">
                <ProgrammeCard {...band} />
              </div>
            </Reveal>
          ))}
        </div>
      </Container>
    </Section>
  );
}

/** What every class includes: approved general facts only. */
function IncludedSection() {
  const section = sections.included;
  return (
    <Section tone="mist" spacing="compact" aria-labelledby="prog-included-heading">
      <div
        aria-hidden="true"
        className="bg-dots-light mask-fade pointer-events-none absolute inset-0 -z-10 opacity-60"
      />
      <Container>
        <SectionHeading id="prog-included-heading" eyebrow={section.eyebrow} heading={section.heading} />
        <ul className="mt-6 grid gap-4 sm:grid-cols-3">
          {visible(section.items).map((item, index) => (
            <li key={item.title}>
              <Reveal index={index} className="h-full">
                <div className="card-premium flex h-full items-start gap-4 rounded-card border border-line bg-white p-5 shadow-soft">
                  <span className="icon-tile grid size-11 shrink-0 place-items-center rounded-xl bg-navy text-gold-light">
                    <Icon name={item.icon} className="size-5" />
                  </span>
                  <div>
                    <h3 className="font-sans text-base font-semibold">{item.title}</h3>
                    <p className="mt-1 text-sm leading-relaxed text-slate-text">{item.text}</p>
                  </div>
                </div>
              </Reveal>
            </li>
          ))}
        </ul>
      </Container>
    </Section>
  );
}

function DetailsSection() {
  const section = sections.details;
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

function OwnProgrammesPage() {
  return (
    <>
      <CmsPageHero hero={programmesPage.hero} breadcrumbs={programmesPage.breadcrumbs} />
      <OrderedSections
        sections={sections}
        render={{ roadmap: RoadmapSection, included: IncludedSection, details: DetailsSection }}
      />
      <CmsCtaBand id="prog-cta-heading" cta={programmesPage.cta} />
    </>
  );
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/programmes", ownMetadata);

export default function ProgrammesPage() {
  return (
    <CmsOr path="/programmes">
      <OwnProgrammesPage />
    </CmsOr>
  );
}
