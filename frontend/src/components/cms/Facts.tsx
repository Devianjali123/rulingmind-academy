import type { CSSProperties } from "react";

import { Icon } from "@/components/illustrations/Icons";
import { PauseOffscreen } from "@/components/motion/PauseOffscreen";
import { Reveal } from "@/components/motion/Reveal";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { cn } from "@/lib/cn";
import { shown, type Entry, type IconValue, type StatusValue } from "@/lib/cms/document";

import { Heading, muted, onCards, type BodyProps } from "./parts";

export type Fact = Entry & { icon: IconValue; label: string; value: string; status: StatusValue };
type FactsContent = {
  eyebrow: string;
  heading: string;
  intro: string;
  statement: string;
  icons: (Entry & { icon: IconValue })[];
  factsHeading: string;
  facts: Fact[];
  confirmedLabel: string;
  awaitingLabel: string;
  accent: string;
  accentLabel: string;
};
type Props = BodyProps<FactsContent>;

/** "Key facts": one set of content, five designs. */
export function FactsBody(props: Props) {
  if (props.layout === "panel") return <Panel {...props} />;
  if (props.layout === "status-board") return <StatusBoard {...props} />;
  if (props.layout === "graph-paper") return <GraphPaper {...props} />;
  if (props.layout === "orbit") return <Orbit {...props} />;
  return <Statement {...props} />;
}

function IconRow({ icons }: { icons: FactsContent["icons"] }) {
  const visible = shown(icons).filter((item) => item.icon);
  if (!visible.length) return null;
  return (
    <div className="mt-6 flex items-center gap-3 text-navy">
      {visible.map(
        (item) =>
          item.icon && (
            <span key={item.id} aria-hidden="true" className="grid size-12 place-items-center rounded-2xl bg-white text-gold-dark shadow-soft">
              <Icon name={item.icon} className="size-6" />
            </span>
          ),
      )}
    </div>
  );
}

/** Text of a fact, with "awaiting" shown in words. */
function Status({ fact, content, dark }: { fact: Fact; content: FactsContent; dark?: boolean }) {
  const label = fact.status === "awaiting" ? content.awaitingLabel : fact.status === "confirmed" ? content.confirmedLabel : "";
  if (!label) return null;
  return <p className={cn("mt-1 text-[0.7rem] font-semibold", dark ? "text-gold-light" : "text-gold-dark")}>{label}</p>;
}

function Statement({ content, id, dark }: Props) {
  const facts = shown(content.facts);
  return (
    <>
      <Reveal>
        {content.eyebrow && <Eyebrow className={dark ? "text-gold-light" : "text-slate-text"}>{content.eyebrow}</Eyebrow>}
        {content.heading && (
          <h2 id={id} className="mt-4 text-3xl font-semibold sm:text-4xl lg:text-5xl">
            {content.heading}
          </h2>
        )}
        {content.intro && <p className={cn("mt-3 text-lg", muted(dark))}>{content.intro}</p>}
        {content.statement && (
          <blockquote className="relative mt-8 border-l-2 border-gold pl-6">
            <span aria-hidden="true" className="absolute -top-6 -left-1 font-display text-7xl leading-none text-gold/30">
              “
            </span>
            <p className={cn("font-display text-2xl leading-snug sm:text-3xl", dark ? "text-white" : "text-navy")}>{content.statement}</p>
          </blockquote>
        )}
        <IconRow icons={content.icons} />
      </Reveal>
      {facts.length > 0 && (
        <Reveal index={1}>
          {content.factsHeading && <h3 className="mb-3 text-lg font-semibold">{content.factsHeading}</h3>}
          <dl className={cn("overflow-hidden rounded-panel border border-line bg-white shadow-soft", onCards(dark))}>
            {facts.map((fact) => (
              // Only <dt> and <dd> inside each group (valid list markup, WCAG 1.3.1). An icon sits inside the term,
              // placed where the former first column was; with an icon the minimum height keeps each row at least
              // as tall as the icon (icon 2.75rem + padding, + 1px border except on the last row): same look.
              <div
                key={fact.id}
                className={cn(
                  "group relative flex flex-col justify-center border-b border-line p-5 last:border-b-0 sm:p-6",
                  fact.icon &&
                    "min-h-[calc(5.25rem+1px)] pl-20 last:min-h-[5.25rem] sm:min-h-[calc(5.75rem+1px)] sm:pl-[5.25rem] sm:last:min-h-[5.75rem]",
                )}
              >
                <dt className="text-xs font-semibold tracking-[0.14em] text-slate-text uppercase">
                  {fact.icon && (
                    <span className="absolute top-1/2 left-5 grid size-11 -translate-y-1/2 place-items-center rounded-xl bg-mist text-navy transition-colors duration-[var(--motion-base)] group-hover:bg-navy group-hover:text-gold-light sm:left-6">
                      <Icon name={fact.icon} className="size-5" />
                    </span>
                  )}
                  {fact.label}
                </dt>
                <dd className="mt-0.5 font-medium text-navy">
                  {fact.value}
                  <Status fact={fact} content={content} />
                </dd>
              </div>
            ))}
          </dl>
        </Reveal>
      )}
    </>
  );
}

