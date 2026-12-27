import Link from "next/link";

import { BackgroundOrbs } from "@/components/decor/BackgroundOrbs";
import { FloatingSymbols } from "@/components/decor/FloatingSymbols";
import { HeroArtwork } from "@/components/illustrations/HeroArtwork";
import { Icon } from "@/components/illustrations/Icons";
import { buttonClasses } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";
import { Section } from "@/components/ui/Section";
import { allClassLevels } from "@/content/academics";
import { home } from "@/content/home";
import { studentLogin } from "@/content/navigation";
import { site } from "@/lib/site";
import { stagger } from "@/lib/stagger";

/**
 * Compact homepage hero. Headline is server-rendered text with a short CSS
 * entrance (no JavaScript), so it never delays first paint or hides content.
 */
export function HeroSection() {
  const { hero } = home;
  const words = hero.title.split(" "); // "Explore." "Achieve." "Lead."

  return (
    <Section tone="dark" spacing="none" aria-labelledby="hero-heading" className="hero-sheen py-8 sm:py-10 lg:py-12">
      <BackgroundOrbs drift />
      <div aria-hidden="true" className="bg-grid-dark mask-fade pointer-events-none absolute inset-0 -z-10" />
      <FloatingSymbols />

      <Container className="grid items-center gap-10 lg:grid-cols-[1.15fr_0.85fr] lg:gap-12">
        <div>
          <div className="animate-entrance" style={stagger(0)}>
            <Eyebrow className="text-gold-light">{hero.eyebrow}</Eyebrow>
          </div>

          <h1
            id="hero-heading"
            className="mt-4 text-[2.375rem] leading-[1.08] font-semibold sm:mt-5 sm:text-5xl lg:text-[3.25rem]"
          >
            <span className="sr-only">{site.name}: </span>
            {words.map((word, index) => (
              <span
                key={word}
                className="animate-entrance mr-[0.25em] inline-block last:mr-0"
                style={stagger(index + 1)}
              >
                {index === words.length - 1 ? <span className="text-gold-gradient">{word}</span> : word}
              </span>
            ))}
          </h1>

          <p
            className="animate-entrance mt-4 max-w-xl text-[1.0625rem] leading-relaxed text-white/85 sm:mt-5 sm:text-lg"
            style={stagger(4)}
          >
            {hero.subtext}
          </p>

          <div className="animate-entrance mt-6 flex flex-col gap-3 sm:mt-8 sm:flex-row" style={stagger(5)}>
            <a href={hero.primaryCta.href} className={buttonClasses("primary", "lg")}>
              <span className="relative inline-flex items-center gap-2">
                {hero.primaryCta.label}
                <Icon
                  name="arrow-right"
                  className="size-5 transition-transform duration-[var(--motion-base)] group-hover:translate-x-1"
                />
              </span>
            </a>
            <a href={studentLogin.href} rel="noopener noreferrer" className={buttonClasses("outline-light", "lg")}>
              <span className="relative inline-flex items-center gap-2">
                {studentLogin.label}
                <Icon name="external" className="size-4" />
              </span>
            </a>
          </div>

          <nav aria-labelledby="hero-classes-label" className="animate-entrance mt-6 sm:mt-7" style={stagger(6)}>
            <p id="hero-classes-label" className="text-xs font-semibold tracking-[0.16em] text-white/60 uppercase">
              {hero.classStrip.label}
            </p>
            <ul className="mt-2.5 flex flex-wrap gap-2">
              {allClassLevels.map((level) => (
                <li key={level.number}>
                  <Link
                    href={level.href}
                    className="class-chip flex size-11 items-center justify-center rounded-full border border-white/25 bg-white/[0.06] text-sm font-semibold text-white"
                  >
                    <span className="sr-only">Class </span>
                    {level.number}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        </div>

        <div
          className="animate-entrance relative mx-auto w-full max-w-sm max-sm:hidden lg:mr-0 lg:max-w-[27rem]"
          style={stagger(3)}
        >
          <div aria-hidden="true" className="absolute -inset-4 -z-10 rounded-[2.25rem] bg-gold/20 blur-2xl" />
          <HeroArtwork className="shadow-floating" />
        </div>
      </Container>
    </Section>
  );
}
