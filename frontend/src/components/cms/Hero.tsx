import { BackgroundOrbs } from "@/components/decor/BackgroundOrbs";
import { FloatingSymbols } from "@/components/decor/FloatingSymbols";
import { BoardMotif } from "@/components/illustrations/BoardMotif";
import { ClassNumberArtwork } from "@/components/illustrations/ClassNumberArtwork";
import { HeroArtwork } from "@/components/illustrations/HeroArtwork";
import { Icon } from "@/components/illustrations/Icons";
import { boardStyles } from "@/components/site/cards/BoardCard";
import { PageHero } from "@/components/site/PageHero";
import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { Section } from "@/components/ui/Section";
import { studentLogin } from "@/content/navigation";
import { cn } from "@/lib/cn";
import { hasImage, hasLink, shown, type HeroContent, type LinkValue, type PageContent } from "@/lib/cms/document";
import { site } from "@/lib/site";
import { stagger } from "@/lib/stagger";

import { BannerPicture, ButtonLink, motifOf, nameOf, SiteLink, TextLink } from "./parts";

type HeroProps = { content: HeroContent; layout: string; page: PageContent };

const portal: LinkValue = { ...studentLogin, newTab: false };

/** The page banner. Every design is navy. */
export function Hero(props: HeroProps) {
  return props.layout === "home" ? <HomeHero {...props} /> : <InnerHero {...props} />;
}

function InnerHero({ content, layout, page }: HeroProps) {
  const links = shown(content.links).filter(hasLink);
  const [primary, ...others] = links;
  return (
    <PageHero
      breadcrumbs={page.content.breadcrumbs.length ? shown(page.content.breadcrumbs).map(({ label, href }) => ({ label, href: href || undefined })) : undefined}
      eyebrow={content.eyebrow}
      title={content.title}
      intro={content.intro}
      pattern={content.pattern}
      highlights={shown(content.highlights).map((item) => item.text)}
      visual={heroVisual({ content, layout, page })}
    >
      {(primary || content.showPortalButton) && (
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
          {primary && <ButtonLink link={primary} />}
          {[...others, ...(content.showPortalButton ? [{ ...portal, id: "portal" }] : [])].map((link) => (
            <TextLink key={link.id} link={link} dark className="min-h-11" />
          ))}
        </div>
      )}
    </PageHero>
  );
}

function heroVisual({ content, layout, page }: HeroProps) {
  const { shared } = page;
  if (layout === "class" && page.classLevel !== null) {
    const programme = shared.classes[String(page.classLevel)]?.programme ?? null;
    const band = Object.keys(shared.classes)
      .filter((number) => programme !== null && shared.classes[number].programme === programme)
      .map(Number)
      .sort((a, b) => a - b);
    return (
      <ClassNumberArtwork
        classNumber={page.classLevel}
        bandClasses={band.length ? band : [page.classLevel]}
        bandName={programme ? nameOf(shared.programmes, programme) : ""}
        className="hero-visual mx-auto rounded-[22px] shadow-floating"
      />
    );
  }
  if (layout === "board") {
    const motif = motifOf(page.board);
    const style = boardStyles[motif];
    return (
      <div aria-hidden="true" data-placeholder="true" className="relative mx-auto w-full max-w-sm">
        <div className="absolute -inset-4 -z-10 rounded-[2.25rem] bg-gold/20 blur-2xl" />
        <div className="relative overflow-hidden rounded-panel bg-white p-6 shadow-floating">
          <span className={cn("absolute inset-x-0 top-0 h-1.5 bg-linear-to-r", style.accent)} />
          <div className="bg-grid-light absolute inset-0" />
          <BoardMotif motif={motif} className="relative mx-auto w-full max-w-[15rem]" />
          <div className="relative mt-2 flex items-center gap-3">
            <span className={cn("grid size-11 place-items-center rounded-xl bg-linear-to-br shadow-raised", style.accent, style.iconText)}>
              <Icon name={content.icon || style.icon} className="size-6" />
            </span>
            <div className="leading-tight">
              <p className="font-display text-xl font-semibold text-navy">
                {page.board ? nameOf(shared.boards, page.board) : content.title}
              </p>
              {content.artworkLabel && <p className="text-sm text-slate-text">{content.artworkLabel}</p>}
            </div>
            {content.accent && (
              <span className="ml-auto rounded-full bg-gold px-3 py-1 font-display text-lg font-bold text-navy shadow-raised">
                {content.accent}
              </span>
            )}
          </div>
        </div>
      </div>
    );
  }
  if (hasImage(content.image)) return <BannerPicture image={content.image} />;
  if (!content.icon) return null;
  return (
    <div aria-hidden="true" className="mx-auto hidden w-36 lg:block">
      <div className="glass-dark float-symbol grid aspect-[3/4] place-items-center rounded-panel text-gold-light shadow-floating">
        <Icon name={content.icon} className="size-20" />
      </div>
    </div>
  );
}

