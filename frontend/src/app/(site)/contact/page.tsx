import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";
import Link from "next/link";

import { BackgroundOrbs } from "@/components/decor/BackgroundOrbs";
import { PublicForm } from "@/components/forms/PublicForm";
import { Icon } from "@/components/illustrations/Icons";
import { MapPlaceholderArtwork } from "@/components/illustrations/MapPlaceholderArtwork";
import { Reveal } from "@/components/motion/Reveal";
import { CmsButton, CmsCtaBand, CmsPageHero, CmsTextLink, OrderedSections } from "@/components/site/CmsBlocks";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { Section } from "@/components/ui/Section";
import { visible } from "@/content/academics";
import { contactPage, type ContactDetail, type ContactLocation } from "@/content/pages/contact";
import { cn } from "@/lib/cn";

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: contactPage.meta.title,
  description: contactPage.meta.description,
};

const { sections } = contactPage;

/** One contact channel: shows the approved value, or a labelled placeholder. */
function ChannelCard({ detail, pendingLabel, index }: { detail: ContactDetail; pendingLabel: string; index: number }) {
  const published = detail.status === "published" && detail.value.length > 0;
  return (
    <Reveal index={index} className="h-full">
      <div className="group hover-lift h-full rounded-card">
        <article
          className={cn(
            "relative flex h-full flex-col overflow-hidden rounded-card bg-white p-5 shadow-soft sm:p-6",
            published ? "border border-line" : "border border-dashed border-gold/50",
          )}
        >
          <div
            aria-hidden="true"
            className="absolute -top-10 -right-10 size-28 rounded-full bg-gold/10 transition-transform duration-[var(--motion-smooth)] group-hover:scale-125"
          />
          <div className="relative flex items-start justify-between gap-3">
            <span className="grid size-12 place-items-center rounded-2xl bg-brand-gradient text-gold-light shadow-raised">
              <Icon name={detail.icon} className="size-6" />
            </span>
            {!published && (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-gold/15 px-2.5 py-1 text-[0.7rem] font-semibold tracking-[0.1em] text-gold-deep uppercase">
                <span aria-hidden="true" className="size-1.5 rounded-full bg-gold" />
                {pendingLabel}
              </span>
            )}
          </div>
          <h3 className="relative mt-5 text-xl font-semibold">{detail.label}</h3>
          {published ? (
            detail.href ? (
              <a href={detail.href} className="relative mt-1.5 font-medium text-blue-bright hover:text-navy">
                {detail.value}
              </a>
            ) : (
              <p className="relative mt-1.5 font-medium text-navy">{detail.value}</p>
            )
          ) : (
            <>
              <p className="relative mt-1.5 text-sm leading-relaxed text-slate-text">{detail.placeholder}</p>
              <span aria-hidden="true" className="relative mt-auto block pt-5">
                <span className="block h-2.5 w-3/4 rounded-full border border-dashed border-navy/20" />
              </span>
            </>
          )}
        </article>
      </div>
    </Reveal>
  );
}

/** Official contact details: heading column beside a 2×2 grid of channel cards. */
function DetailsSection() {
  const section = sections.details;
  const items: readonly ContactDetail[] = visible(section.items);
  return (
    <Section tone="mist" spacing="compact" aria-labelledby="contact-details-heading">
      <div aria-hidden="true" className="bg-grid-light mask-fade pointer-events-none absolute inset-0 -z-10" />
      <Container className="grid gap-8 lg:grid-cols-[0.75fr_1.25fr] lg:gap-12">
        <SectionHeading id="contact-details-heading" eyebrow={section.eyebrow} heading={section.heading}>
          <p className="mt-3 text-lg text-slate-text">{section.intro}</p>
        </SectionHeading>
        <ul className="grid gap-4 sm:grid-cols-2 lg:gap-5">
          {items.map((detail, index) => (
            <li key={detail.id}>
              <ChannelCard detail={detail} pendingLabel={section.pendingLabel} index={index} />
            </li>
          ))}
        </ul>
      </Container>
    </Section>
  );
}

/**
 * Location and map. While the location is pending, a placeholder is shown
 * and no map service is loaded; the directions link and map embed appear
 * only once an approved address and verified URLs are published.
 */
