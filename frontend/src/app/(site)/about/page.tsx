import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";
import Link from "next/link";

import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { CmsCtaBand, CmsPageHero, CmsTextLink, OrderedSections } from "@/components/site/CmsBlocks";
import { PendingContent } from "@/components/site/PendingContent";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { Section } from "@/components/ui/Section";
import { visible } from "@/content/academics";
import { aboutPage } from "@/content/pages/about";
import { cn } from "@/lib/cn";

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: aboutPage.meta.title,
  description: aboutPage.meta.description,
};

const { sections } = aboutPage;

/** Who we are: large statement beside a stacked fact list. */
function IdentitySection() {
  const section = sections.identity;
  return (
    <Section tone="light" spacing="compact" aria-labelledby="about-identity-heading">
      <Container className="grid gap-10 lg:grid-cols-[1.15fr_0.85fr] lg:items-center lg:gap-16">
        <Reveal>
          <Eyebrow className="text-slate-text">{section.eyebrow}</Eyebrow>
          <h2 id="about-identity-heading" className="mt-4 text-3xl font-semibold sm:text-4xl lg:text-5xl">
            {section.heading}
          </h2>
          <blockquote className="relative mt-8 border-l-2 border-gold pl-6">
            <span
              aria-hidden="true"
              className="absolute -top-6 -left-1 font-display text-7xl leading-none text-gold/30"
            >
              “
            </span>
            <p className="font-display text-2xl leading-snug text-navy sm:text-3xl">{section.statement}</p>
          </blockquote>
        </Reveal>

        <Reveal index={1}>
          <dl className="overflow-hidden rounded-panel border border-line bg-white shadow-soft">
            {visible(section.facts).map((fact) => (
              // Only <dt> and <dd> inside each group (valid list markup, WCAG 1.3.1). The icon sits inside the
              // term, placed where the former first column was; the minimum height keeps each row at least as
              // tall as the icon (icon 2.75rem + padding, + 1px border except on the last row): same look.
              <div
                key={fact.label}
                className="group relative flex min-h-[calc(5.25rem+1px)] flex-col justify-center border-b border-line p-5 pl-20 last:min-h-[5.25rem] last:border-b-0 sm:min-h-[calc(5.75rem+1px)] sm:p-6 sm:pl-[5.25rem] sm:last:min-h-[5.75rem]"
              >
                <dt className="text-xs font-semibold tracking-[0.14em] text-slate-text uppercase">
                  <span className="absolute top-1/2 left-5 grid size-11 -translate-y-1/2 place-items-center rounded-xl bg-mist text-navy transition-colors duration-[var(--motion-base)] group-hover:bg-navy group-hover:text-gold-light sm:left-6">
                    <Icon name={fact.icon} className="size-5" />
                  </span>
                  {fact.label}
                </dt>
                <dd className="mt-0.5 font-medium text-navy">{fact.value}</dd>
              </div>
            ))}
          </dl>
        </Reveal>
      </Container>
    </Section>
  );
}

/** Our values: cards with oversized outlined initials. */
function ValuesSection() {
  const section = sections.values;
  return (
    <Section tone="mist" spacing="compact" aria-labelledby="about-values-heading">
      <Container>
        <SectionHeading id="about-values-heading" eyebrow={section.eyebrow} heading={section.heading}>
          <p className="mt-3 text-lg text-slate-text">{section.intro}</p>
        </SectionHeading>
        <ol className="mt-6 grid gap-4 md:grid-cols-3 lg:gap-5">
          {visible(section.items).map((value, index) => (
            <li key={value.title}>
              <Reveal index={index} className="h-full">
                <div className="group hover-lift relative h-full overflow-hidden rounded-card border border-line bg-white p-6 shadow-soft">
                  <span
                    aria-hidden="true"
                    className="pointer-events-none absolute -right-2 -bottom-5 font-display text-[8rem] leading-none font-bold text-transparent select-none [-webkit-text-stroke:1.5px_rgba(196,154,66,0.35)]"
                  >
                    {value.title.charAt(0)}
                  </span>
                  <span className="relative grid size-11 place-items-center rounded-full bg-navy text-gold-light ring-4 ring-gold/20 transition-transform duration-[var(--motion-smooth)] group-hover:scale-110">
                    <Icon name={value.icon} className="size-5" />
                  </span>
                  <h3 className="relative mt-5 text-2xl font-semibold">{value.title}</h3>
                  <p className="relative mt-2 max-w-[22ch] leading-relaxed text-slate-text">{value.text}</p>
                </div>
              </Reveal>
            </li>
          ))}
        </ol>
      </Container>
    </Section>
  );
}