function HomeHero({ content, page }: HeroProps) {
  const words = content.title.split(" ");
  const links = shown(content.links).filter(hasLink);
  const highlights = shown(content.highlights);
  const classes = Object.keys(page.shared.classes)
    .map(Number)
    .sort((a, b) => a - b);
  return (
    <Section tone="dark" spacing="none" aria-labelledby="page-heading" className="hero-sheen py-8 sm:py-10 lg:py-12">
      <BackgroundOrbs drift />
      <div aria-hidden="true" className="bg-grid-dark mask-fade pointer-events-none absolute inset-0 -z-10" />
      <FloatingSymbols />
      <Container className="grid items-center gap-10 lg:grid-cols-[1.15fr_0.85fr] lg:gap-12">
        <div>
          {content.eyebrow && (
            <div className="animate-entrance" style={stagger(0)}>
              <Eyebrow className="text-gold-light">{content.eyebrow}</Eyebrow>
            </div>
          )}
          <h1
            id="page-heading"
            className="mt-4 text-[2.375rem] leading-[1.08] font-semibold sm:mt-5 sm:text-5xl lg:text-[3.25rem]"
          >
            <span className="sr-only">{site.name}: </span>
            {words.map((word, index) => (
              <span key={index} className="animate-entrance mr-[0.25em] inline-block last:mr-0" style={stagger(index + 1)}>
                {index === words.length - 1 ? <span className="text-gold-gradient">{word}</span> : word}
              </span>
            ))}
          </h1>
          {content.intro && (
            <p
              className="animate-entrance mt-4 max-w-xl text-[1.0625rem] leading-relaxed text-white/85 sm:mt-5 sm:text-lg"
              style={stagger(4)}
            >
              {content.intro}
            </p>
          )}
          {(links.length > 0 || content.showPortalButton) && (
            <div className="animate-entrance mt-6 flex flex-col gap-3 sm:mt-8 sm:flex-row sm:flex-wrap" style={stagger(5)}>
              {links.map((link, index) => (
                <ButtonLink key={link.id} link={link} variant={index === 0 ? "primary" : "outline-light"} size="lg" />
              ))}
              {content.showPortalButton && <ButtonLink link={portal} variant={links.length ? "outline-light" : "primary"} size="lg" />}
            </div>
          )}
          {highlights.length > 0 && (
            <ul className="mt-5 flex flex-wrap gap-2">
              {highlights.map((item) => (
                <li
                  key={item.id}
                  className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/[0.06] px-3 py-1 text-[0.8125rem] font-medium text-white/90"
                >
                  <Icon name="check" className="size-3.5 text-gold-light" />
                  {item.text}
                </li>
              ))}
            </ul>
          )}
          {content.classStripLabel && classes.length > 0 && (
            <nav aria-labelledby="hero-classes-label" className="animate-entrance mt-6 sm:mt-7" style={stagger(6)}>
              <p id="hero-classes-label" className="text-xs font-semibold tracking-[0.16em] text-white/60 uppercase">
                {content.classStripLabel}
              </p>
              <ul className="mt-2.5 flex flex-wrap gap-2">
                {classes.map((number) => (
                  <li key={number}>
                    <SiteLink
                      link={{ href: `/class-${number}` }}
                      className="class-chip flex size-11 items-center justify-center rounded-full border border-white/25 bg-white/[0.06] text-sm font-semibold text-white"
                    >
                      <span className="sr-only">Class </span>
                      {number}
                    </SiteLink>
                  </li>
                ))}
              </ul>
            </nav>
          )}
        </div>
        <div
          className="animate-entrance relative mx-auto w-full max-w-sm max-sm:hidden lg:mr-0 lg:max-w-[27rem]"
          style={stagger(3)}
        >
          <div aria-hidden="true" className="absolute -inset-4 -z-10 rounded-[2.25rem] bg-gold/20 blur-2xl" />
          {hasImage(content.image) ? (
            <BannerPicture image={content.image} />
          ) : (
            <HeroArtwork className="shadow-floating" />
          )}
        </div>
      </Container>
    </Section>
  );
}
