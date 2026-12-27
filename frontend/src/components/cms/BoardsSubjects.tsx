import { BoardMotif } from "@/components/illustrations/BoardMotif";
import { Icon } from "@/components/illustrations/Icons";
import { SubjectArt } from "@/components/illustrations/SubjectArt";
import { Reveal } from "@/components/motion/Reveal";
import { boardStyles } from "@/components/site/cards/BoardCard";
import { cn } from "@/lib/cn";
import { hasImage, hasLink, shown, type Entry, type IconValue, type ImageValue, type LinkValue } from "@/lib/cms/document";

import type { Fact } from "./Facts";
import {
  Artwork,
  AwaitingPill,
  CardLink,
  Disclaimer,
  Heading,
  MoreLink,
  motifOf,
  nameOf,
  onCards,
  SiteLink,
  TextLink,
  type BodyProps,
} from "./parts";

/* Boards and subjects. Their names come from the shared records. */

type BoardItem = Entry & { board: string; icon: IconValue; text: string; link: LinkValue; image: ImageValue; accent: string };
type BoardsContent = {
  eyebrow: string;
  heading: string;
  intro: string;
  boards: BoardItem[];
  disclaimer: string;
  moreLink: LinkValue;
};

const focusRing =
  "has-[a:focus-visible]:ring-2 has-[a:focus-visible]:ring-blue-bright has-[a:focus-visible]:ring-offset-2";
const cardFrame = `relative flex h-full flex-col overflow-hidden rounded-card border border-line bg-white p-5 shadow-soft ${focusRing} sm:p-6`;
const stretched = "after:absolute after:inset-0 after:z-10 after:content-[''] focus-visible:outline-none";

/** The name of a card, as the link of the whole card when it has one. */
const CardName = ({ link, name }: { link: LinkValue; name: string }) =>
  link.href ? (
    <SiteLink link={link} className={stretched}>
      {name}
    </SiteLink>
  ) : (
    name
  );

const LinkLabel = ({ link }: { link: LinkValue }) =>
  hasLink(link) ? (
    <span
      aria-hidden="true"
      className="relative mt-auto inline-flex items-center gap-1.5 pt-4 text-sm font-semibold text-blue-bright"
    >
      {link.label}
      <Icon name="arrow-right" className="size-4 transition-transform duration-[var(--motion-base)] group-hover:translate-x-1" />
    </span>
  ) : null;

export function BoardsBody({ content, layout, id, page, dark, joined }: BodyProps<BoardsContent>) {
  const boards = shown(content.boards).map((item) => ({
    item,
    name: nameOf(page.shared.boards, item.board),
    fullName: page.shared.boards[item.board]?.fullName,
  }));
  const Card = layout === "element-tiles" ? ElementTile : BoardCard;
  return (
    <>
      <Heading id={id} text={content} dark={dark} joined={joined} />
      {boards.length > 0 &&
        (layout === "comparison" ? (
          <Reveal className="mt-6">
            <ul className={cn("overflow-hidden rounded-panel border border-line bg-white shadow-soft", onCards(dark))}>
              {boards.map((board) => (
                <ComparisonRow key={board.item.id} {...board} />
              ))}
            </ul>
          </Reveal>
        ) : (
          <ul
            className={cn(
              "grid gap-4 lg:gap-5",
              layout === "cards" && !joined ? "mt-7" : "mt-6",
              joined ? "sm:grid-cols-2" : "sm:grid-cols-3",
              onCards(dark),
            )}
          >
            {boards.map((board, index) => (
              <li key={board.item.id}>
                <Reveal index={index} className="h-full">
                  <div className="group hover-lift h-full rounded-card">
                    <Card {...board} index={index} />
                  </div>
                </Reveal>
              </li>
            ))}
          </ul>
        ))}
      <Disclaimer text={content.disclaimer} dark={dark} />
      <MoreLink link={content.moreLink} dark={dark} joined={joined} />
    </>
  );
}

