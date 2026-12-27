import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";

import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { CmsCtaBand, CmsPageHero, CmsTextLink, OrderedSections } from "@/components/site/CmsBlocks";
import { PendingContent } from "@/components/site/PendingContent";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { visible } from "@/content/academics";
import type { CmsLink } from "@/content/types";
import { teachingMethodPage } from "@/content/pages/teaching-method";
import { cn } from "@/lib/cn";

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: teachingMethodPage.meta.title,
  description: teachingMethodPage.meta.description,
};

const { sections } = teachingMethodPage;

/** Three values as a vertical journey: alternating stages on desktop. */
function ValuesSection() {
  const section = sections.values;
  const items = visible(section.items);
  return (
    <Section tone="mist" spacing="compact" aria-labelledby="tm-values-heading">
      <Container>
        <SectionHeading id="tm-values-heading" eyebrow={section.eyebrow} heading={section.heading} align="center">
          <p className="mt-3 text-lg text-slate-text">{section.intro}</p>
        </SectionHeading>

        <ol className="relative mx-auto mt-10 max-w-4xl">
          {/* Journey line: left on phones, centred on desktop */}
          <span
            aria-hidden="true"
            className="absolute top-2 bottom-2 left-[1.375rem] w-px bg-linear-to-b from-gold via-gold/50 to-gold md:left-1/2"
          />
          {items.map((value, index) => {
            const right = index % 2 === 1;
            const stage = String(index + 1).padStart(2, "0");
            return (
              <li key={value.title} className="relative pb-8 pl-16 last:pb-0 md:grid md:grid-cols-2 md:gap-14 md:pl-0">
                <span className="absolute top-1 left-0 grid size-11 place-items-center rounded-full bg-navy font-display text-lg font-semibold text-gold-light shadow-raised ring-4 ring-mist md:left-1/2 md:-translate-x-1/2">
                  <span className="sr-only">{section.stageLabel} </span>
                  {index + 1}
                </span>
                <Reveal index={index} className={cn(right && "md:col-start-2")}>
                  <div className="group hover-lift rounded-card">
                    <div
                      className={cn(
                        "relative overflow-hidden rounded-card border border-line bg-white p-5 shadow-soft sm:p-6",
                        !right && "md:text-right",
                      )}
                    >
                      <span
                        aria-hidden="true"
                        className={cn(
                          "pointer-events-none absolute top-2 font-display text-6xl leading-none font-bold text-navy/[0.06] select-none",
                          right ? "right-3" : "right-3 md:right-auto md:left-3",
                        )}
                      >
                        {stage}
                      </span>
                      <div className={cn("relative flex items-center gap-3", !right && "md:flex-row-reverse")}>
                        <span className="grid size-10 place-items-center rounded-xl bg-gold/15 text-gold-dark transition-transform duration-[var(--motion-smooth)] group-hover:scale-110">
                          <Icon name={value.icon} className="size-5" />
                        </span>
                        <h3 className="text-2xl font-semibold">{value.title}</h3>
                      </div>
                      <p className="relative mt-3 leading-relaxed text-slate-text">{value.text}</p>
                    </div>
                  </div>
                </Reveal>
              </li>
            );
          })}
        </ol>
      </Container>
    </Section>
  );
}

/** How it is offered: three cards; the learning portal card is highlighted. */
function DeliverySection() {
  const section = sections.delivery;
  return (
    <Section tone="light" spacing="compact" aria-labelledby="tm-delivery-heading">
      <Container>
        <SectionHeading id="tm-delivery-heading" eyebrow={section.eyebrow} heading={section.heading} />
        <ul className="mt-6 grid gap-4 md:grid-cols-3 lg:gap-5">
          {visible(section.items).map((item, index) => {
            const link: CmsLink = item.link;
            const highlight = Boolean(link.external);
            return (
              <li key={item.title}>
                <Reveal index={index} className="h-full">
                  <div
                    data-tone={highlight ? "dark" : undefined}
                    className={cn(
                      "relative flex h-full flex-col overflow-hidden rounded-card p-5 sm:p-6",
                      highlight
                        ? "bg-brand-gradient text-white shadow-floating ring-1 ring-gold/40"
                        : "border border-line bg-white shadow-soft",
                    )}
                  >
                    {highlight && (
                      <div
                        aria-hidden="true"
                        className="absolute -top-14 -right-14 size-40 rounded-full bg-gold/25 blur-2xl"
                      />
                    )}
                    <span
                      className={cn(
                        "relative grid size-11 place-items-center rounded-xl",
                        highlight ? "bg-gold text-navy" : "bg-mist text-navy",
                      )}
                    >
                      <Icon name={item.icon} className="size-5" />
                    </span>
                    <h3 className="relative mt-4 text-xl font-semibold">{item.title}</h3>
                    <p
                      className={cn(
                        "relative mt-1.5 flex-1 text-sm leading-relaxed",
                        highlight ? "text-white/80" : "text-slate-text",
                      )}
                    >
                      {item.text}
                    </p>
                    <div className="relative mt-4">
                      <CmsTextLink
                        link={link}
                        className={cn(
                          "group inline-flex items-center gap-1.5 text-sm font-semibold",
                          highlight ? "text-gold-light hover:text-white" : "text-blue-bright hover:text-navy",
                        )}
                      />
                    </div>
                  </div>
                </Reveal>
              </li>
            );
          })}
        </ul>
      </Container>
    </Section>
  );
}

function DetailsSection() {
  const section = sections.details;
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

function OwnTeachingMethodPage() {
  return (
    <>
      <CmsPageHero hero={teachingMethodPage.hero} breadcrumbs={teachingMethodPage.breadcrumbs} />
      <OrderedSections
        sections={sections}
        render={{ values: ValuesSection, delivery: DeliverySection, details: DetailsSection }}
      />
      <CmsCtaBand id="tm-cta-heading" cta={teachingMethodPage.cta} />
    </>
  );
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/teaching-method", ownMetadata);

export default function TeachingMethodPage() {
  return (
    <CmsOr path="/teaching-method">
      <OwnTeachingMethodPage />
    </CmsOr>
  );
}
