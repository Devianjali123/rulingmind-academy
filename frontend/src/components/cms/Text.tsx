import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { buttonClasses } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { studentLogin } from "@/content/navigation";
import { cn } from "@/lib/cn";
import { hasImage, hasLink, shown, type Block, type Entry, type IconValue, type ImageValue, type LinkValue, type StatusValue } from "@/lib/cms/document";

import { Artwork, AwaitingPill, ButtonLink, Heading, MoreLink, muted, onCards, Rich, SiteLink, TextLink, type BodyProps } from "./parts";

/* Text, notices, questions, related links, legal documents and closing bands. */

/* --- text --- */

type TextContent = { icon: IconValue; eyebrow: string; heading: string; body: Block[]; image: ImageValue; moreLink: LinkValue };

export function TextBody(props: BodyProps<TextContent>) {
  const { content, layout, id, dark, joined } = props;
  if (layout === "centred") return <CentredText {...props} />;
  if (layout === "inline-note") return <InlineNote {...props} />;
  return (
    <div className={cn(hasImage(content.image) && "grid items-center gap-8 lg:grid-cols-[1.2fr_0.8fr] lg:gap-12")}>
      <div className="max-w-3xl">
        {content.icon && (
          <span className={cn("mb-4 grid size-11 place-items-center rounded-xl", dark ? "bg-gold text-navy" : "bg-navy text-gold-light")}>
            <Icon name={content.icon} className="size-5" />
          </span>
        )}
        <Heading id={id} text={content} dark={dark} joined={joined} />
        <Rich value={content.body} dark={dark} className={cn("mt-4 text-lg", muted(dark))} />
        <MoreLink link={content.moreLink} dark={dark} joined={joined} />
      </div>
      <Artwork image={content.image} className="mb-0" natural />
    </div>
  );
}

function CentredText({ content, id, dark }: BodyProps<TextContent>) {
  return (
    <Reveal className="mx-auto max-w-3xl text-center">
      {content.icon && (
        <span className="mx-auto grid size-14 place-items-center rounded-full bg-white text-navy shadow-raised ring-1 ring-gold/40">
          <Icon name={content.icon} className="size-6" />
        </span>
      )}
      {content.eyebrow && (
        <Eyebrow className={cn("mt-5 justify-center", dark ? "text-gold-light" : "text-slate-text")}>{content.eyebrow}</Eyebrow>
      )}
      {content.heading && (
        <h2 id={id} className="mt-3 text-2xl font-semibold sm:text-3xl">
          {content.heading}
        </h2>
      )}
      <Artwork image={content.image} className="mt-5 mb-0" natural />
      <Rich value={content.body} dark={dark} className={cn("mt-4 text-lg", muted(dark))} />
      <MoreLink link={content.moreLink} dark={dark} />
    </Reveal>
  );
}

function InlineNote({ content, id, dark }: BodyProps<TextContent>) {
  return (
    <Reveal
      className={cn(
        "mx-auto flex max-w-3xl flex-col items-center gap-4 rounded-card border border-line p-6 text-center sm:flex-row sm:text-left",
        dark ? "bg-white text-navy" : "bg-mist/60",
      )}
    >
      {content.icon && (
        <span className="grid size-12 shrink-0 place-items-center rounded-full bg-white text-navy shadow-raised ring-1 ring-gold/40">
          <Icon name={content.icon} className="size-6" />
        </span>
      )}
      <div className="flex-1">
        {content.eyebrow && <p className="text-xs font-semibold tracking-[0.14em] text-slate-text uppercase">{content.eyebrow}</p>}
        {content.heading && (
          <h2 id={id} className="font-display text-xl font-semibold">
            {content.heading}
          </h2>
        )}
        <Artwork image={content.image} className="mt-3 mb-0" natural />
        <Rich value={content.body} className="mt-1 leading-normal! text-slate-text" />
      </div>
      {hasLink(content.moreLink) && <TextLink link={content.moreLink} />}
    </Reveal>
  );
}

/* --- awaiting approval notice --- */

type NoticeContent = { label: string; title: string; text: string; icon: IconValue; note: string; noteIcon: IconValue };