type BoardProps = { item: BoardItem; name: string; fullName?: string; index?: number };

function ComparisonRow({ item, name, fullName }: BoardProps) {
  const style = boardStyles[motifOf(item.board)];
  return (
    <li className="group relative border-b border-line last:border-b-0">
      <div className="grid items-center gap-3 p-5 transition-colors duration-[var(--motion-base)] group-hover:bg-mist/60 has-[a:focus-visible]:bg-mist/60 sm:grid-cols-[auto_1fr_auto] sm:gap-6 sm:px-6">
        <span className={cn("grid size-12 place-items-center rounded-xl bg-linear-to-br shadow-raised", style.accent, style.iconText)}>
          <Icon name={item.icon || style.icon} className="size-5" />
        </span>
        <div>
          <p className="font-display text-xl font-semibold">{name}</p>
          <p className="mt-0.5 text-sm text-slate-text">{fullName}</p>
          {item.text && <p className="mt-1 text-sm text-slate-text">{item.text}</p>}
          <Artwork image={item.image} className="mt-3 mb-0" />
        </div>
        <CardLink link={item.link} />
      </div>
    </li>
  );
}

function BoardCard({ item, name }: BoardProps) {
  const motif = motifOf(item.board);
  const style = boardStyles[motif];
  return (
    <article className={cardFrame}>
      <span aria-hidden="true" className={cn("absolute inset-x-0 top-0 h-1 bg-linear-to-r", style.accent)} />
      <div aria-hidden="true" className={cn("absolute -top-8 -right-8 size-28 rounded-full", style.tint)} />
      <BoardMotif
        motif={motif}
        className="absolute top-2 -right-2 w-28 opacity-80 transition-transform duration-[var(--motion-smooth)] ease-[var(--ease-premium)] group-hover:scale-105"
      />
      <span className={cn("relative grid size-10 place-items-center rounded-xl bg-linear-to-br shadow-raised", style.accent, style.iconText)}>
        <Icon name={item.icon || style.icon} className="size-5" />
      </span>
      <h3 className="mt-5 text-xl font-semibold">
        <CardName link={item.link} name={name} />
      </h3>
      {item.text && <p className="relative mt-1 text-sm text-slate-text">{item.text}</p>}
      <Artwork image={item.image} className="mt-4 mb-0" />
      <LinkLabel link={item.link} />
    </article>
  );
}

function ElementTile({ item, index = 0, name, fullName }: BoardProps) {
  const style = boardStyles[motifOf(item.board)];
  return (
    <article className={cardFrame}>
      <span aria-hidden="true" className={cn("absolute inset-x-0 top-0 h-1.5 bg-linear-to-r", style.accent)} />
      <div aria-hidden="true" className="flex items-start justify-between text-sm text-slate-text">
        <span className="font-semibold">{item.icon ? <Icon name={item.icon} className="size-5" /> : index + 1}</span>
        <span className="font-display italic">{item.accent}</span>
      </div>
      <h3 className="mt-5 font-display text-3xl leading-tight font-bold text-navy transition-colors duration-[var(--motion-base)] group-hover:text-gold-dark lg:text-4xl">
        {name}
      </h3>
      <span aria-hidden="true" className={cn("mt-3 block h-0.5 w-10 rounded-full bg-linear-to-r", style.accent)} />
      <p className="mt-3 text-sm text-slate-text">{fullName}</p>
      {item.text && <p className="mt-1 text-sm text-slate-text">{item.text}</p>}
      <Artwork image={item.image} className="mt-4 mb-0" />
      <CardLink link={item.link} className="mt-auto pt-4" />
    </article>
  );
}

/* --- subjects --- */