function Panel({ content, id, dark }: Props) {
  const facts = shown(content.facts);
  return (
    <>
      <Heading id={id} text={content} dark={dark} introClass="mt-4 text-lg leading-relaxed">
        {content.statement && <p className={cn("mt-4 text-lg leading-relaxed", muted(dark))}>{content.statement}</p>}
        <IconRow icons={content.icons} />
      </Heading>
      <Reveal index={1}>
        <div
          data-tone="dark"
          className="relative isolate overflow-hidden rounded-card bg-brand-gradient p-6 text-white shadow-floating sm:p-7"
        >
          <div aria-hidden="true" className="absolute -top-20 -right-20 -z-10 size-64 rounded-full bg-gold/25 blur-3xl" />
          <div aria-hidden="true" className="rule-gold absolute inset-x-10 top-0 h-px" />
          {content.factsHeading && (
            <h3 className="font-sans text-xs font-semibold tracking-[0.18em] text-gold-light uppercase">{content.factsHeading}</h3>
          )}
          <dl className="mt-4 divide-y divide-white/10">
            {facts.map((fact) => (
              // Only <dt> and <dd> inside each group (valid list markup, WCAG 1.3.1); the decorative icon sits
              // inside the term, placed where the former first column was (same look).
              <div key={fact.id} className="py-3 pl-10 first:pt-0 last:pb-0">
                <dt className="relative text-xs font-semibold tracking-[0.14em] text-white/65 uppercase">
                  <span
                    aria-hidden="true"
                    className="absolute top-0.5 -left-10 grid size-7 place-items-center rounded-full bg-gold/20 text-gold-light"
                  >
                    <Icon name={fact.icon || "check"} className="size-4" />
                  </span>
                  {fact.label}
                </dt>
                <dd className="mt-1 text-base font-medium text-white">
                  {fact.value}
                  <Status fact={fact} content={content} dark />
                </dd>
              </div>
            ))}
          </dl>
        </div>
      </Reveal>
    </>
  );
}

function StatusBoard({ content, id, dark, joined }: Props) {
  const facts = shown(content.facts);
  const columns = [
    { confirmed: true, label: content.confirmedLabel, facts: facts.filter((fact) => fact.status !== "awaiting") },
    { confirmed: false, label: content.awaitingLabel, facts: facts.filter((fact) => fact.status === "awaiting") },
  ].filter((column) => column.facts.length > 0);
  return (
    <>
      <Heading id={id} text={content} dark={dark} joined={joined}>
        {content.statement && <p className={cn("mt-3 text-lg", muted(dark))}>{content.statement}</p>}
      </Heading>
      <div className={cn("mt-6 grid gap-5 lg:gap-6", columns.length > 1 && "lg:grid-cols-2", onCards(dark))}>
        {columns.map(({ confirmed, label, facts: items }, columnIndex) => (
          <Reveal key={label} index={columnIndex} className="h-full">
            <div
              className={cn(
                "h-full rounded-panel p-4 sm:p-5",
                confirmed ? "bg-mist" : cn("border border-dashed border-gold/50", dark ? "bg-white" : "bg-gold/[0.04]"),
              )}
            >
              <h3 className="flex items-center justify-between gap-3 px-1 pb-4">
                <span className="inline-flex items-center gap-2 font-display text-xl font-semibold">
                  <span
                    aria-hidden="true"
                    className={cn(
                      "grid size-7 place-items-center rounded-full",
                      confirmed ? "bg-navy text-gold-light" : "border-2 border-dashed border-gold text-gold-dark",
                    )}
                  >
                    {confirmed ? <Icon name="check" className="size-4" /> : <span className="size-1.5 rounded-full bg-gold" />}
                  </span>
                  {label}
                </span>
                <span className="rounded-full bg-white px-2.5 py-0.5 text-sm font-semibold text-slate-text shadow-soft">{items.length}</span>
              </h3>
              <ul className="space-y-2.5">
                {items.map((fact) => (
                  <li
                    key={fact.id}
                    className={cn(
                      "group flex items-start gap-4 rounded-card p-4 transition-transform duration-[var(--motion-base)] ease-[var(--ease-premium)] hover:-translate-y-0.5",
                      confirmed ? "bg-white shadow-soft" : "border border-dashed border-navy/15 bg-white/70",
                    )}
                  >
                    {fact.icon && (
                      <span
                        className={cn(
                          "grid size-10 shrink-0 place-items-center rounded-xl",
                          confirmed ? "bg-navy text-gold-light" : "bg-gold/15 text-gold-deep",
                        )}
                      >
                        <Icon name={fact.icon} className="size-5" />
                      </span>
                    )}
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-semibold tracking-[0.14em] text-slate-text uppercase">{fact.label}</p>
                      <p className={cn("mt-0.5", confirmed ? "font-medium text-navy" : "text-slate-text")}>{fact.value}</p>
                    </div>
                    {label && <span className="sr-only">({label})</span>}
                  </li>
                ))}
              </ul>
            </div>
          </Reveal>
        ))}
      </div>
    </>
  );
}