/** What the Academy offers now: bento grid, Class 10 as the feature tile. */
function OfferSection() {
  const section = sections.offer;
  const cards = visible(section.cards);
  return (
    <Section tone="light" spacing="compact" aria-labelledby="about-offer-heading">
      <Container>
        <SectionHeading id="about-offer-heading" eyebrow={section.eyebrow} heading={section.heading}>
          <p className="mt-3 text-lg text-slate-text">{section.intro}</p>
        </SectionHeading>
        <ul className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-[1.15fr_1fr_1fr] lg:gap-5">
          {cards.map((card, index) => {
            const feature = index === 0;
            const wide = !feature && index === cards.length - 1 && cards.length % 2 === 0;
            return (
              <li
                key={card.title}
                className={cn(feature && "sm:col-span-2 lg:col-span-1 lg:row-span-2", wide && "sm:col-span-2")}
              >
                <Reveal index={index} className="h-full">
                  <div className="group hover-lift h-full rounded-card">
                    <article
                      data-tone={feature ? "dark" : undefined}
                      className={cn(
                        "relative flex h-full flex-col overflow-hidden rounded-card p-5 has-[a:focus-visible]:ring-2 has-[a:focus-visible]:ring-blue-bright has-[a:focus-visible]:ring-offset-2 sm:p-6",
                        feature
                          ? "bg-brand-gradient text-white shadow-floating ring-1 ring-gold/40 lg:p-8"
                          : "border border-line bg-white shadow-soft",
                      )}
                    >
                      {feature && (
                        <>
                          <div aria-hidden="true" className="bg-grid-dark mask-fade absolute inset-0" />
                          <span
                            aria-hidden="true"
                            className="absolute -right-4 -bottom-8 font-display text-[8rem] leading-none font-bold text-gold/20 lg:text-[11rem]"
                          >
                            10
                          </span>
                        </>
                      )}
                      <span
                        className={cn(
                          "relative grid size-11 place-items-center rounded-xl",
                          feature ? "bg-gold text-navy" : "bg-mist text-navy",
                        )}
                      >
                        <Icon name={card.icon} className="size-5" />
                      </span>
                      <h3 className={cn("relative mt-4 font-semibold", feature ? "text-3xl lg:mt-auto" : "text-xl")}>
                        {card.title}
                      </h3>
                      <p
                        className={cn(
                          "relative mt-1.5 text-sm leading-relaxed",
                          feature ? "text-white/80" : "text-slate-text",
                        )}
                      >
                        {card.text}
                      </p>
                      <Link
                        href={card.link.href}
                        className={cn(
                          "mt-4 inline-flex items-center gap-1.5 text-sm font-semibold after:absolute after:inset-0 after:z-10 after:rounded-card",
                          feature ? "text-gold-light" : "text-blue-bright",
                        )}
                      >
                        {card.link.label}
                        <Icon name="arrow-right" className="size-4 transition-transform group-hover:translate-x-1" />
                      </Link>
                    </article>
                  </div>
                </Reveal>
              </li>
            );
          })}
        </ul>
        <p className="mt-6 flex flex-wrap items-center gap-x-3 gap-y-1 text-slate-text">
          {section.note}
          <CmsTextLink link={section.noteLink} />
        </p>
      </Container>
    </Section>
  );
}

/** Independence: centred band with the approved disclaimer. */
function IndependenceSection() {
  const section = sections.independence;
  return (
    <Section tone="mist" spacing="compact" aria-labelledby="about-independence-heading">
      <Container>
        <Reveal className="mx-auto max-w-3xl text-center">
          <span className="mx-auto grid size-14 place-items-center rounded-full bg-white text-navy shadow-raised ring-1 ring-gold/40">
            <Icon name="landmark" className="size-6" />
          </span>
          <Eyebrow className="mt-5 justify-center text-slate-text">{section.eyebrow}</Eyebrow>
          <h2 id="about-independence-heading" className="mt-3 text-2xl font-semibold sm:text-3xl">
            {section.heading}
          </h2>
          <p className="mt-4 text-lg leading-relaxed text-slate-text">{section.text}</p>
        </Reveal>
      </Container>
    </Section>
  );
}

function StorySection() {
  const section = sections.story;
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

function OwnAboutPage() {
  return (
    <>
      <CmsPageHero hero={aboutPage.hero} breadcrumbs={aboutPage.breadcrumbs} />
      <OrderedSections
        sections={sections}
        render={{
          identity: IdentitySection,
          values: ValuesSection,
          offer: OfferSection,
          independence: IndependenceSection,
          story: StorySection,
        }}
      />
      <CmsCtaBand id="about-cta-heading" cta={aboutPage.cta} />
    </>
  );
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/about", ownMetadata);

export default function AboutPage() {
  return (
    <CmsOr path="/about">
      <OwnAboutPage />
    </CmsOr>
  );
}
