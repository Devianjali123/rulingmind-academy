import Link from "next/link";

import { ClassNumberArtwork } from "@/components/illustrations/ClassNumberArtwork";
import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { ClassSelector } from "@/components/site/ClassSelector";
import { HeroActions } from "@/components/site/CmsBlocks";
import { CtaBand } from "@/components/site/CtaBand";
import { PageHero } from "@/components/site/PageHero";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { boardDisclaimer, visible, type ProgrammeId } from "@/content/academics";
import { classPage, classPageLabels as labels, fillClass } from "@/content/classes";
import { home } from "@/content/home";
import type { HeroPattern } from "@/content/types";
import { cn } from "@/lib/cn";

/** Each programme band keeps its own hero pattern; every class in a band looks the same. */
const bandPattern: Record<ProgrammeId, HeroPattern> = {
  foundation: "dots",
  excel: "rings",
  aspire: "waves",
};

/**
 * One template for every class page (/class-6 … /class-12). All seven
 * classes are equally available and presented identically. Undecided
 * details (batches, faculty, fees) show as "Awaiting approval"; boards and
 * subjects appear only where they have been published (classDetails).
 */
export function ClassPage({ classNumber }: { classNumber: number }) {
  const page = classPage(classNumber);
  const facts = visible(page.facts);
  const links = visible(page.links);
  const { details } = page;

  return (
    <>
      <PageHero
        breadcrumbs={[
          { label: "Home", href: "/" },
          { label: labels.breadcrumbProgrammes, href: "/programmes" },
          { label: page.title },
        ]}
        eyebrow={page.eyebrow}
        title={page.title}
        intro={page.intro}
        pattern={bandPattern[page.programme.id]}
        highlights={[page.programme.name, page.programme.classes, "Online"]}
        visual={
          <ClassNumberArtwork
            classNumber={classNumber}
            bandClasses={page.programme.classLevels.map((level) => level.number)}
            bandName={page.programme.name}
            className="hero-visual mx-auto rounded-[22px] shadow-floating"
          />
        }
        hideVisualOnPhones
      >
        <HeroActions links={links} />
      </PageHero>

      {/* Overview + at-a-glance facts */}
      <Section tone="light" spacing="compact" aria-labelledby="class-overview-heading">
        <Container className="grid gap-5 lg:grid-cols-[0.9fr_1.1fr] lg:items-stretch lg:gap-7">
          <Reveal className="h-full">
            <div
              data-tone="dark"
              className="card-premium relative flex h-full flex-col overflow-hidden rounded-panel bg-brand-gradient p-6 text-white shadow-raised sm:p-7"
            >
              <div aria-hidden="true" className="bg-grid-dark mask-fade absolute inset-0" />
              <div
                aria-hidden="true"
                className="absolute -top-8 right-4 font-display text-[9rem] leading-none font-semibold text-white/[0.06] select-none"
              >
                {classNumber}
              </div>
              <p className="relative text-xs font-semibold tracking-[0.16em] text-gold-light uppercase">
                {page.programme.name} · {page.programme.classes}
              </p>
              <h2 id="class-overview-heading" className="relative mt-2 text-2xl font-semibold sm:text-3xl">
                {page.overviewHeading}
              </h2>
              <p className="relative mt-2.5 text-white/80">{page.overviewText}</p>

              <div className="relative mt-5">
                <p className="text-xs font-semibold tracking-[0.14em] text-white/60 uppercase">
                  {fillClass(labels.bandClassesLabel, classNumber)}
                </p>
                <ul className="mt-2 flex flex-wrap gap-2">
                  {page.programme.classLevels.map((level) => {
                    const here = level.number === classNumber;
                    return (
                      <li key={level.number}>
                        <Link
                          href={level.href}
                          aria-current={here ? "page" : undefined}
                          className={cn(
                            "class-chip flex size-11 items-center justify-center rounded-full border font-display text-lg font-semibold",
                            here
                              ? "border-gold-light bg-gold/20 text-gold-light"
                              : "border-white/25 bg-white/[0.06] text-white",
                          )}
                        >
                          <span className="sr-only">Class </span>
                          {level.number}
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              </div>

              <div className="relative mt-auto pt-5">
                {details ? (
                  <dl className="grid gap-4 sm:grid-cols-2">
                    {[
                      { label: labels.subjectsLabel, items: details.subjects },
                      { label: labels.boardsLabel, items: details.boards },
                    ].map((group) => (
                      <div key={group.label}>
                        <dt className="text-xs font-semibold tracking-[0.14em] text-gold-light uppercase">
                          {group.label}
                        </dt>
                        <dd className="mt-2 flex flex-wrap gap-2">
                          {group.items.map((item) => (
                            <Link
                              key={item.key}
                              href={item.href}
                              className="group inline-flex min-h-9 items-center gap-1.5 rounded-full border border-white/20 bg-white/[0.08] px-3 text-sm font-semibold transition-colors duration-[var(--motion-base)] hover:border-gold-light hover:bg-white/15"
                            >
                              {item.label}
                              <Icon
                                name="arrow-right"
                                className="size-3.5 text-gold-light transition-transform group-hover:translate-x-0.5"
                              />
                            </Link>
                          ))}
                        </dd>
                      </div>
                    ))}
                  </dl>
                ) : (
                  <p className="flex items-start gap-2.5 rounded-xl border border-white/15 bg-white/[0.06] p-3.5 text-sm text-white/80">
                    <Icon name="book" className="mt-0.5 size-4 shrink-0 text-gold-light" />
                    {fillClass(labels.detailsPending, classNumber)}
                  </p>
                )}
                {details && <p className="mt-4 text-xs leading-relaxed text-white/60">{boardDisclaimer}</p>}
              </div>
            </div>
          </Reveal>

          <div>
            <p className="text-xs font-semibold tracking-[0.16em] text-slate-text uppercase">{labels.factsEyebrow}</p>
            <ul className="mt-3 grid gap-3 sm:grid-cols-2">
              {facts.map((fact, index) => {
                const confirmed = fact.status === "confirmed";
                return (
                  <li key={fact.label}>
                    <Reveal index={index} className="h-full">
                      <div className="card-premium flex h-full items-start gap-3 rounded-card border border-line bg-white p-4 shadow-soft">
                        <span
                          className={cn(
                            "icon-tile grid size-10 shrink-0 place-items-center rounded-xl",
                            confirmed ? "bg-navy text-gold-light" : "bg-mist text-navy/70",
                          )}
                        >
                          <Icon name={fact.icon} className="size-5" />
                        </span>
                        <div className="min-w-0">
                          <p className="text-xs font-semibold tracking-[0.12em] text-slate-text uppercase">
                            {fact.label}
                          </p>
                          <p className={cn("mt-0.5", confirmed ? "font-medium text-navy" : "text-slate-text")}>
                            {fact.value}
                          </p>
                          {!confirmed && (
                            <p className="mt-1 text-[0.7rem] font-semibold text-gold-dark">{labels.awaitingLabel}</p>
                          )}
                        </div>
                      </div>
                    </Reveal>
                  </li>
                );
              })}
            </ul>
          </div>
        </Container>
      </Section>

      {/* All classes, this one marked */}
      <Section tone="mist" spacing="compact" aria-labelledby="class-band-heading">
        <div aria-hidden="true" className="bg-grid-light mask-fade pointer-events-none absolute inset-0 -z-10" />
        <Container>
          <SectionHeading id="class-band-heading" eyebrow={page.programme.name} heading={page.bandHeading}>
            <p className="mt-3 text-lg text-slate-text">{page.bandIntro}</p>
          </SectionHeading>
          <ClassSelector current={classNumber} className="mt-6" />
        </Container>
      </Section>

      <CtaBand
        id="class-cta-heading"
        eyebrow={labels.tagline}
        heading={page.cta.heading}
        text={page.cta.text}
        links={visible(page.cta.links)}
        portalText={home.cta.portalText}
      />
    </>
  );
}
