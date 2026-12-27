import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { home } from "@/content/home";

/** For parents: approved paragraph + an "at a glance" panel of approved facts only. */
export function ParentsSection() {
  const { parents } = home;

  return (
    <Section tone="mist" spacing="compact" aria-labelledby="parents-heading">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute top-1/4 -right-40 -z-10 size-[30rem] rounded-full bg-gold/10 blur-3xl"
      />
      <Container className="grid items-center gap-10 lg:grid-cols-2 lg:gap-14">
        <SectionHeading id="parents-heading" eyebrow={parents.eyebrow} heading={parents.heading}>
          <p className="mt-4 text-lg leading-relaxed text-slate-text">{parents.paragraph}</p>
          <div className="mt-6 flex items-center gap-3 text-navy">
            <span
              aria-hidden="true"
              className="grid size-12 place-items-center rounded-2xl bg-white text-gold-dark shadow-soft"
            >
              <Icon name="users" className="size-6" />
            </span>
            <span
              aria-hidden="true"
              className="grid size-12 place-items-center rounded-2xl bg-white text-gold-dark shadow-soft"
            >
              <Icon name="laptop" className="size-6" />
            </span>
            <span
              aria-hidden="true"
              className="grid size-12 place-items-center rounded-2xl bg-white text-gold-dark shadow-soft"
            >
              <Icon name="map-pin" className="size-6" />
            </span>
          </div>
        </SectionHeading>

        <Reveal index={1}>
          <div
            data-tone="dark"
            className="relative isolate overflow-hidden rounded-card bg-brand-gradient p-6 text-white shadow-floating sm:p-7"
          >
            <div
              aria-hidden="true"
              className="absolute -top-20 -right-20 -z-10 size-64 rounded-full bg-gold/25 blur-3xl"
            />
            <div aria-hidden="true" className="rule-gold absolute inset-x-10 top-0 h-px" />
            <h3 className="font-sans text-xs font-semibold tracking-[0.18em] text-gold-light uppercase">
              {parents.factsHeading}
            </h3>
            <dl className="mt-4 divide-y divide-white/10">
              {parents.facts.map((fact) => (
                // Only <dt> and <dd> inside each group (valid list markup, WCAG 1.3.1); the decorative tick sits
                // inside the term, placed where the former first column was (same look).
                <div key={fact.label} className="py-3 pl-10 first:pt-0 last:pb-0">
                  <dt className="relative text-xs font-semibold tracking-[0.14em] text-white/65 uppercase">
                    <span
                      aria-hidden="true"
                      className="absolute top-0.5 -left-10 grid size-7 place-items-center rounded-full bg-gold/20 text-gold-light"
                    >
                      <Icon name="check" className="size-4" />
                    </span>
                    {fact.label}
                  </dt>
                  <dd className="mt-1 text-base font-medium text-white">{fact.value}</dd>
                </div>
              ))}
            </dl>
          </div>
        </Reveal>
      </Container>
    </Section>
  );
}
