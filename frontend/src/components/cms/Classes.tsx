import type { CSSProperties } from "react";

import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { cn } from "@/lib/cn";
import { classesOf, hasLink, shown, type Entry, type IconValue, type ImageValue, type LinkValue } from "@/lib/cms/document";

import type { Fact } from "./Facts";
import { Artwork, ButtonLink, Heading, MoreLink, muted, nameOf, onCards, SiteLink, TextLink, type BodyProps } from "./parts";

/* Programmes and Classes 6–12. Names and groups come from the shared records. */

type Band = Entry & { programme: string; rangeLabel: string; icon: IconValue; text: string; link: LinkValue; image: ImageValue };
type ClassItem = Entry & { classLevel: number | null; text: string; link: LinkValue; image: ImageValue };
type ClassesContent = {
  eyebrow: string;
  heading: string;
  intro: string;
  classLabel: string;
  currentLabel?: string;
  programmes: Band[];
  classes: ClassItem[];
  moreLink: LinkValue;
};

const address = (item: ClassItem) => ({ href: item.link.href || `/class-${item.classLevel}`, newTab: item.link.newTab });

function bandsWithClasses({ content, page }: Pick<BodyProps<ClassesContent>, "content" | "page">) {
  const bands = shown(content.programmes).map((band) => ({
    band,
    name: nameOf(page.shared.programmes, band.programme),
    classes: classesOf(page.shared, content.classes, band.programme),
  }));
  const columns = bands.map(({ classes }) => `${Math.max(classes.length, 1)}fr`).join(" ");
  return { bands, style: { "--cols": columns } as CSSProperties };
}

/** Every class has the same tile; a class page marks its own with a ring. */
export function ClassSelectorBody({ content, layout, id, page, dark, joined }: BodyProps<ClassesContent>) {
  const { bands, style } = bandsWithClasses({ content, page });
  const heading = <Heading id={id} text={content} dark={dark} joined={joined} />;
  const link = !joined && layout !== "plain" && hasLink(content.moreLink) ? content.moreLink : null;
  return (
    <>
      {link ? (
        <div className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
          {heading}
          {layout === "button" ? (
            <ButtonLink link={link} className="shrink-0 self-start md:self-end" />
          ) : (
            <TextLink link={link} dark={dark} className="shrink-0" />
          )}
        </div>
      ) : (
        heading
      )}
      <div className="mt-6 grid gap-4 lg:[grid-template-columns:var(--cols)] lg:gap-5" style={style}>
        {bands.map(({ band, name, classes }, index) => (
          <Reveal key={band.id} index={index} className="h-full">
            <section
              aria-label={[`${name} programme`, band.rangeLabel].filter(Boolean).join(", ")}
              className={cn(
                "relative h-full overflow-hidden rounded-panel p-3 sm:p-4",
                dark ? "border border-white/10 bg-white/[0.05]" : "border border-line bg-white shadow-soft",
              )}
            >
              <span aria-hidden="true" className="accent-bar absolute inset-x-0 top-0 h-1" />
              <Artwork image={band.image} />
              <header className="flex items-baseline justify-between gap-2 px-1 pt-1 pb-3">
                <h3 className={cn("text-xl font-semibold", band.icon && "flex items-center gap-2")}>
                  {band.icon && <Icon name={band.icon} className={cn("size-5", dark ? "text-gold-light" : "text-gold-dark")} />}
                  {name}
                </h3>
                <p
                  className={cn(
                    "text-xs font-semibold tracking-[0.12em] whitespace-nowrap uppercase",
                    dark ? "text-gold-light" : "text-gold-dark",
                  )}
                >
                  {band.rangeLabel}
                </p>
              </header>
              {band.text && <p className={cn("px-1 pb-3 text-sm", muted(dark))}>{band.text}</p>}
              <ul className={cn("grid gap-2.5", classes.length === 3 ? "grid-cols-3" : "grid-cols-2")}>
                {classes.map((item) => (
                  <li key={item.id}>
                    <ClassTile
                      item={item}
                      here={page.classLevel !== null && page.classLevel === item.classLevel}
                      labels={content}
                      dark={dark}
                    />
                  </li>
                ))}
              </ul>
              {hasLink(band.link) && (
                <p className="px-1 pt-3">
                  <TextLink link={band.link} dark={dark} />
                </p>
              )}
            </section>
          </Reveal>
        ))}
      </div>
      {layout === "plain" && <MoreLink link={content.moreLink} dark={dark} joined={joined} />}
    </>
  );
}

