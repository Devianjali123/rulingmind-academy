import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { cn } from "@/lib/cn";
import { hasLink, shown, type Entry, type IconValue, type ImageValue, type LinkValue } from "@/lib/cms/document";

import { Artwork, CardLink, columnClass, Heading, MoreLink, muted, onCards, SiteLink, TextLink, type BodyProps } from "./parts";

type Card = Entry & { icon: IconValue; title: string; text: string; link: LinkValue; image: ImageValue; accent: string };
type CardsContent = {
  eyebrow: string;
  heading: string;
  intro: string;
  columns: string;
  cards: Card[];
  note: string;
  moreLink: LinkValue;
};
type Props = BodyProps<CardsContent>;
type GridProps = { cards: Card[]; columns: string; dark: boolean };

const two = (index: number) => String(index + 1).padStart(2, "0");

/** "Cards": one set of content, nine designs. */
export function CardsBody(props: Props) {
  const { content, layout, id, dark, joined } = props;
  if (layout === "badges") return <Badges {...props} />;
  const grid: GridProps = { cards: shown(content.cards), columns: content.columns, dark };
  const Grid = grids[layout] ?? SimpleCards;
  return (
    <>
      {layout === "value-cards" && !joined ? (
        <div className="grid gap-6 lg:grid-cols-[0.9fr_1.1fr] lg:items-end lg:gap-10">
          <Heading id={id} text={{ eyebrow: content.eyebrow, heading: content.heading }} dark={dark} />
          {content.intro && (
            <Reveal index={1}>
              <p className={cn("border-l-2 border-gold pl-5 text-lg leading-relaxed", muted(dark))}>{content.intro}</p>
            </Reveal>
          )}
        </div>
      ) : (
        <Heading id={id} text={content} dark={dark} joined={joined} introClass={layout === "numbered-panel" ? "mt-4 text-lg" : undefined} />
      )}
      {grid.cards.length > 0 && <Grid {...grid} />}
      {content.note ? (
        <p className={cn("mt-6 flex flex-wrap items-center gap-x-3 gap-y-1", muted(dark))}>
          {content.note}
          {!joined && hasLink(content.moreLink) && <TextLink link={content.moreLink} dark={dark} />}
        </p>
      ) : (
        <MoreLink link={content.moreLink} dark={dark} joined={joined} />
      )}
    </>
  );
}

function SimpleCards({ cards, columns, dark }: GridProps) {
  return (
    <ul className={cn("mt-6 grid gap-4 lg:gap-5", columnClass(columns, "sm:grid-cols-2 lg:grid-cols-3"), onCards(dark))}>
      {cards.map((card, index) => (
        <li key={card.id}>
          <Reveal index={index} className="h-full">
            <article className="card-premium relative flex h-full flex-col rounded-card border border-line bg-white p-5 shadow-soft sm:p-6">
              <Artwork image={card.image} />
              {card.icon && (
                <span className="icon-tile grid size-11 shrink-0 place-items-center rounded-xl bg-navy text-gold-light">
                  <Icon name={card.icon} className="size-5" />
                </span>
              )}
              <h3 className={cn("text-xl font-semibold", card.icon && "mt-4")}>{card.title}</h3>
              {card.text && <p className="mt-1.5 text-sm leading-relaxed text-slate-text">{card.text}</p>}
              <CardLink link={card.link} className="mt-auto pt-4" />
            </article>
          </Reveal>
        </li>
      ))}
    </ul>
  );
}

