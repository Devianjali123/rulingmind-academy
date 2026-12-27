import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";

import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { CmsButton, CmsCtaBand, CmsPageHero, OrderedSections } from "@/components/site/CmsBlocks";
import { FaqList } from "@/components/site/FaqList";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { visible } from "@/content/academics";
import { faqPage, type FaqCategory, type FaqItem } from "@/content/pages/faq";

// noindex is inherited from the root layout.
const ownMetadata: Metadata = {
  title: faqPage.meta.title,
  description: faqPage.meta.description,
};

const { sections } = faqPage;

/** Questions: sticky topic list (desktop) or topic chips (phones) beside grouped accordions. */
function QuestionsSection() {
  const section = sections.questions;
  const categories = visible<FaqCategory>(section.categories);
  return (
    <Section
      id="faq-questions"
      tone="light"
      spacing="compact"
      aria-labelledby="faq-questions-heading"
      className="scroll-mt-20"
    >
      <Container>
        <SectionHeading id="faq-questions-heading" eyebrow={section.eyebrow} heading={section.heading}>
          <p className="mt-3 text-lg text-slate-text">{section.intro}</p>
        </SectionHeading>

        <div className="mt-6 grid gap-8 lg:grid-cols-[16rem_1fr] lg:gap-12">
          <nav aria-label={section.navLabel} className="lg:sticky lg:top-24 lg:self-start">
            <ul className="flex flex-wrap gap-2 lg:flex-col lg:gap-1.5">
              {categories.map((category) => (
                <li key={category.id}>
                  <a
                    href={`#faq-${category.id}`}
                    className="group flex items-center gap-3 rounded-full border border-line bg-white px-3.5 py-2 text-sm font-semibold text-navy shadow-soft transition-colors duration-[var(--motion-base)] hover:border-gold/60 hover:bg-mist lg:rounded-xl lg:border-transparent lg:bg-transparent lg:px-3 lg:py-2.5 lg:shadow-none"
                  >
                    <span className="grid size-7 shrink-0 place-items-center rounded-lg bg-navy text-gold-light transition-transform duration-[var(--motion-base)] group-hover:scale-110 max-lg:hidden">
                      <Icon name={category.icon} className="size-4" />
                    </span>
                    <span className="flex-1">{category.title}</span>
                    <span className="rounded-full bg-mist px-2 text-xs text-slate-text max-lg:hidden">
                      {visible<FaqItem>(category.items).length}
                    </span>
                  </a>
                </li>
              ))}
            </ul>
          </nav>

          <div className="space-y-10">
            {categories.map((category, index) => (
              <Reveal key={category.id} index={index}>
                <section
                  id={`faq-${category.id}`}
                  aria-labelledby={`faq-${category.id}-heading`}
                  className="scroll-mt-24"
                >
                  <h3 id={`faq-${category.id}-heading`} className="flex items-center gap-3 text-2xl font-semibold">
                    <span className="grid size-10 place-items-center rounded-xl bg-gold/15 text-gold-dark">
                      <Icon name={category.icon} className="size-5" />
                    </span>
                    {category.title}
                  </h3>
                  <FaqList
                    className="mt-4"
                    items={visible<FaqItem>(category.items).map((item) => ({ ...item, id: `q-${item.id}` }))}
                    awaitingLabel={section.awaitingLabel}
                  />
                </section>
              </Reveal>
            ))}
          </div>
        </div>
      </Container>
    </Section>
  );
}

/** More questions: centred card with links. */
function MoreSection() {
  const section = sections.more;
  return (
    <Section tone="mist" spacing="compact" aria-labelledby="faq-more-heading">
      <Container>
        <Reveal className="relative mx-auto max-w-3xl overflow-hidden rounded-panel border border-line bg-white p-8 text-center shadow-soft sm:p-10">
          <div aria-hidden="true" className="bg-grid-light mask-fade absolute inset-0" />
          <span className="relative mx-auto grid size-14 place-items-center rounded-full bg-brand-gradient text-gold-light shadow-raised">
            <Icon name={section.icon} className="size-7" />
          </span>
          <h2 id="faq-more-heading" className="relative mt-5 text-2xl font-semibold sm:text-3xl">
            {section.heading}
          </h2>
          <p className="relative mt-2 text-slate-text">{section.text}</p>
          <div className="relative mt-6 flex flex-wrap justify-center gap-3">
            {visible(section.links).map((link, index) => (
              <CmsButton key={link.href} link={link} variant={index === 0 ? "secondary" : "ghost"} />
            ))}
          </div>
        </Reveal>
      </Container>
    </Section>
  );
}

function OwnFaqPage() {
  return (
    <>
      <CmsPageHero hero={faqPage.hero} breadcrumbs={faqPage.breadcrumbs} />
      <OrderedSections sections={sections} render={{ questions: QuestionsSection, more: MoreSection }} />
      <CmsCtaBand id="faq-cta-heading" cta={faqPage.cta} />
    </>
  );
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/faq", ownMetadata);

export default function FaqPage() {
  return (
    <CmsOr path="/faq">
      <OwnFaqPage />
    </CmsOr>
  );
}