function ClassTile({ item, here, labels, dark }: { item: ClassItem; here: boolean; labels: ClassesContent; dark: boolean }) {
  return (
    <SiteLink
      link={address(item)}
      current={here}
      className={cn(
        "class-tile group relative flex h-full flex-col items-start overflow-hidden rounded-card p-3 sm:p-4",
        dark ? "border border-white/15 bg-white/[0.06] text-white" : "border border-line bg-linear-to-b from-white to-mist text-navy",
        here && (dark ? "ring-2 ring-gold-light" : "ring-2 ring-gold ring-offset-2 ring-offset-white"),
      )}
    >
      <Artwork image={item.image} className="mb-2" />
      <span className={cn("text-[0.65rem] font-semibold tracking-[0.16em] uppercase", dark ? "text-white/65" : "text-slate-text")}>
        {labels.classLabel}
      </span>
      <span className="class-tile-number font-display text-4xl leading-none font-semibold sm:text-5xl">{item.classLevel}</span>
      {item.text && <span className={cn("mt-1.5 text-xs", muted(dark))}>{item.text}</span>}
      {item.link.label && (
        <span
          className={cn(
            "mt-2.5 inline-flex items-center gap-1 text-[0.7rem] font-semibold max-sm:sr-only",
            dark ? "text-gold-light" : "text-gold-dark",
          )}
        >
          {item.link.label}
          <Icon name="arrow-right" className="size-3.5 transition-transform duration-[var(--motion-base)] group-hover:translate-x-0.5" />
        </span>
      )}
      {here && labels.currentLabel && <span className="sr-only"> ({labels.currentLabel})</span>}
    </SiteLink>
  );
}

