import Link from "next/link";

import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { PageHero } from "@/components/site/PageHero";
import { PendingContent } from "@/components/site/PendingContent";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { visible } from "@/content/academics";
import { legalPages, type DraftNotice, type LegalPageId } from "@/content/legal";

/** Draft notice (Batch 2D): clearly badged as awaiting approval. */
function DraftNoticeBlock({ notice }: { notice: DraftNotice }) {
  return (
    <section id={notice.id} aria-labelledby={`${notice.id}-heading`} className="scroll-mt-24">
      <div className="rounded-panel border border-dashed border-gold/60 bg-white p-6 shadow-soft sm:p-8">
        <p className="inline-flex items-center gap-1.5 rounded-full bg-gold/15 px-3 py-1 text-xs font-semibold tracking-[0.1em] text-gold-deep uppercase">
          <span aria-hidden="true" className="size-1.5 rounded-full bg-gold" />
          {notice.badge}
        </p>
        <h2 id={`${notice.id}-heading`} className="mt-3 text-2xl font-semibold sm:text-3xl">
          {notice.heading}
        </h2>
        <p className="mt-2 text-slate-text">{notice.intro}</p>
        <p className="mt-2 text-xs text-slate-text">
          {notice.versionLabel}: <span className="font-mono">{notice.version}</span>
        </p>
        <nav aria-label="On this page" className="mt-5">
          <ul className="flex flex-wrap gap-2">
            {visible(notice.sections).map((section) => (
              <li key={section.id}>
                <a
                  href={`#${notice.id}-${section.id}`}
                  className="inline-block rounded-full border border-line bg-mist/60 px-3 py-1 text-xs font-semibold text-navy transition-colors hover:border-gold hover:bg-white"
                >
                  {section.heading}
                </a>
              </li>
            ))}
          </ul>
        </nav>

        <div className="mt-6 divide-y divide-line border-t border-line">
          {visible(notice.sections).map((section) => (
            <section
              key={section.id}
              id={`${notice.id}-${section.id}`}
              aria-labelledby={`${notice.id}-${section.id}-h`}
              className="py-5"
            >
              <h3
                id={`${notice.id}-${section.id}-h`}
                className="flex flex-wrap items-center gap-2 text-lg font-semibold"
              >
                {section.heading}
                {section.status === "awaiting" && (
                  <span className="rounded-full border border-dashed border-gold px-2 py-0.5 font-sans text-[0.7rem] font-semibold tracking-[0.08em] text-gold-dark uppercase">
                    {notice.awaitingLabel}
                  </span>
                )}
              </h3>
              {section.paragraphs?.map((paragraph) => (
                <p key={paragraph} className="mt-1.5 leading-relaxed text-slate-text">
                  {paragraph}
                </p>
              ))}
              {section.items && (
                <ul className="mt-2 space-y-1.5">
                  {section.items.map((item) => (
                    <li key={item} className="flex gap-2.5 leading-relaxed text-slate-text">
                      <span aria-hidden="true" className="mt-2.5 size-1.5 shrink-0 rounded-full bg-gold" />
                      {item}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          ))}
        </div>
      </div>
    </section>
  );
}

/** Legal page: placeholder for the final text, plus any draft notice. No compliance claims. */
export function LegalPlaceholderPage({ id }: { id: LegalPageId }) {
  const page = legalPages[id];

  return (
    <>
      <PageHero
        breadcrumbs={[{ label: "Home", href: "/" }, { label: page.title }]}
        eyebrow={page.eyebrow}
        title={page.title}
        intro={page.intro}
        pattern={id === "terms" ? "dots" : "grid"}
        visual={
          <div aria-hidden="true" className="mx-auto hidden w-36 lg:block">
            <div className="glass-dark float-symbol grid aspect-[3/4] place-items-center rounded-panel text-gold-light shadow-floating">
              <Icon name="document" className="size-20" />
            </div>
          </div>
        }
      />
      <Section tone="mist" spacing="compact">
        <Container size="narrow" className="flex flex-col gap-6">
          <Reveal>
            <PendingContent title={page.pendingTitle}>
              <p>{page.pendingText}</p>
            </PendingContent>
          </Reveal>
          {page.draftNotice && <DraftNoticeBlock notice={page.draftNotice} />}
          <section aria-labelledby={`${id}-related-heading`}>
            <h2 id={`${id}-related-heading`} className="font-display text-xl font-semibold">
              {page.related.heading}
            </h2>
            <ul className="mt-3 grid gap-3 sm:grid-cols-3">
              {visible(page.related.links).map((link, index) => (
                <li key={link.href}>
                  <Reveal index={index} className="h-full">
                    <div className="group relative h-full rounded-card border border-line bg-white p-4 shadow-soft transition-[transform,border-color] duration-[var(--motion-base)] hover:-translate-y-0.5 hover:border-gold/60 has-[a:focus-visible]:ring-2 has-[a:focus-visible]:ring-blue-bright">
                      <Link
                        href={link.href}
                        className="flex items-center justify-between gap-2 font-semibold text-navy after:absolute after:inset-0"
                      >
                        {link.label}
                        <Icon
                          name="arrow-right"
                          className="size-4 shrink-0 text-blue-bright transition-transform group-hover:translate-x-1"
                        />
                      </Link>
                      <p className="mt-1 text-sm text-slate-text">{link.text}</p>
                    </div>
                  </Reveal>
                </li>
              ))}
            </ul>
          </section>
        </Container>
      </Section>
    </>
  );
}