function GraphPaper({ content, id, dark, joined }: Props) {
  return (
    <>
      <Heading id={id} text={content} dark={dark} joined={joined}>
        {content.statement && <p className={cn("mt-3 text-lg", muted(dark))}>{content.statement}</p>}
      </Heading>
      <ul className={cn("mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4 lg:gap-5", onCards(dark))}>
        {shown(content.facts).map((fact, index) => (
          <li key={fact.id}>
            <Reveal index={index} className="h-full">
              <div className="group hover-lift relative h-full overflow-hidden rounded-card border border-line bg-white p-5 shadow-soft">
                <span aria-hidden="true" className="absolute inset-x-0 top-0 h-1 bg-linear-to-r from-gold to-gold-light" />
                <span aria-hidden="true" className="absolute top-3 right-4 font-display text-sm text-slate-text/50 italic">
                  ({index + 1})
                </span>
                {fact.icon && (
                  <span className="grid size-10 place-items-center rounded-lg border border-line bg-mist text-navy transition-colors duration-[var(--motion-base)] group-hover:border-gold group-hover:bg-gold/15">
                    <Icon name={fact.icon} className="size-5" />
                  </span>
                )}
                <p className="mt-4 text-xs font-semibold tracking-[0.14em] text-slate-text uppercase">{fact.label}</p>
                <p className="mt-1 font-medium text-navy">{fact.value}</p>
                <Status fact={fact} content={content} />
              </div>
            </Reveal>
          </li>
        ))}
      </ul>
    </>
  );
}

function Orbit({ content, id }: Props) {
  const facts = shown(content.facts);
  const half = Math.ceil(facts.length / 2);
  const column = (items: Fact[], offset: number, left: boolean) => (
    <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-1">
      {items.map((fact, index) => (
        <li key={fact.id}>
          <Reveal index={index + offset} className="h-full">
            <div className={cn("glass-dark flex h-full items-center gap-4 rounded-card p-5", left && "lg:flex-row-reverse lg:text-right")}>
              {fact.icon && (
                <span className="grid size-11 shrink-0 place-items-center rounded-full bg-gold/15 text-gold-light ring-1 ring-gold/40">
                  <Icon name={fact.icon} className="size-5" />
                </span>
              )}
              <div>
                <p className="text-xs font-semibold tracking-[0.14em] text-gold-light uppercase">{fact.label}</p>
                <p className="mt-1 font-medium">{fact.value}</p>
                <Status fact={fact} content={content} dark />
              </div>
            </div>
          </Reveal>
        </li>
      ))}
    </ul>
  );
  return (
    <>
      <Heading id={id} text={content} dark align="center">
        {content.statement && <p className="mt-3 text-lg text-white/80">{content.statement}</p>}
      </Heading>
      <div className="mt-7 grid items-center gap-4 lg:grid-cols-[1fr_auto_1fr] lg:gap-8">
        {column(facts.slice(0, half), 0, true)}
        <PauseOffscreen aria-hidden="true" className="relative mx-auto hidden size-56 lg:block">
          <svg viewBox="0 0 220 220" className="absolute inset-0 size-full" role="presentation">
            <circle cx="110" cy="110" r="104" fill="none" stroke="#FFFFFF" strokeOpacity="0.1" />
            <g className="spin-slow" style={{ "--spin-duration": "60s" } as CSSProperties}>
              <circle
                cx="110"
                cy="110"
                r="86"
                fill="none"
                stroke="#C49A42"
                strokeOpacity="0.5"
                strokeDasharray="2 8"
                strokeLinecap="round"
              />
              <circle cx="196" cy="110" r="5" fill="#E3C27A" />
              <circle cx="24" cy="110" r="3" fill="#FFFFFF" fillOpacity="0.7" />
            </g>
            <circle cx="110" cy="110" r="62" fill="#FFFFFF" fillOpacity="0.05" stroke="#FFFFFF" strokeOpacity="0.2" />
          </svg>
          <div className="absolute inset-0 grid place-items-center text-center">
            <div>
              {content.accent && <p className="font-display text-5xl font-bold text-gold-gradient">{content.accent}</p>}
              {content.accentLabel && (
                <p className="mt-1 text-sm font-semibold tracking-[0.16em] text-white/70 uppercase">{content.accentLabel}</p>
              )}
            </div>
          </div>
        </PauseOffscreen>
        {column(facts.slice(half), half, false)}
      </div>
    </>
  );
}