/** The Class 6–12 track with one card per programme. */
export function RoadmapBody({ content, id, page, dark, joined }: BodyProps<ClassesContent>) {
  const { bands, style } = bandsWithClasses({ content, page });
  return (
    <>
      <Heading id={id} text={content} dark={dark} joined={joined} />
      <div className="mt-7 grid gap-x-4 gap-y-8 md:[grid-template-columns:var(--cols)]" style={style}>
        {bands.map(({ band, name, classes }, index) => {
          const label = [name, band.rangeLabel].filter(Boolean).join(": ");
          return (
            <Reveal key={band.id} index={index} className="flex flex-col">
              <div className="relative">
                <span aria-hidden="true" className="track-line absolute top-5 right-0 left-0 h-1 rounded-full md:-mx-2" />
                <ul aria-label={label} className="relative flex justify-around">
                  {classes.map((item) => (
                    <li key={item.id}>
                      <SiteLink link={address(item)} className="group flex flex-col items-center rounded-full p-0.5">
                        <span className="track-node grid size-11 place-items-center rounded-full border-2 border-gold/70 bg-white font-display text-lg font-semibold text-navy shadow-soft">
                          {content.classLabel && <span className="sr-only">{content.classLabel} </span>}
                          {item.classLevel}
                        </span>
                      </SiteLink>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="mt-5 flex-1">
                <article className="card-premium relative flex h-full flex-col overflow-hidden rounded-card border border-line bg-white p-5 text-navy shadow-soft sm:p-6">
                  <span aria-hidden="true" className="accent-bar absolute inset-x-0 top-0 h-1" />
                  <Artwork image={band.image} />
                  {band.rangeLabel && (
                    <p className="text-xs font-semibold tracking-[0.14em] text-gold-dark uppercase">{band.rangeLabel}</p>
                  )}
                  <h3 className={cn("mt-1.5 text-2xl font-semibold", band.icon && "flex items-center gap-2")}>
                    {band.icon && <Icon name={band.icon} className="size-6 text-gold-dark" />}
                    {name}
                  </h3>
                  {band.text && <p className="mt-2 text-sm leading-relaxed text-slate-text">{band.text}</p>}
                  {hasLink(band.link) && <TextLink link={band.link} className="mt-3" />}
                  {classes.length > 0 && (
                    <ul aria-label={label} className="mt-auto flex flex-wrap gap-2 pt-5">
                      {classes.map((item) => (
                        <li key={item.id}>
                          <SiteLink
                            link={address(item)}
                            className="group inline-flex min-h-9 items-center gap-1.5 rounded-full border border-navy/15 bg-mist px-3 text-sm font-semibold text-navy transition-[background-color,border-color,color] duration-[var(--motion-base)] hover:border-gold hover:bg-gold/10"
                          >
                            {item.link.label || nameOf(page.shared.classes, item.classLevel)}
                            <Icon
                              name="arrow-right"
                              className="size-3.5 text-gold-dark transition-transform duration-[var(--motion-base)] group-hover:translate-x-0.5"
                            />
                          </SiteLink>
                          {item.text && <p className="mt-1 text-xs text-slate-text">{item.text}</p>}
                        </li>
                      ))}
                    </ul>
                  )}
                </article>
              </div>
            </Reveal>
          );
        })}
      </div>
      <MoreLink link={content.moreLink} dark={dark} joined={joined} />
    </>
  );
}

/* --- the overview of one class page --- */

type Detail = Entry & { text: string; link: LinkValue; image: ImageValue };
type OverviewContent = {
  eyebrow: string;
  heading: string;
  intro: string;
  classesLabel: string;
  classes: ClassItem[];
  subjectsHeading: string;
  subjects: (Detail & { subject: string })[];
  boardsHeading: string;
  boards: (Detail & { board: string })[];
  detailsPending: string;
  disclaimer: string;
  factsHeading: string;
  facts: Fact[];
  awaitingLabel: string;
};

const detailChip =
  "group inline-flex min-h-9 items-center gap-1.5 rounded-full border border-white/20 bg-white/[0.08] px-3 text-sm font-semibold transition-colors duration-[var(--motion-base)] hover:border-gold-light hover:bg-white/15";

function DetailGroup({ label, items }: { label: string; items: (Detail & { name: string })[] }) {
  return (
    <div>
      <dt className="text-xs font-semibold tracking-[0.14em] text-gold-light uppercase">{label}</dt>
      <dd className="mt-2 flex flex-wrap gap-2">
        {items.map((item) => (
          <span key={item.id}>
            <Artwork image={item.image} className="mb-2" />
            {item.link.href ? (
              <SiteLink link={item.link} className={detailChip}>
                {item.link.label || item.name}
                <Icon name="arrow-right" className="size-3.5 text-gold-light transition-transform group-hover:translate-x-0.5" />
              </SiteLink>
            ) : (
              <span className={detailChip}>{item.name}</span>
            )}
            {item.text && <span className="mt-1 block text-xs text-white/70">{item.text}</span>}
          </span>
        ))}
      </dd>
    </div>
  );
}

export function ClassOverviewBody({ content, id, page, dark }: BodyProps<OverviewContent>) {
  const { shared } = page;
  const classes = shown(content.classes);
  const subjects = shown(content.subjects).map((item) => ({ ...item, name: nameOf(shared.subjects, item.subject) }));
  const boards = shown(content.boards).map((item) => ({ ...item, name: nameOf(shared.boards, item.board) }));
  return (
    <>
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
            {page.classLevel}
          </div>
          {content.eyebrow && (
            <p className="relative text-xs font-semibold tracking-[0.16em] text-gold-light uppercase">{content.eyebrow}</p>
          )}
          {content.heading && (
            <h2 id={id} className="relative mt-2 text-2xl font-semibold sm:text-3xl">
              {content.heading}
            </h2>
          )}
          {content.intro && <p className="relative mt-2.5 text-white/80">{content.intro}</p>}
          {classes.length > 0 && (
            <div className="relative mt-5">
              {content.classesLabel && (
                <p className="text-xs font-semibold tracking-[0.14em] text-white/60 uppercase">{content.classesLabel}</p>
              )}
              <ul className="mt-2 flex flex-wrap gap-2">
                {classes.map((item) => {
                  const here = item.classLevel === page.classLevel;
                  return (
                    <li key={item.id}>
                      <SiteLink
                        link={address(item)}
                        current={here}
                        className={cn(
                          "class-chip flex size-11 items-center justify-center rounded-full border font-display text-lg font-semibold",
                          here ? "border-gold-light bg-gold/20 text-gold-light" : "border-white/25 bg-white/[0.06] text-white",
                        )}
                      >
                        <span className="sr-only">Class </span>
                        {item.classLevel}
                      </SiteLink>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
          <div className="relative mt-auto pt-5">
            {subjects.length || boards.length ? (
              <>
                <dl className="grid gap-4 sm:grid-cols-2">
                  {subjects.length > 0 && <DetailGroup label={content.subjectsHeading} items={subjects} />}
                  {boards.length > 0 && <DetailGroup label={content.boardsHeading} items={boards} />}
                </dl>
                {content.disclaimer && <p className="mt-4 text-xs leading-relaxed text-white/60">{content.disclaimer}</p>}
              </>
            ) : (
              content.detailsPending && (
                <p className="flex items-start gap-2.5 rounded-xl border border-white/15 bg-white/[0.06] p-3.5 text-sm text-white/80">
                  <Icon name="book" className="mt-0.5 size-4 shrink-0 text-gold-light" />
                  {content.detailsPending}
                </p>
              )
            )}
          </div>
        </div>
      </Reveal>
      <div>
        {content.factsHeading && (
          <p className={cn("text-xs font-semibold tracking-[0.16em] uppercase", muted(dark))}>{content.factsHeading}</p>
        )}
        <ul className={cn("mt-3 grid gap-3 sm:grid-cols-2", onCards(dark))}>
          {shown(content.facts).map((fact, index) => {
            const awaiting = fact.status === "awaiting";
            return (
              <li key={fact.id}>
                <Reveal index={index} className="h-full">
                  <div className="card-premium flex h-full items-start gap-3 rounded-card border border-line bg-white p-4 shadow-soft">
                    {fact.icon && (
                      <span
                        className={cn(
                          "icon-tile grid size-10 shrink-0 place-items-center rounded-xl",
                          awaiting ? "bg-mist text-navy/70" : "bg-navy text-gold-light",
                        )}
                      >
                        <Icon name={fact.icon} className="size-5" />
                      </span>
                    )}
                    <div className="min-w-0">
                      <p className="text-xs font-semibold tracking-[0.12em] text-slate-text uppercase">{fact.label}</p>
                      <p className={cn("mt-0.5", awaiting ? "text-slate-text" : "font-medium text-navy")}>{fact.value}</p>
                      {awaiting && content.awaitingLabel && (
                        <p className="mt-1 text-[0.7rem] font-semibold text-gold-dark">{content.awaitingLabel}</p>
                      )}
                    </div>
                  </div>
                </Reveal>
              </li>
            );
          })}
        </ul>
      </div>
    </>
  );
}