export function NoticeBody({ content, id }: BodyProps<NoticeContent>) {
  return (
    <Reveal>
      <div
        data-pending-content="true"
        className="relative overflow-hidden rounded-panel border border-dashed border-gold/60 bg-white p-6 text-navy shadow-soft sm:p-8"
      >
        <div aria-hidden="true" className="bg-grid-light mask-fade absolute inset-0 -z-0" />
        <div className="relative flex flex-col gap-5 sm:flex-row sm:items-start">
          {content.icon && (
            <div className="grid size-12 shrink-0 place-items-center rounded-2xl bg-navy text-gold-light">
              <Icon name={content.icon} className="size-7" />
            </div>
          )}
          <div>
            {content.label && (
              <p className="inline-flex items-center gap-2 rounded-full bg-gold/15 px-3 py-1 text-xs font-semibold tracking-[0.14em] text-gold-deep uppercase">
                <span aria-hidden="true" className="size-1.5 rounded-full bg-gold" />
                {content.label}
              </p>
            )}
            <h2 id={id} className="mt-3 text-2xl font-semibold sm:text-3xl">
              {content.title}
            </h2>
            <div className="mt-3 max-w-2xl leading-relaxed text-slate-text">
              <p className="whitespace-pre-line">{content.text}</p>
              {content.note && (
                <p className="mt-4 flex items-center gap-2 text-sm font-medium text-navy">
                  {content.noteIcon && <Icon name={content.noteIcon} className="size-5 shrink-0 text-gold-dark" />}
                  {content.note}
                </p>
              )}
            </div>
          </div>
        </div>
      </div>
    </Reveal>
  );
}

/* --- questions and answers --- */

type Question = Entry & { question: string; answer: Block[]; status: StatusValue };
type Group = Entry & { icon: IconValue; title: string; questions: Question[] };
type FaqContent = {
  eyebrow: string;
  heading: string;
  intro: string;
  navLabel: string;
  awaitingLabel: string;
  groups: Group[];
  moreLink: LinkValue;
};

/** Native <details>: works with a keyboard and without JavaScript. */
function Questions({ items, awaitingLabel, className }: { items: Question[]; awaitingLabel: string; className?: string }) {
  if (!items.length) return null;
  return (
    <div className={cn("divide-y divide-line overflow-hidden rounded-card border border-line bg-white text-navy shadow-soft", className)}>
      {items.map((item) => (
        <details key={item.id} id={`q-${item.id}`} className="faq-item group scroll-mt-24">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-4 px-5 py-4 text-left font-semibold transition-colors duration-[var(--motion-base)] hover:bg-mist sm:px-6 [&::-webkit-details-marker]:hidden">
            <span className="flex flex-col gap-1.5 sm:flex-row sm:items-center sm:gap-3">
              <span>{item.question}</span>
              {item.status === "awaiting" && <AwaitingPill>{awaitingLabel}</AwaitingPill>}
            </span>
            <span
              aria-hidden="true"
              className="grid size-8 shrink-0 place-items-center rounded-full bg-mist text-navy transition-transform duration-[var(--motion-base)] ease-[var(--ease-premium)] group-open:rotate-90 group-open:bg-gold/20"
            >
              <Icon name="arrow-right" className="size-4" />
            </span>
          </summary>
          <div className="faq-answer space-y-2 px-5 pb-5 text-slate-text sm:px-6">
            <Rich value={item.answer} />
          </div>
        </details>
      ))}
    </div>
  );
}