function LocationSection() {
  const section = sections.location;
  const location: ContactLocation = section.location;
  const published = location.status === "published" && location.addressLines.length > 0;
  return (
    <Section tone="light" spacing="compact" aria-labelledby="contact-location-heading">
      <Container className="grid gap-5 lg:grid-cols-[0.8fr_1.2fr] lg:items-stretch lg:gap-8">
        <div className="flex flex-col">
          <SectionHeading id="contact-location-heading" eyebrow={section.eyebrow} heading={section.heading}>
            <p className="mt-3 text-lg text-slate-text">{section.intro}</p>
          </SectionHeading>
          <Reveal className="mt-5 flex-1">
            <div
              className={cn(
                "flex h-full flex-col rounded-card bg-white p-5 shadow-soft sm:p-6",
                published ? "border border-line" : "border border-dashed border-gold/50",
              )}
            >
              <div className="flex items-center justify-between gap-3">
                <span className="inline-flex items-center gap-2 font-display text-lg font-semibold">
                  <span className="grid size-10 place-items-center rounded-xl bg-navy text-gold-light">
                    <Icon name="map-pin" className="size-5" />
                  </span>
                  {section.addressHeading}
                </span>
                {!published && (
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-gold/15 px-2.5 py-1 text-[0.7rem] font-semibold tracking-[0.1em] text-gold-deep uppercase">
                    <span aria-hidden="true" className="size-1.5 rounded-full bg-gold" />
                    {section.pendingLabel}
                  </span>
                )}
              </div>
              {published ? (
                <address className="mt-4 text-base leading-relaxed text-navy not-italic">
                  {location.addressLines.map((line) => (
                    <span key={line} className="block">
                      {line}
                    </span>
                  ))}
                </address>
              ) : (
                <p className="mt-4 font-medium text-navy">{section.placeholder}</p>
              )}
              {!published && <p className="mt-2 text-sm text-slate-text">{section.placeholderNote}</p>}
              {published && location.directionsUrl && (
                <a
                  href={location.directionsUrl}
                  rel="noopener noreferrer"
                  className="mt-auto inline-flex w-fit items-center gap-1.5 pt-4 text-sm font-semibold text-blue-bright hover:text-navy"
                >
                  {location.directionsLabel}
                  <Icon name="external" className="size-3.5" />
                </a>
              )}
            </div>
          </Reveal>
        </div>
        <Reveal className="h-full">
          <figure className="relative h-full min-h-80 overflow-hidden rounded-panel border border-line shadow-floating">
            {published && location.mapEmbedUrl ? (
              <iframe
                src={location.mapEmbedUrl}
                title={location.mapTitle}
                loading="lazy"
                referrerPolicy="no-referrer"
                className="absolute inset-0 h-full w-full border-0"
              />
            ) : (
              <>
                <MapPlaceholderArtwork className="absolute inset-0" />
                <figcaption className="absolute inset-x-3 bottom-3 flex flex-wrap items-center justify-between gap-2 rounded-xl bg-white/90 px-4 py-3 text-sm shadow-soft backdrop-blur-sm sm:inset-x-4 sm:bottom-4">
                  <span className="font-semibold text-navy">{section.placeholder}</span>
                  <span className="text-xs text-slate-text">{section.artworkCaption}</span>
                </figcaption>
              </>
            )}
          </figure>
        </Reveal>
      </Container>
    </Section>
  );
}

/** Contact form beside a pointer to the enquiry form. */
function FormSection() {
  const section = sections.form;
  return (
    <Section
      id="contact-form"
      tone="mist"
      spacing="compact"
      aria-labelledby="contact-form-heading"
      className="scroll-mt-20"
    >
      <Container className="grid gap-8 lg:grid-cols-[0.75fr_1.25fr] lg:gap-12">
        <div>
          <SectionHeading id="contact-form-heading" eyebrow={section.eyebrow} heading={section.heading}>
            <p className="mt-3 text-lg text-slate-text">{section.intro}</p>
          </SectionHeading>
          <div className="mt-6 rounded-card border border-gold/40 bg-gold/[0.06] p-5">
            <p className="font-medium text-navy">{section.enquiryLink.text}</p>
            <div className="mt-2">
              <CmsTextLink link={section.enquiryLink} />
            </div>
          </div>
        </div>
        <div className="min-w-0">
          <PublicForm form="contact" />
        </div>
      </Container>
    </Section>
  );
}