type SubjectItem = Entry & {
  subject: string;
  levelLabel: string;
  icon?: IconValue;
  text?: string;
  tagsLabel: string;
  tags: (Entry & { text: string })[];
  link: LinkValue;
  image: ImageValue;
};
type SubjectsContent = { eyebrow: string; heading: string; intro: string; awaitingLabel: string; subjects: SubjectItem[] };

/** The chosen artwork, or the drawing that belongs to the subject, with the class label on it. */
function SubjectPicture({ item }: { item: SubjectItem }) {
  return (
    <>
      <div className="image-reveal h-full">
        {hasImage(item.image) ? (
          <Artwork image={item.image} className="mb-0 h-full rounded-none" />
        ) : (
          <SubjectArt subject={item.subject === "science" ? "science" : "math"} />
        )}
      </div>
      {item.levelLabel && (
        <span className="absolute top-3 left-3 rounded-full bg-gold px-2.5 py-0.5 text-[0.7rem] font-bold tracking-[0.14em] text-navy uppercase shadow-raised">
          {item.levelLabel}
        </span>
      )}
    </>
  );
}

function SubjectTags({ item }: { item: SubjectItem }) {
  const tags = shown(item.tags);
  if (!tags.length) return null;
  return (
    <ul className="mt-3 flex flex-wrap gap-1.5" aria-label={item.tagsLabel || undefined}>
      {tags.map((tag) => (
        <li key={tag.id} className="rounded-full border border-line bg-mist px-2.5 py-0.5 text-xs text-navy">
          {tag.text}
        </li>
      ))}
    </ul>
  );
}

function SubjectCard({ item, name, awaitingLabel }: { item: SubjectItem; name: string; awaitingLabel?: string }) {
  return (
    <div className="group hover-lift h-full rounded-card">
      <article
        className={`relative grid h-full overflow-hidden rounded-card border border-line bg-white text-navy shadow-soft ${focusRing} sm:grid-cols-[0.9fr_1.1fr]`}
      >
        <div className="zoom-on-hover relative aspect-[5/2] overflow-hidden bg-brand-gradient sm:aspect-auto sm:min-h-44">
          <SubjectPicture item={item} />
        </div>
        <div className="flex flex-col p-5 sm:p-6">
          <h3 className="text-2xl font-semibold">
            <CardName link={item.link} name={name} />
          </h3>
          {item.text && <p className="mt-2 text-sm leading-relaxed text-slate-text">{item.text}</p>}
          {awaitingLabel && <AwaitingPill className="mt-3">{awaitingLabel}</AwaitingPill>}
          <SubjectTags item={item} />
          <LinkLabel link={item.link} />
        </div>
      </article>
    </div>
  );
}

export function SubjectsBody({ content, layout, id, page, dark, joined }: BodyProps<SubjectsContent>) {
  const subjects = shown(content.subjects).map((item) => ({ item, name: nameOf(page.shared.subjects, item.subject) }));
  if (layout === "companion") {
    return (
      <>
        <Heading id={id} text={content} dark={dark} />
        <Reveal index={1} className={subjects.length > 1 ? "grid gap-4" : undefined}>
          {subjects.map((subject) => (
            <SubjectCard key={subject.item.id} {...subject} awaitingLabel={content.awaitingLabel} />
          ))}
        </Reveal>
      </>
    );
  }
  const faculty = layout === "faculty-panels";
  return (
    <>
      <Heading id={id} text={content} dark={dark} joined={joined} />
      <ul className={cn("grid md:grid-cols-2", faculty ? "mt-6 gap-5 lg:gap-6" : "mt-7 gap-4 lg:gap-5", onCards(dark))}>
        {subjects.map((subject, index) => (
          <li key={subject.item.id}>
            <Reveal index={index} className="h-full">
              {faculty ? (
                <FacultyPanel {...subject} awaitingLabel={content.awaitingLabel} />
              ) : (
                <SubjectCard {...subject} awaitingLabel={content.awaitingLabel} />
              )}
            </Reveal>
          </li>
        ))}
      </ul>
    </>
  );
}

