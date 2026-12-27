import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";
import Link from "next/link";

import { PublicForm } from "@/components/forms/PublicForm";
import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { CmsCtaBand, CmsPageHero, OrderedSections } from "@/components/site/CmsBlocks";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { visible } from "@/content/academics";
import { enquiryPage } from "@/content/pages/enquiry";

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: enquiryPage.meta.title,
  description: enquiryPage.meta.description,
};

const { sections } = enquiryPage;

/** Form beside a sticky "Before you start" panel. */
function FormSection() {
  const section = sections.form;
  return (
    <Section
      id="enquiry-form"
      tone="mist"
      spacing="compact"
      aria-labelledby="enquiry-form-heading"
      className="scroll-mt-20"
    >
      <div aria-hidden="true" className="bg-grid-light mask-fade pointer-events-none absolute inset-0 -z-10" />
      <Container className="grid gap-8 lg:grid-cols-[1.35fr_0.65fr] lg:gap-10">
        <div className="min-w-0">
          <SectionHeading id="enquiry-form-heading" eyebrow={section.eyebrow} heading={section.heading} />
          <div className="mt-6">
            <PublicForm form="enquiry" />
          </div>
        </div>
        <aside aria-labelledby="enquiry-aside-heading" className="lg:pt-2">
          <Reveal className="lg:sticky lg:top-24">
            <div className="rounded-panel bg-brand-gradient p-6 text-white shadow-floating" data-tone="dark">
              <h2 id="enquiry-aside-heading" className="text-xl font-semibold">
                {section.asideHeading}
              </h2>
              <ul className="mt-4 space-y-4">
                {visible(section.points).map((point) => (
                  <li key={point.title} className="flex items-start gap-3">
                    <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-white/10 text-gold-light">
                      <Icon name={point.icon} className="size-4.5" />
                    </span>
                    <div>
                      <p className="font-semibold">{point.title}</p>
                      <p className="mt-0.5 text-sm leading-relaxed text-white/75">{point.text}</p>
                    </div>
                  </li>
                ))}
              </ul>
              <Link
                href={section.privacyLink.href}
                className="mt-5 inline-flex items-center gap-1.5 text-sm font-semibold text-gold-light underline-offset-2 hover:underline"
              >
                {section.privacyLink.label}
                <Icon name="arrow-right" className="size-4" />
              </Link>
            </div>
          </Reveal>
        </aside>
      </Container>
    </Section>
  );
}

function OwnEnquiryPage() {
  return (
    <>
      <CmsPageHero hero={enquiryPage.hero} breadcrumbs={enquiryPage.breadcrumbs} />
      <OrderedSections sections={sections} render={{ form: FormSection }} />
      <CmsCtaBand id="enquiry-cta-heading" cta={enquiryPage.cta} />
    </>
  );
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/enquiry", ownMetadata);

export default function EnquiryPage() {
  return (
    <CmsOr path="/enquiry">
      <OwnEnquiryPage />
    </CmsOr>
  );
}
