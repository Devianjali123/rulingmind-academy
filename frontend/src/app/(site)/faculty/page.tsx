import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";
import Link from "next/link";

import { BackgroundOrbs } from "@/components/decor/BackgroundOrbs";
import { Icon } from "@/components/illustrations/Icons";
import { SubjectArt } from "@/components/illustrations/SubjectArt";
import { Reveal } from "@/components/motion/Reveal";
import { CmsCtaBand, CmsPageHero, CmsTextLink, OrderedSections } from "@/components/site/CmsBlocks";
import { PendingContent } from "@/components/site/PendingContent";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { Section } from "@/components/ui/Section";
import { visible } from "@/content/academics";
import { facultyPage } from "@/content/pages/faculty";

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: facultyPage.meta.title,
  description: facultyPage.meta.description,
};

const { sections } = facultyPage;

/** Subject areas: two tall panels, artwork banner above a pending profile slot. */
function SubjectsSection() {
  const section = sections.subjects;
  return (
    <Section tone="light" spacing="compact" aria-labelledby="faculty-subjects-heading">
      <Container>
        <SectionHeading id="faculty-subjects-heading" eyebrow={section.eyebrow} heading={section.heading}>
          <p className="mt-3 text-lg text-slate-text">{section.intro}</p>
        </SectionHeading>
        <ul className="mt-6 grid gap-5 md:grid-cols-2 lg:gap-6">
          {visible(section.areas).map((area, index) => (
            <li key={area.title}>
              <Reveal index={index} className="h-full">
                <div className="group hover-lift h-full rounded-panel">
                  <article className="flex h-full flex-col overflow-hidden rounded-panel border border-line bg-white shadow-soft">
                    <div className="zoom-on-hover relative aspect-[2/1] overflow-hidden bg-brand-gradient">
                      <div className="image-reveal h-full">
                        <SubjectArt subject={area.subject} />
                      </div>
                      <span className="absolute top-3 left-3 rounded-full bg-gold px-2.5 py-0.5 text-[0.7rem] font-bold tracking-[0.14em] text-navy uppercase shadow-raised">
                        {area.level}
                      </span>
                    </div>
                    <div className="flex flex-1 flex-col p-5 sm:p-6">
                      <h3 className="text-2xl font-semibold">{area.title}</h3>
                      <div className="mt-4 flex items-center gap-4 rounded-card border border-dashed border-gold/50 bg-gold/[0.04] p-4">
                        <span
                          aria-hidden="true"
                          className="grid size-12 shrink-0 place-items-center rounded-full border-2 border-dashed border-navy/20 text-navy/40"
                        >
                          <Icon name="user" className="size-6" />
                        </span>
                        <div>
                          <p className="inline-flex items-center gap-1.5 text-[0.7rem] font-semibold tracking-[0.12em] text-gold-dark uppercase">
                            <span aria-hidden="true" className="size-1.5 rounded-full bg-gold" />
                            {section.pendingLabel}
                          </p>
                          <p className="mt-1 text-sm text-slate-text">{area.text}</p>
                        </div>
                      </div>
                      <div className="mt-auto pt-5">
                        <CmsTextLink link={area.link} />
                      </div>
                    </div>
                  </article>
                </div>
              </Reveal>
            </li>
          ))}
        </ul>
      </Container>
    </Section>
  );
}

function ProfilesSection() {
  const section = sections.profiles;
  return (
    <Section tone="mist" spacing="compact" aria-label={section.title}>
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

/** Values: dark band with the three values as gold-ringed badges. */
function ValuesSection() {
  const section = sections.values;
  return (
    <Section tone="dark" spacing="compact" aria-labelledby="faculty-values-heading">
      <BackgroundOrbs />
      <div aria-hidden="true" className="bg-grid-dark mask-fade pointer-events-none absolute inset-0 -z-10" />
      <Container className="grid items-center gap-8 lg:grid-cols-[1fr_auto] lg:gap-14">
        <Reveal>
          <Eyebrow className="text-gold-light">{section.eyebrow}</Eyebrow>
          <h2 id="faculty-values-heading" className="mt-3 text-3xl font-semibold sm:text-4xl">
            {section.heading}
          </h2>
          <p className="mt-3 max-w-xl text-lg text-white/80">{section.text}</p>
          <Link
            href={section.link.href}
            className="group mt-5 inline-flex items-center gap-1.5 text-sm font-semibold text-gold-light hover:text-white"
          >
            {section.link.label}
            <Icon name="arrow-right" className="size-4 transition-transform group-hover:translate-x-1" />
          </Link>
        </Reveal>
        <Reveal index={1}>
          <ul className="flex flex-wrap gap-3 sm:gap-4">
            {visible(section.items).map((value) => (
              <li
                key={value.title}
                className="glass-dark flex items-center gap-3 rounded-full py-2 pr-5 pl-2 transition-transform duration-[var(--motion-base)] hover:-translate-y-0.5"
              >
                <span className="grid size-10 place-items-center rounded-full bg-gold text-navy shadow-glow-gold">
                  <Icon name={value.icon} className="size-5" />
                </span>
                <span className="font-display text-lg font-semibold">{value.title}</span>
              </li>
            ))}
          </ul>
        </Reveal>
      </Container>
    </Section>
  );
}

function OwnFacultyPage() {
  return (
    <>
      <CmsPageHero hero={facultyPage.hero} breadcrumbs={facultyPage.breadcrumbs} />
      <OrderedSections
        sections={sections}
        render={{ subjects: SubjectsSection, profiles: ProfilesSection, values: ValuesSection }}
      />
      <CmsCtaBand id="faculty-cta-heading" cta={facultyPage.cta} />
    </>
  );
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/faculty", ownMetadata);

export default function FacultyPage() {
  return (
    <CmsOr path="/faculty">
      <OwnFacultyPage />
    </CmsOr>
  );
}