function FacultyPanel({ item, name, awaitingLabel }: { item: SubjectItem; name: string; awaitingLabel: string }) {
  return (
    <div className="group hover-lift h-full rounded-panel">
      <article className="flex h-full flex-col overflow-hidden rounded-panel border border-line bg-white shadow-soft">
        <div className="zoom-on-hover relative aspect-[2/1] overflow-hidden bg-brand-gradient">
          <SubjectPicture item={item} />
        </div>
        <div className="flex flex-1 flex-col p-5 sm:p-6">
          <h3 className="text-2xl font-semibold">{name}</h3>
          {(item.text || awaitingLabel) && (
            <div className="mt-4 flex items-center gap-4 rounded-card border border-dashed border-gold/50 bg-gold/[0.04] p-4">
              {item.icon && (
                <span
                  aria-hidden="true"
                  className="grid size-12 shrink-0 place-items-center rounded-full border-2 border-dashed border-navy/20 text-navy/40"
                >
                  <Icon name={item.icon} className="size-6" />
                </span>
              )}
              <div>
                {awaitingLabel && (
                  <p className="inline-flex items-center gap-1.5 text-[0.7rem] font-semibold tracking-[0.12em] text-gold-dark uppercase">
                    <span aria-hidden="true" className="size-1.5 rounded-full bg-gold" />
                    {awaitingLabel}
                  </p>
                )}
                {item.text && <p className="mt-1 text-sm text-slate-text">{item.text}</p>}
              </div>
            </div>
          )}
          <SubjectTags item={item} />
          {hasLink(item.link) && (
            <div className="mt-auto pt-5">
              <TextLink link={item.link} />
            </div>
          )}
        </div>
      </article>
    </div>
  );
}

/* --- the details of one class-and-board page --- */

type ProfileContent = {
  heading: string;
  subjects: SubjectItem[];
  factsLabel: string;
  officialNameLabel: string;
  facts: Fact[];
  disclaimer: string;
};

export function BoardProfileBody({ content, id, page }: BodyProps<ProfileContent>) {
  const board = page.board ? page.shared.boards[page.board] : undefined;
  const style = boardStyles[motifOf(page.board)];
  const facts = [
    ...(board ? [{ id: "official-name", label: content.officialNameLabel, value: board.fullName }] : []),
    ...shown(content.facts),
  ];
  return (
    <>
      <div>
        {content.heading && (
          <h2 id={id} className="text-2xl font-semibold sm:text-3xl">
            {content.heading}
          </h2>
        )}
        <ul className="mt-6 grid gap-4">
          {shown(content.subjects).map((item, index) => (
            <li key={item.id}>
              <Reveal index={index}>
                <SubjectCard item={item} name={nameOf(page.shared.subjects, item.subject)} />
              </Reveal>
            </li>
          ))}
        </ul>
      </div>
      <Reveal index={1} className="lg:sticky lg:top-24">
        <aside
          aria-label={content.factsLabel || undefined}
          className="relative overflow-hidden rounded-card border border-line bg-mist p-5 text-navy sm:p-6"
        >
          <span aria-hidden="true" className={cn("absolute inset-x-0 top-0 h-1 bg-linear-to-r", style.accent)} />
          <dl className="space-y-4">
            {facts.map((fact) => (
              <div key={fact.id}>
                <dt className="text-xs font-semibold tracking-[0.14em] text-slate-text uppercase">{fact.label}</dt>
                <dd className="mt-1 font-medium text-navy">{fact.value}</dd>
              </div>
            ))}
          </dl>
          {content.disclaimer && (
            <p className="mt-5 flex gap-2.5 border-t border-line pt-4 text-sm leading-relaxed text-slate-text">
              <Icon name="document" className="size-5 shrink-0 text-gold-dark" />
              {content.disclaimer}
            </p>
          )}
        </aside>
      </Reveal>
    </>
  );
}