export function FaqBody({ content, layout, id, dark, joined }: BodyProps<FaqContent>) {
  const groups = shown(content.groups);
  if (layout === "preview") {
    return (
      <>
        <Heading id={id} text={content} dark={dark}>
          {hasLink(content.moreLink) && <TextLink link={content.moreLink} dark={dark} className="mt-5" />}
        </Heading>
        <Reveal index={1} className="space-y-6">
          {groups.map((group) => (
            <div key={group.id}>
              {group.title && <h3 className="mb-3 text-lg font-semibold">{group.title}</h3>}
              <Questions items={shown(group.questions)} awaitingLabel={content.awaitingLabel} />
            </div>
          ))}
        </Reveal>
      </>
    );
  }
  return (
    <>
      <Heading id={id} text={content} dark={dark} joined={joined} />
      <div className="mt-6 grid gap-8 lg:grid-cols-[16rem_1fr] lg:gap-12">
        <nav aria-label={content.navLabel || undefined} className="lg:sticky lg:top-24 lg:self-start">
          <ul className="flex flex-wrap gap-2 lg:flex-col lg:gap-1.5">
            {groups
              .filter((group) => group.title)
              .map((group) => (
                <li key={group.id}>
                  <a
                    href={`#faq-${group.id}`}
                    className={cn(
                      "group flex items-center gap-3 rounded-full border border-line bg-white px-3.5 py-2 text-sm font-semibold text-navy shadow-soft transition-colors duration-[var(--motion-base)] hover:border-gold/60 hover:bg-mist lg:rounded-xl lg:px-3 lg:py-2.5 lg:shadow-none",
                      !dark && "lg:border-transparent lg:bg-transparent",
                    )}
                  >
                    {group.icon && (
                      <span className="grid size-7 shrink-0 place-items-center rounded-lg bg-navy text-gold-light transition-transform duration-[var(--motion-base)] group-hover:scale-110 max-lg:hidden">
                        <Icon name={group.icon} className="size-4" />
                      </span>
                    )}
                    <span className="flex-1">{group.title}</span>
                    <span className="rounded-full bg-mist px-2 text-xs text-slate-text max-lg:hidden">{shown(group.questions).length}</span>
                  </a>
                </li>
              ))}
          </ul>
        </nav>
        <div className="space-y-10">
          {groups.map((group, index) => (
            <Reveal key={group.id} index={index}>
              <section id={`faq-${group.id}`} aria-labelledby={group.title ? `faq-${group.id}-heading` : undefined} className="scroll-mt-24">
                {group.title && (
                  <h3 id={`faq-${group.id}-heading`} className="flex items-center gap-3 text-2xl font-semibold">
                    {group.icon && (
                      <span className={cn("grid size-10 place-items-center rounded-xl bg-gold/15", dark ? "text-gold-light" : "text-gold-dark")}>
                        <Icon name={group.icon} className="size-5" />
                      </span>
                    )}
                    {group.title}
                  </h3>
                )}
                <Questions className="mt-4" items={shown(group.questions)} awaitingLabel={content.awaitingLabel} />
              </section>
            </Reveal>
          ))}
        </div>
      </div>
      <MoreLink link={content.moreLink} dark={dark} joined={joined} />
    </>
  );
}

/* --- related links --- */

type RelatedContent = {
  eyebrow: string;
  heading: string;
  links: (Entry & { label: string; href: string; description: string; icon: IconValue })[];
};

export function RelatedBody({ content, id, dark }: BodyProps<RelatedContent>) {
  return (
    <>
      {content.eyebrow && <Eyebrow className={cn("mb-2", dark ? "text-gold-light" : "text-slate-text")}>{content.eyebrow}</Eyebrow>}
      {content.heading && (
        <h2 id={id} className="font-display text-xl font-semibold">
          {content.heading}
        </h2>
      )}
      <ul className={cn("mt-3 grid gap-3 sm:grid-cols-3", onCards(dark))}>
        {shown(content.links).map((link, index) => (
          <li key={link.id}>
            <Reveal index={index} className="h-full">
              <div className="group relative h-full rounded-card border border-line bg-white p-4 shadow-soft transition-[transform,border-color] duration-[var(--motion-base)] hover:-translate-y-0.5 hover:border-gold/60 has-[a:focus-visible]:ring-2 has-[a:focus-visible]:ring-blue-bright">
                <SiteLink
                  link={link}
                  className="flex items-center justify-between gap-2 font-semibold text-navy after:absolute after:inset-0"
                >
                  <span className="inline-flex items-center gap-2">
                    {link.icon && <Icon name={link.icon} className="size-4 text-gold-dark" />}
                    {link.label}
                  </span>
                  <Icon name="arrow-right" className="size-4 shrink-0 text-blue-bright transition-transform group-hover:translate-x-1" />
                </SiteLink>
                {link.description && <p className="mt-1 text-sm text-slate-text">{link.description}</p>}
              </div>
            </Reveal>
          </li>
        ))}
      </ul>
    </>
  );
}

/* --- legal document --- */

type LegalContent = {
  badge: string;
  heading: string;
  intro: string;
  updatedLabel: string;
  versionLabel: string;
  version: string;
  navLabel: string;
  awaitingLabel: string;
  sections: (Entry & { heading: string; status: StatusValue; body: Block[] })[];
};

