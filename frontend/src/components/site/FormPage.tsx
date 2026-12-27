import Link from "next/link";

import { PublicForm } from "@/components/forms/PublicForm";
import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { CmsCtaBand, CmsPageHero } from "@/components/site/CmsBlocks";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import type { FormPageContent } from "@/content/pages/forms";

/**
 * Template of the four newer form pages: hero, then the heading and a
 * "Before you start" panel beside the form. On phones the form comes before
 * the panel. The pages stay noindex (inherited from the root layout).
 */
export function FormPage({ page }: { page: FormPageContent }) {
  const id = `${page.form}-form`;
  return (
    <>
      <CmsPageHero hero={page.hero} breadcrumbs={page.breadcrumbs} />
      <Section id={id} tone="mist" spacing="compact" aria-labelledby={`${id}-heading`} className="scroll-mt-20">
        <div aria-hidden="true" className="bg-grid-light mask-fade pointer-events-none absolute inset-0 -z-10" />
        <Container className="grid gap-6 lg:grid-cols-[0.75fr_1.25fr] lg:grid-rows-[auto_1fr] lg:gap-x-12">
          <SectionHeading id={`${id}-heading`} eyebrow={page.hero.eyebrow} heading={page.heading} />
          <div className="min-w-0 lg:col-start-2 lg:row-span-2 lg:row-start-1">
            <PublicForm form={page.form} />
          </div>
          <aside aria-labelledby={`${id}-aside`}>
            <Reveal className="lg:sticky lg:top-24">
              <div className="rounded-panel bg-brand-gradient p-6 text-white shadow-floating" data-tone="dark">
                <h2 id={`${id}-aside`} className="text-xl font-semibold">
                  {page.asideHeading}
                </h2>
                <ul className="mt-4 space-y-4">
                  {page.points.map((point) => (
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
                  href={page.privacyLink.href}
                  className="mt-5 inline-flex items-center gap-1.5 text-sm font-semibold text-gold-light underline-offset-2 hover:underline"
                >
                  {page.privacyLink.label}
                  <Icon name="arrow-right" className="size-4" />
                </Link>
              </div>
            </Reveal>
          </aside>
        </Container>
      </Section>
      <CmsCtaBand id={`${id}-cta-heading`} cta={page.cta} />
    </>
  );
}
