import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { home } from "@/content/home";

/** 2. About: approved statement + compact Explore / Achieve / Lead cards. */
export function AboutSection() {
  const { about } = home;

  return (
    <Section id="about" tone="light" spacing="compact" aria-labelledby="about-heading">
      <div
        aria-hidden="true"
        className="bg-grid-light mask-fade pointer-events-none absolute inset-x-0 top-0 -z-10 h-[28rem]"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-40 right-0 -z-10 size-[26rem] rounded-full bg-gold/10 blur-3xl"
      />
      <Container>
        <div className="grid gap-6 lg:grid-cols-[0.9fr_1.1fr] lg:items-end lg:gap-10">
          <SectionHeading id="about-heading" eyebrow={about.eyebrow} heading={about.heading} />
          <Reveal index={1}>
            <p className="border-l-2 border-gold pl-5 text-lg leading-relaxed text-slate-text">{about.statement}</p>
          </Reveal>
        </div>

        <ol className="mt-7 grid gap-4 sm:grid-cols-3 lg:gap-5">
          {about.pillars.map((pillar, index) => (
            <li key={pillar.title}>
              <Reveal index={index} className="h-full">
                <div className="group hover-lift h-full rounded-card">
                  <article className="relative h-full overflow-hidden rounded-card border border-line bg-white p-5 shadow-soft sm:p-6">
                    <span
                      aria-hidden="true"
                      className="absolute inset-x-0 top-0 h-1 origin-left scale-x-[0.18] bg-linear-to-r from-gold to-gold-light transition-transform duration-[var(--motion-smooth)] ease-[var(--ease-premium)] group-hover:scale-x-100"
                    />
                    <div className="flex items-center gap-4">
                      <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-brand-gradient text-gold-light shadow-raised transition-transform duration-[var(--motion-smooth)] ease-[var(--ease-premium)] group-hover:-rotate-6">
                        <Icon name={pillar.icon} className="size-6" />
                      </span>
                      <h3 className="text-xl font-semibold">{pillar.title}</h3>
                      <span aria-hidden="true" className="ml-auto font-display text-3xl font-semibold text-navy/[0.08]">
                        0{index + 1}
                      </span>
                    </div>
                    <p className="mt-3 text-[0.95rem] leading-relaxed text-slate-text">{pillar.text}</p>
                  </article>
                </div>
              </Reveal>
            </li>
          ))}
        </ol>
      </Container>
    </Section>
  );
}