export function LegalBody({ content, id, anchor }: BodyProps<LegalContent>) {
  const prefix = anchor || id;
  const parts = shown(content.sections);
  return (
    <div className="rounded-panel border border-dashed border-gold/60 bg-white p-6 text-navy shadow-soft sm:p-8">
      {content.badge && (
        <p className="inline-flex items-center gap-1.5 rounded-full bg-gold/15 px-3 py-1 text-xs font-semibold tracking-[0.1em] text-gold-deep uppercase">
          <span aria-hidden="true" className="size-1.5 rounded-full bg-gold" />
          {content.badge}
        </p>
      )}
      {content.heading && (
        <h2 id={id} className="mt-3 text-2xl font-semibold sm:text-3xl">
          {content.heading}
        </h2>
      )}
      {content.intro && <p className="mt-2 text-slate-text">{content.intro}</p>}
      {content.updatedLabel && <p className="mt-2 text-xs text-slate-text">{content.updatedLabel}</p>}
      {content.version && (
        <p className="mt-2 text-xs text-slate-text">
          {content.versionLabel && `${content.versionLabel}: `}
          <span className="font-mono">{content.version}</span>
        </p>
      )}
      {parts.length > 0 && (
        <>
          <nav aria-label={content.navLabel || undefined} className="mt-5">
            <ul className="flex flex-wrap gap-2">
              {parts.map((part) => (
                <li key={part.id}>
                  <a
                    href={`#${prefix}-${part.id}`}
                    className="inline-block rounded-full border border-line bg-mist/60 px-3 py-1 text-xs font-semibold text-navy transition-colors hover:border-gold hover:bg-white"
                  >
                    {part.heading}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
          <div className="mt-6 divide-y divide-line border-t border-line">
            {parts.map((part) => (
              <section key={part.id} id={`${prefix}-${part.id}`} aria-labelledby={`${prefix}-${part.id}-h`} className="py-5">
                <h3 id={`${prefix}-${part.id}-h`} className="flex flex-wrap items-center gap-2 text-lg font-semibold">
                  {part.heading}
                  {part.status === "awaiting" && content.awaitingLabel && (
                    <span className="rounded-full border border-dashed border-gold px-2 py-0.5 font-sans text-[0.7rem] font-semibold tracking-[0.08em] text-gold-dark uppercase">
                      {content.awaitingLabel}
                    </span>
                  )}
                </h3>
                <Rich value={part.body} className="mt-1.5 text-slate-text" />
              </section>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

/* --- call to action --- */

export type CtaContent = {
  icon: IconValue;
  eyebrow: string;
  heading: string;
  text: string;
  links: (Entry & LinkValue)[];
  showPortal: boolean;
  portalText: string;
};

/** Full-width closing band: a section of its own. */
export function CtaBandSection({ content, id, anchor }: { content: CtaContent; id: string; anchor?: string }) {
  const [primary, ...others] = shown(content.links).filter(hasLink);
  return (
    <section
      id={anchor}
      data-tone="dark"
      aria-labelledby={id}
      className="hero-sheen section-y-compact relative isolate overflow-hidden bg-brand-gradient text-white"
    >
      <div aria-hidden="true" className="rule-gold absolute inset-x-0 top-0 h-px" />
      <div aria-hidden="true" className="absolute -top-32 right-[8%] -z-10 size-96 rounded-full bg-gold/25 blur-3xl" />
      <div aria-hidden="true" className="bg-grid-dark mask-fade absolute inset-0 -z-10" />
      <svg aria-hidden="true" viewBox="0 0 200 200" className="absolute -right-16 -bottom-40 -z-10 w-96 opacity-25" fill="none">
        <circle cx="100" cy="100" r="96" stroke="#E3C27A" strokeWidth="1" />
        <circle cx="100" cy="100" r="70" stroke="#E3C27A" strokeWidth="1" strokeDasharray="3 6" />
        <circle cx="100" cy="100" r="44" stroke="#FFFFFF" strokeOpacity="0.5" strokeWidth="1" />
      </svg>
      <Container>
        <Reveal>
          <div className={cn("grid items-center gap-8", content.showPortal && "lg:grid-cols-[1.1fr_0.9fr]")}>
            <div>
              {content.icon && (
                <span className="mb-4 grid size-12 place-items-center rounded-2xl bg-gold text-navy shadow-glow-gold">
                  <Icon name={content.icon} className="size-6" />
                </span>
              )}
              {content.eyebrow && <Eyebrow className="text-gold-light">{content.eyebrow}</Eyebrow>}
              <h2 id={id} className="mt-2.5 text-[1.75rem] leading-tight font-semibold sm:text-[2.125rem]">
                {content.heading}
              </h2>
              {content.text && <p className="mt-2.5 max-w-xl text-white/80 sm:text-lg">{content.text}</p>}
              {primary && (
                <div className="mt-5 flex flex-col gap-4 sm:flex-row sm:flex-wrap sm:items-center sm:gap-x-6">
                  <ButtonLink link={primary} className="w-fit" />
                  {others.length > 0 && (
                    <ul className="flex flex-wrap gap-x-5 gap-y-2">
                      {others.map((link) => (
                        <li key={link.id}>
                          <SiteLink
                            link={link}
                            className="group inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-white/90 transition-colors hover:text-gold-light"
                          >
                            <span className="link-underline">{link.label}</span>
                            <Icon name="arrow-right" className="size-3.5 text-gold-light transition-transform group-hover:translate-x-0.5" />
                          </SiteLink>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>
            {content.showPortal && (
              <div className="glass-dark rounded-card p-5 sm:p-6">
                {content.portalText && <p className="text-white/85">{content.portalText}</p>}
                <a
                  href={studentLogin.href}
                  rel="noopener noreferrer"
                  className={buttonClasses("primary", "md", cn("w-full sm:w-auto", content.portalText && "mt-4"))}
                >
                  <span className="relative inline-flex items-center gap-2">
                    {studentLogin.label}
                    <Icon name="external" className="size-4" />
                  </span>
                </a>
              </div>
            )}
          </div>
        </Reveal>
      </Container>
    </section>
  );
}

/** The same content as a centred card. */
export function CtaCardBody({ content, id }: BodyProps<CtaContent>) {
  const links = shown(content.links).filter(hasLink);
  return (
    <Reveal className="relative mx-auto max-w-3xl overflow-hidden rounded-panel border border-line bg-white p-8 text-center text-navy shadow-soft sm:p-10">
      <div aria-hidden="true" className="bg-grid-light mask-fade absolute inset-0" />
      {content.icon && (
        <span className="relative mx-auto grid size-14 place-items-center rounded-full bg-brand-gradient text-gold-light shadow-raised">
          <Icon name={content.icon} className="size-7" />
        </span>
      )}
      {content.eyebrow && <Eyebrow className="relative mt-4 justify-center text-slate-text">{content.eyebrow}</Eyebrow>}
      <h2 id={id} className="relative mt-5 text-2xl font-semibold sm:text-3xl">
        {content.heading}
      </h2>
      {content.text && <p className="relative mt-2 text-slate-text">{content.text}</p>}
      {links.length > 0 && (
        <div className="relative mt-6 flex flex-wrap justify-center gap-3">
          {links.map((link, index) => (
            <ButtonLink key={link.id} link={link} variant={index === 0 ? "secondary" : "ghost"} />
          ))}
        </div>
      )}
      {content.showPortal && (
        <p className="relative mt-6 border-t border-line pt-5 text-sm text-slate-text">
          {content.portalText} <TextLink link={{ ...studentLogin, newTab: false }} />
        </p>
      )}
    </Reveal>
  );
}

/* --- Student Login --- */

type PortalContent = { icon: IconValue; eyebrow: string; heading: string; text: string; buttonLabel: string };

export function PortalBody({ content, id }: BodyProps<PortalContent>) {
  return (
    <Reveal>
      <div className="glass-dark flex flex-col gap-6 rounded-panel p-6 sm:flex-row sm:items-center sm:justify-between sm:p-8">
        <div className="flex items-start gap-5">
          {content.icon && (
            <span className="grid size-14 shrink-0 place-items-center rounded-2xl bg-gold text-navy shadow-glow-gold">
              <Icon name={content.icon} className="size-7" />
            </span>
          )}
          <div>
            {content.eyebrow && <Eyebrow className="text-gold-light">{content.eyebrow}</Eyebrow>}
            <h2 id={id} className="mt-2 text-2xl font-semibold sm:text-3xl">
              {content.heading}
            </h2>
            {content.text && <p className="mt-2 max-w-xl text-white/80">{content.text}</p>}
          </div>
        </div>
        <ButtonLink link={{ label: content.buttonLabel, href: studentLogin.href, newTab: false }} className="shrink-0" />
      </div>
    </Reveal>
  );
}