/** Find answers: horizontal quick-link rows. */
function AnswersSection() {
  const section = sections.answers;
  return (
    <Section tone="light" spacing="compact" aria-labelledby="contact-answers-heading">
      <Container>
        <SectionHeading id="contact-answers-heading" eyebrow={section.eyebrow} heading={section.heading}>
          <p className="mt-3 text-lg text-slate-text">{section.intro}</p>
        </SectionHeading>
        <ul className="mt-6 grid gap-3 lg:grid-cols-3 lg:gap-4">
          {visible(section.links).map((item, index) => (
            <li key={item.title}>
              <Reveal index={index} className="h-full">
                <div className="group relative flex h-full items-center gap-4 rounded-card border border-line bg-white p-4 shadow-soft transition-[border-color,transform] duration-[var(--motion-base)] hover:-translate-y-0.5 hover:border-gold/60 has-[a:focus-visible]:ring-2 has-[a:focus-visible]:ring-blue-bright has-[a:focus-visible]:ring-offset-2 sm:p-5">
                  <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-mist text-navy transition-colors duration-[var(--motion-base)] group-hover:bg-navy group-hover:text-gold-light">
                    <Icon name={item.icon} className="size-5" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <h3 className="text-lg font-semibold">
                      <Link
                        href={item.link.href}
                        className="after:absolute after:inset-0 after:z-10 after:rounded-card"
                      >
                        {item.title}
                      </Link>
                    </h3>
                    <p className="text-sm text-slate-text">{item.text}</p>
                  </div>
                  <Icon
                    name="arrow-right"
                    className="size-5 shrink-0 text-blue-bright transition-transform group-hover:translate-x-1"
                  />
                </div>
              </Reveal>
            </li>
          ))}
        </ul>
      </Container>
    </Section>
  );
}

/** Current students: dark band with the external Student Login. */
function StudentsSection() {
  const section = sections.students;
  return (
    <Section tone="dark" spacing="compact" aria-labelledby="contact-students-heading">
      <BackgroundOrbs />
      <Container>
        <Reveal>
          <div className="glass-dark flex flex-col gap-6 rounded-panel p-6 sm:flex-row sm:items-center sm:justify-between sm:p-8">
            <div className="flex items-start gap-5">
              <span className="grid size-14 shrink-0 place-items-center rounded-2xl bg-gold text-navy shadow-glow-gold">
                <Icon name="laptop" className="size-7" />
              </span>
              <div>
                <Eyebrow className="text-gold-light">{section.eyebrow}</Eyebrow>
                <h2 id="contact-students-heading" className="mt-2 text-2xl font-semibold sm:text-3xl">
                  {section.heading}
                </h2>
                <p className="mt-2 max-w-xl text-white/80">{section.text}</p>
              </div>
            </div>
            <CmsButton link={section.link} className="shrink-0" />
          </div>
        </Reveal>
      </Container>
    </Section>
  );
}

/** Privacy note: links to the draft privacy notice. */
function PrivacySection() {
  const section = sections.privacy;
  return (
    <Section tone="light" spacing="compact" aria-labelledby="contact-privacy-heading">
      <Container>
        <Reveal className="mx-auto flex max-w-3xl flex-col items-center gap-4 rounded-card border border-line bg-mist/60 p-6 text-center sm:flex-row sm:text-left">
          <span className="grid size-12 shrink-0 place-items-center rounded-full bg-white text-navy shadow-raised ring-1 ring-gold/40">
            <Icon name="shield" className="size-6" />
          </span>
          <div className="flex-1">
            <h2 id="contact-privacy-heading" className="font-display text-xl font-semibold">
              {section.heading}
            </h2>
            <p className="mt-1 text-slate-text">{section.text}</p>
          </div>
          <CmsTextLink link={section.link} />
        </Reveal>
      </Container>
    </Section>
  );
}

function OwnContactPage() {
  return (
    <>
      <CmsPageHero hero={contactPage.hero} breadcrumbs={contactPage.breadcrumbs} />
      <OrderedSections
        sections={sections}
        render={{
          details: DetailsSection,
          location: LocationSection,
          form: FormSection,
          answers: AnswersSection,
          students: StudentsSection,
          privacy: PrivacySection,
        }}
      />
      <CmsCtaBand id="contact-cta-heading" cta={contactPage.cta} />
    </>
  );
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/contact", ownMetadata);

export default function ContactPage() {
  return (
    <CmsOr path="/contact">
      <OwnContactPage />
    </CmsOr>
  );
}
