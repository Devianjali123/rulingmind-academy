import Link from "next/link";

import { BoardHeroVisual } from "@/components/illustrations/BoardHeroVisual";
import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { BoardCard, boardStyles } from "@/components/site/cards/BoardCard";
import { SubjectCard } from "@/components/site/cards/SubjectCard";
import { CtaBand } from "@/components/site/CtaBand";
import { PageHero } from "@/components/site/PageHero";
import { PendingContent } from "@/components/site/PendingContent";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { boardDisclaimer, boards, subjects, visible, type BoardId } from "@/content/academics";
import { boardPageLabels as labels, boardPages } from "@/content/class10";
import { home } from "@/content/home";
import { cn } from "@/lib/cn";

/** Look up a board; used by the three board routes for metadata. */
export function getBoard(id: BoardId) {
  const board = boards.find((item) => item.id === id);
  if (!board) throw new Error(`Unknown board: ${id}`);
  return { board, page: boardPages[id] };
}

/**
 * Shared layout of /class-10/{cbse,telangana-ssc,ap-ssc}: subjects beside a
 * board facts panel, a placeholder for unapproved details, other boards.
 * Each board keeps its own accent colour and motif.
 */
export function BoardPage({ id }: { id: BoardId }) {
  const { board, page } = getBoard(id);
  const style = boardStyles[board.motif];
  const otherBoards = visible(boards).filter((item) => item.id !== id);

  return (
    <>
      <PageHero
        breadcrumbs={[
          { label: labels.breadcrumbHome, href: "/" },
          { label: labels.breadcrumbClass10, href: "/class-10" },
          { label: board.name },
        ]}
        eyebrow={labels.eyebrow}
        title={`${board.name} Class 10`}
        intro={page.intro}
        visual={<BoardHeroVisual motif={board.motif} name={board.name} />}
        hideVisualOnPhones
        pattern={board.motif === "national" ? "rings" : board.motif === "state-a" ? "diagonal" : "waves"}
        highlights={labels.facts.map((fact) => fact.value)}
      />

      <Section tone="light" spacing="compact" aria-labelledby="board-subjects-heading">
        <Container className="grid gap-8 lg:grid-cols-[1.35fr_0.65fr] lg:items-start lg:gap-10">
          <div>
            <h2 id="board-subjects-heading" className="text-2xl font-semibold sm:text-3xl">
              {labels.subjectsHeading}
            </h2>
            <ul className="mt-6 grid gap-4">
              {visible(subjects).map((subject, index) => (
                <li key={subject.id}>
                  <Reveal index={index}>
                    <SubjectCard
                      name={subject.name}
                      symbol={subject.symbol}
                      level={subject.level}
                      href={subject.href}
                      linkLabel={`${home.subjects.linkPrefix} ${subject.name}`}
                      tags={[board.name]}
                      tagsLabel={home.subjects.boardsLabel}
                    />
                  </Reveal>
                </li>
              ))}
            </ul>
          </div>

          {/* Board facts panel (sticky on desktop) */}
          <Reveal index={1} className="lg:sticky lg:top-24">
            <aside
              aria-label={`${board.name} ${labels.factsLabel}`}
              className="relative overflow-hidden rounded-card border border-line bg-mist p-5 sm:p-6"
            >
              <span aria-hidden="true" className={cn("absolute inset-x-0 top-0 h-1 bg-linear-to-r", style.accent)} />
              <dl className="space-y-4">
                <div>
                  <dt className="text-xs font-semibold tracking-[0.14em] text-slate-text uppercase">
                    {labels.officialNameLabel}
                  </dt>
                  <dd className="mt-1 font-medium text-navy">{board.fullName}</dd>
                </div>
                {labels.facts.map((fact) => (
                  <div key={fact.label}>
                    <dt className="text-xs font-semibold tracking-[0.14em] text-slate-text uppercase">{fact.label}</dt>
                    <dd className="mt-1 font-medium text-navy">{fact.value}</dd>
                  </div>
                ))}
              </dl>
              <p className="mt-5 flex gap-2.5 border-t border-line pt-4 text-sm leading-relaxed text-slate-text">
                <Icon name="document" className="size-5 shrink-0 text-gold-dark" />
                {boardDisclaimer}
              </p>
            </aside>
          </Reveal>
        </Container>
      </Section>

      <Section tone="mist" spacing="compact" aria-labelledby="board-other-heading">
        <Container>
          <Reveal>
            <PendingContent title={page.pendingTitle}>
              <p>{page.pendingText}</p>
            </PendingContent>
          </Reveal>

          <div className="mt-12 flex flex-wrap items-end justify-between gap-4">
            <h2 id="board-other-heading" className="text-2xl font-semibold sm:text-3xl">
              {labels.otherBoardsHeading}
            </h2>
            <Link
              href="/class-10"
              className="group inline-flex items-center gap-1.5 text-sm font-semibold text-blue-bright"
            >
              {labels.backToClass10}
              <Icon name="arrow-right" className="size-4 transition-transform group-hover:translate-x-1" />
            </Link>
          </div>
          <ul className="mt-6 grid gap-4 sm:grid-cols-2 lg:gap-5">
            {otherBoards.map((other, index) => (
              <li key={other.id}>
                <Reveal index={index} className="h-full">
                  <BoardCard
                    name={other.name}
                    motif={other.motif}
                    href={other.href}
                    scope={home.curriculum.scope}
                    linkLabel={`${home.curriculum.linkPrefix} ${other.name}`}
                  />
                </Reveal>
              </li>
            ))}
          </ul>
        </Container>
      </Section>

      <CtaBand
        id="board-cta-heading"
        eyebrow={home.cta.eyebrow}
        heading={home.cta.heading}
        text={home.cta.text}
        links={home.cta.links}
        portalText={home.cta.portalText}
      />
    </>
  );
}