function ValueCards({ cards, columns, dark }: GridProps) {
  return (
    <ol className={cn("mt-7 grid gap-4 lg:gap-5", columnClass(columns, "sm:grid-cols-3"), onCards(dark))}>
      {cards.map((card, index) => (
        <li key={card.id}>
          <Reveal index={index} className="h-full">
            <div className="group hover-lift h-full rounded-card">
              <article className="relative h-full overflow-hidden rounded-card border border-line bg-white p-5 shadow-soft sm:p-6">
                <span
                  aria-hidden="true"
                  className="absolute inset-x-0 top-0 h-1 origin-left scale-x-[0.18] bg-linear-to-r from-gold to-gold-light transition-transform duration-[var(--motion-smooth)] ease-[var(--ease-premium)] group-hover:scale-x-100"
                />
                <Artwork image={card.image} />
                <div className="flex items-center gap-4">
                  {card.icon && (
                    <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-brand-gradient text-gold-light shadow-raised transition-transform duration-[var(--motion-smooth)] ease-[var(--ease-premium)] group-hover:-rotate-6">
                      <Icon name={card.icon} className="size-6" />
                    </span>
                  )}
                  <h3 className="text-xl font-semibold">{card.title}</h3>
                  <span aria-hidden="true" className="ml-auto font-display text-3xl font-semibold text-navy/[0.08]">
                    {card.accent || two(index)}
                  </span>
                </div>
                {card.text && <p className="mt-3 text-[0.95rem] leading-relaxed text-slate-text">{card.text}</p>}
                <CardLink link={card.link} className="mt-4" />
              </article>
            </div>
          </Reveal>
        </li>
      ))}
    </ol>
  );
}

function NumberedPanel({ cards, columns, dark }: GridProps) {
  const wide = columns === "2" ? "md:grid-cols-2" : columns === "4" ? "md:grid-cols-4" : "md:grid-cols-3";
  return (
    <Reveal index={1}>
      <ul
        className={cn(
          "mt-7 grid overflow-hidden rounded-panel border border-line bg-white shadow-soft md:divide-x md:divide-line",
          wide,
          onCards(dark),
        )}
      >
        {cards.map((card, index) => (
          <li key={card.id} className="group relative border-line p-6 max-md:border-b max-md:last:border-b-0 sm:p-7">
            <div
              aria-hidden="true"
              className="absolute inset-0 -z-0 bg-linear-to-b from-gold/[0.07] to-transparent opacity-0 transition-opacity duration-[var(--motion-smooth)] group-hover:opacity-100"
            />
            <Artwork image={card.image} />
            <div className="relative flex items-start gap-4 md:max-lg:flex-col md:max-lg:gap-3">
              {card.icon && (
                <span className="relative grid size-12 shrink-0 place-items-center rounded-full bg-navy text-gold-light ring-4 ring-gold/20 transition-transform duration-[var(--motion-smooth)] ease-[var(--ease-premium)] group-hover:scale-110">
                  <Icon name={card.icon} className="size-6" />
                </span>
              )}
              <div>
                <p aria-hidden="true" className="text-xs font-semibold tracking-[0.16em] text-gold-dark">
                  {card.accent || two(index)}
                </p>
                <h3 className="mt-0.5 text-xl font-semibold">{card.title}</h3>
                {card.text && <p className="mt-2 text-[0.95rem] leading-relaxed text-slate-text">{card.text}</p>}
                <CardLink link={card.link} className="mt-3" />
              </div>
            </div>
          </li>
        ))}
      </ul>
    </Reveal>
  );
}

function InitialCards({ cards, columns, dark }: GridProps) {
  return (
    <ol className={cn("mt-6 grid gap-4 lg:gap-5", columnClass(columns, "md:grid-cols-3"), onCards(dark))}>
      {cards.map((card, index) => (
        <li key={card.id}>
          <Reveal index={index} className="h-full">
            <div className="group hover-lift relative h-full overflow-hidden rounded-card border border-line bg-white p-6 shadow-soft">
              <span
                aria-hidden="true"
                className="pointer-events-none absolute -right-2 -bottom-5 font-display text-[8rem] leading-none font-bold text-transparent select-none [-webkit-text-stroke:1.5px_rgba(196,154,66,0.35)]"
              >
                {card.accent || card.title.charAt(0)}
              </span>
              <Artwork image={card.image} />
              {card.icon && (
                <span className="relative grid size-11 place-items-center rounded-full bg-navy text-gold-light ring-4 ring-gold/20 transition-transform duration-[var(--motion-smooth)] group-hover:scale-110">
                  <Icon name={card.icon} className="size-5" />
                </span>
              )}
              <h3 className="relative mt-5 text-2xl font-semibold">{card.title}</h3>
              {card.text && <p className="relative mt-2 max-w-[22ch] leading-relaxed text-slate-text">{card.text}</p>}
              <CardLink link={card.link} className="mt-4" />
            </div>
          </Reveal>
        </li>
      ))}
    </ol>
  );
}

