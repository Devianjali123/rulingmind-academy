import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";
import Link from "next/link";

import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { ClassSelector } from "@/components/site/ClassSelector";
import { CmsButton, CmsCtaBand, CmsPageHero, OrderedSections } from "@/components/site/CmsBlocks";
import { PendingContent } from "@/components/site/PendingContent";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { visible } from "@/content/academics";
import { admissionsPage, type AdmissionStatus } from "@/content/pages/admissions";
import { cn } from "@/lib/cn";

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: admissionsPage.meta.title,
  description: admissionsPage.meta.description,
};

const { sections } = admissionsPage;

/** Status board: confirmed facts beside items awaiting approval. */
function StatusSection() {
  const section = sections.status;
  const items = visible(section.items);
  const columns = (["confirmed", "awaiting"] as const satisfies readonly AdmissionStatus[]).map((status) => ({
    status,
    label: section.statusLabels[status],
    items: items.filter((item) => item.status === status),
  }));

  return (
    <Section
      id="admissions-status"
      tone="light"
      spacing="compact"
      aria-labelledby="adm-status-heading"
      className="scroll-mt-20"
    >
      <Container>
        <SectionHeading id="adm-status-heading" eyebrow={section.eyebrow} heading={section.heading}>
          <p className="mt-3 text-lg text-slate-text">{section.intro}</p>
        </SectionHeading>

        <div className="mt-6 grid gap-5 lg:grid-cols-2 lg:gap-6">
          {columns.map((column, columnIndex) => {
            const confirmed = column.status === "confirmed";
            return (
              <Reveal key={column.status} index={columnIndex} className="h-full">
                <div
                  className={cn(
                    "h-full rounded-panel p-4 sm:p-5",
                    confirmed ? "bg-mist" : "border border-dashed border-gold/50 bg-gold/[0.04]",
                  )}
                >
                  <h3 className="flex items-center justify-between gap-3 px-1 pb-4">
                    <span className="inline-flex items-center gap-2 font-display text-xl font-semibold">
                      <span
                        aria-hidden="true"
                        className={cn(
                          "grid size-7 place-items-center rounded-full",
                          confirmed ? "bg-navy text-gold-light" : "border-2 border-dashed border-gold text-gold-dark",
                        )}
                      >
                        {confirmed ? (
                          <Icon name="check" className="size-4" />
                        ) : (
                          <span className="size-1.5 rounded-full bg-gold" />
                        )}
                      </span>
                      {column.label}
                    </span>
                    <span className="rounded-full bg-white px-2.5 py-0.5 text-sm font-semibold text-slate-text shadow-soft">
                      {column.items.length}
                    </span>
                  </h3>
                  <ul className="space-y-2.5">
                    {column.items.map((item) => (
                      <li
                        key={item.label}
                        className={cn(
                          "group flex items-start gap-4 rounded-card p-4 transition-transform duration-[var(--motion-base)] ease-[var(--ease-premium)] hover:-translate-y-0.5",
                          confirmed ? "bg-white shadow-soft" : "border border-dashed border-navy/15 bg-white/70",
                        )}
                      >
                        <span
                          className={cn(
                            "grid size-10 shrink-0 place-items-center rounded-xl",
                            confirmed ? "bg-navy text-gold-light" : "bg-gold/15 text-gold-deep",
                          )}
                        >
                          <Icon name={item.icon} className="size-5" />
                        </span>
                        <div className="min-w-0 flex-1">
                          <p className="text-xs font-semibold tracking-[0.14em] text-slate-text uppercase">
                            {item.label}
                          </p>
                          <p className={cn("mt-0.5", confirmed ? "font-medium text-navy" : "text-slate-text")}>
                            {item.value}
                          </p>
                        </div>
                        <span className="sr-only">({column.label})</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </Reveal>
            );
          })}
        </div>
      </Container>
    </Section>
  );
}

/** Programme availability: all seven classes, each linking to its page. */
function ProgrammesSection() {
  const section = sections.programmes;
  return (
    <Section tone="mist" spacing="compact" aria-labelledby="adm-programmes-heading">
      <Container>
        <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
          <SectionHeading id="adm-programmes-heading" eyebrow={section.eyebrow} heading={section.heading}>
            <p className="mt-3 text-lg text-slate-text">{section.intro}</p>
          </SectionHeading>
          <CmsButton link={section.link} className="shrink-0 self-start md:self-end" />
        </div>
        <ClassSelector className="mt-6" />
      </Container>
    </Section>
  );
}

/** In the meantime: a connected strip of three linked steps. */
function ExploreSection() {
  const section = sections.explore;
  const steps = visible(section.steps);
  return (
    <Section tone="light" spacing="compact" aria-labelledby="adm-explore-heading">
      <Container>
        <SectionHeading id="adm-explore-heading" eyebrow={section.eyebrow} heading={section.heading}>
          <p className="mt-3 text-lg text-slate-text">{section.intro}</p>
        </SectionHeading>
        <Reveal className="mt-8">
          <ol className="grid overflow-hidden rounded-panel border border-line bg-white shadow-soft md:grid-cols-3">
            {steps.map((step, index) => (
              <li
                key={step.title}
                className="group relative border-line p-5 transition-colors duration-[var(--motion-base)] hover:bg-mist/60 has-[a:focus-visible]:bg-mist/60 max-md:border-b max-md:last:border-b-0 sm:p-6 md:border-r md:last:border-r-0"
              >
                <div className="flex items-center gap-3">
                  <span className="grid size-11 place-items-center rounded-full bg-brand-gradient text-gold-light shadow-raised transition-transform duration-[var(--motion-smooth)] group-hover:scale-110">
                    <Icon name={step.icon} className="size-5" />
                  </span>
                  <span aria-hidden="true" className="font-display text-3xl font-semibold text-navy/15">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                </div>
                <h3 className="mt-4 text-xl font-semibold">{step.title}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-slate-text">{step.text}</p>
                <Link
                  href={step.link.href}
                  className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-blue-bright after:absolute after:inset-0 after:z-10"
                >
                  {step.link.label}
                  <Icon name="arrow-right" className="size-4 transition-transform group-hover:translate-x-1" />
                </Link>
                {index < steps.length - 1 && (
                  <span
                    aria-hidden="true"
                    className="absolute top-1/2 -right-3.5 z-20 hidden size-7 -translate-y-1/2 place-items-center rounded-full border border-line bg-white text-gold-dark shadow-soft md:grid"
                  >
                    <Icon name="arrow-right" className="size-3.5" />
                  </span>
                )}
              </li>
            ))}
          </ol>
        </Reveal>
      </Container>
    </Section>
  );
}

function ProcedureSection() {
  const section = sections.procedure;
  return (
    <Section tone="mist" spacing="compact" aria-label={section.title}>
      <Container>
        <Reveal>
          <PendingContent title={section.title}>
            <p>{section.text}</p>
            <p className="mt-4 flex items-center gap-2 text-sm font-medium text-navy">
              <Icon name="shield" className="size-5 shrink-0 text-gold-dark" />
              {section.note}
            </p>
          </PendingContent>
        </Reveal>
      </Container>
    </Section>
  );
}

function OwnAdmissionsPage() {
  return (
    <>
      <CmsPageHero hero={admissionsPage.hero} breadcrumbs={admissionsPage.breadcrumbs} />
      <OrderedSections
        sections={sections}
        render={{
          status: StatusSection,
          programmes: ProgrammesSection,
          explore: ExploreSection,
          procedure: ProcedureSection,
        }}
      />
      <CmsCtaBand id="adm-cta-heading" cta={admissionsPage.cta} />
    </>
  );
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/admissions", ownMetadata);

export default function AdmissionsPage() {
  return (
    <CmsOr path="/admissions">
      <OwnAdmissionsPage />
    </CmsOr>
  );
}