function FeatureTiles({ cards, columns, dark }: GridProps) {
  return (
    <ul className={cn("mt-6 grid gap-4 lg:gap-5", columnClass(columns, "sm:grid-cols-2 lg:grid-cols-[1.15fr_1fr_1fr]"), onCards(dark))}>
      {cards.map((card, index) => {
        const feature = index === 0;
        const wide = !feature && index === cards.length - 1 && cards.length % 2 === 0;
        return (
          <li key={card.id} className={cn(feature && "sm:col-span-2 lg:col-span-1 lg:row-span-2", wide && "sm:col-span-2")}>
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
                  {feature && <div aria-hidden="true" className="bg-grid-dark mask-fade absolute inset-0" />}
                  {card.accent && (
                    <span
                      aria-hidden="true"
                      className={cn(
                        "absolute -right-4 -bottom-8 font-display text-[8rem] leading-none font-bold",
                        feature ? "text-gold/20 lg:text-[11rem]" : "text-navy/[0.05]",
                      )}
                    >
                      {card.accent}
                    </span>
                  )}
                  <Artwork image={card.image} />
                  {card.icon && (
                    <span className={cn("relative grid size-11 place-items-center rounded-xl", feature ? "bg-gold text-navy" : "bg-mist text-navy")}>
                      <Icon name={card.icon} className="size-5" />
                    </span>
                  )}
                  <h3 className={cn("relative mt-4 font-semibold", feature ? "text-3xl lg:mt-auto" : "text-xl")}>{card.title}</h3>
                  {card.text && (
                    <p className={cn("relative mt-1.5 text-sm leading-relaxed", feature ? "text-white/80" : "text-slate-text")}>
                      {card.text}
                    </p>
                  )}
                  <CardLink link={card.link} dark={feature} className="mt-4" />
                </article>
              </div>
            </Reveal>
          </li>
        );
      })}
    </ul>
  );
}

function IconRows({ cards, columns, dark }: GridProps) {
  return (
    <ul className={cn("mt-6 grid gap-4", columnClass(columns, "sm:grid-cols-3"), onCards(dark))}>
      {cards.map((card, index) => (
        <li key={card.id}>
          <Reveal index={index} className="h-full">
            <div className="card-premium relative flex h-full items-start gap-4 rounded-card border border-line bg-white p-5 shadow-soft">
              {card.icon && (
                <span className="icon-tile grid size-11 shrink-0 place-items-center rounded-xl bg-navy text-gold-light">
                  <Icon name={card.icon} className="size-5" />
                </span>
              )}
              <div>
                <Artwork image={card.image} />
                <h3 className="font-sans text-base font-semibold">{card.title}</h3>
                {card.text && <p className="mt-1 text-sm leading-relaxed text-slate-text">{card.text}</p>}
                <CardLink link={card.link} className="mt-2" />
              </div>
            </div>
          </Reveal>
        </li>
      ))}
    </ul>
  );
}

function LinkRows({ cards, columns, dark }: GridProps) {
  return (
    <ul className={cn("mt-6 grid gap-3 lg:gap-4", columnClass(columns, "lg:grid-cols-3"), onCards(dark))}>
      {cards.map((card, index) => (
        <li key={card.id}>
          <Reveal index={index} className="h-full">
            <div className="group relative flex h-full items-center gap-4 rounded-card border border-line bg-white p-4 shadow-soft transition-[border-color,transform] duration-[var(--motion-base)] hover:-translate-y-0.5 hover:border-gold/60 has-[a:focus-visible]:ring-2 has-[a:focus-visible]:ring-blue-bright has-[a:focus-visible]:ring-offset-2 sm:p-5">
              {card.icon && (
                <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-mist text-navy transition-colors duration-[var(--motion-base)] group-hover:bg-navy group-hover:text-gold-light">
                  <Icon name={card.icon} className="size-5" />
                </span>
              )}
              <div className="min-w-0 flex-1">
                <Artwork image={card.image} />
                <h3 className="text-lg font-semibold">
                  {card.link.href ? (
                    <SiteLink link={card.link} className="after:absolute after:inset-0 after:z-10 after:rounded-card">
                      {card.title}
                    </SiteLink>
                  ) : (
                    card.title
                  )}
                </h3>
                {card.text && <p className="text-sm text-slate-text">{card.text}</p>}
              </div>
              {card.link.href && (
                <Icon name="arrow-right" className="size-5 shrink-0 text-blue-bright transition-transform group-hover:translate-x-1" />
              )}
            </div>
          </Reveal>
        </li>
      ))}
    </ul>
  );
}

/** A card that opens another website (Student Login) is highlighted. */
function PortalHighlight({ cards, columns, dark }: GridProps) {
  return (
    <ul className={cn("mt-6 grid gap-4 lg:gap-5", columnClass(columns, "md:grid-cols-3"), onCards(dark))}>
      {cards.map((card, index) => {
        const highlight = /^https?:/.test(card.link.href);
        return (
          <li key={card.id}>
            <Reveal index={index} className="h-full">
              <div
                data-tone={highlight ? "dark" : undefined}
                className={cn(
                  "relative flex h-full flex-col overflow-hidden rounded-card p-5 sm:p-6",
                  highlight ? "bg-brand-gradient text-white shadow-floating ring-1 ring-gold/40" : "border border-line bg-white shadow-soft",
                )}
              >
                {highlight && (
                  <div aria-hidden="true" className="absolute -top-14 -right-14 size-40 rounded-full bg-gold/25 blur-2xl" />
                )}
                <Artwork image={card.image} />
                {card.icon && (
                  <span className={cn("relative grid size-11 place-items-center rounded-xl", highlight ? "bg-gold text-navy" : "bg-mist text-navy")}>
                    <Icon name={card.icon} className="size-5" />
                  </span>
                )}
                <h3 className="relative mt-4 text-xl font-semibold">{card.title}</h3>
                <p className={cn("relative mt-1.5 flex-1 text-sm leading-relaxed", highlight ? "text-white/80" : "text-slate-text")}>
                  {card.text}
                </p>
                {hasLink(card.link) && (
                  <div className="relative mt-4">
                    <TextLink link={card.link} dark={highlight} />
                  </div>
                )}
              </div>
            </Reveal>
          </li>
        );
      })}
    </ul>
  );
}

function Badges({ content, id }: Props) {
  return (
    <>
      <Reveal>
        {content.eyebrow && <Eyebrow className="text-gold-light">{content.eyebrow}</Eyebrow>}
        {content.heading && (
          <h2 id={id} className="mt-3 text-3xl font-semibold sm:text-4xl">
            {content.heading}
          </h2>
        )}
        {content.intro && <p className="mt-3 max-w-xl text-lg text-white/80">{content.intro}</p>}
        {content.note && <p className="mt-3 max-w-xl text-sm text-white/70">{content.note}</p>}
        {hasLink(content.moreLink) && <TextLink link={content.moreLink} dark className="mt-5" />}
      </Reveal>
      <Reveal index={1}>
        <ul className="flex flex-wrap gap-3 sm:gap-4">
          {shown(content.cards).map((card) => (
            <li
              key={card.id}
              className="glass-dark flex items-center gap-3 rounded-full py-2 pr-5 pl-2 transition-transform duration-[var(--motion-base)] hover:-translate-y-0.5"
            >
              {card.icon && (
                <span className="grid size-10 place-items-center rounded-full bg-gold text-navy shadow-glow-gold">
                  <Icon name={card.icon} className="size-5" />
                </span>
              )}
              <span className={cn("font-display text-lg font-semibold", !card.icon && "pl-3")}>
                {card.link.href ? <SiteLink link={card.link}>{card.title}</SiteLink> : card.title}
              </span>
            </li>
          ))}
        </ul>
      </Reveal>
    </>
  );
}

const grids: Record<string, (props: GridProps) => React.ReactNode> = {
  cards: SimpleCards,
  "value-cards": ValueCards,
  "numbered-panel": NumberedPanel,
  initials: InitialCards,
  "feature-tiles": FeatureTiles,
  "icon-rows": IconRows,
  "link-rows": LinkRows,
  "portal-highlight": PortalHighlight,
};
