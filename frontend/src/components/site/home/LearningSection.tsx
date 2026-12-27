import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { home } from "@/content/home";

/** 3. Learning at RULINGMIND Academy: one panel split into three visual blocks. */
export function LearningSection() {
  const { learning } = home;

  return (
    <Section tone="mist" spacing="compact" aria-labelledby="learning-heading">
      <Container>
        <SectionHeading id="learning-heading" eyebrow={learning.eyebrow} heading={learning.heading}>
          <p className="mt-4 text-lg text-slate-text">{learning.intro}</p>
        </SectionHeading>

        <Reveal index={1}>
          <ul className="mt-7 grid overflow-hidden rounded-panel border border-line bg-white shadow-soft md:grid-cols-3 md:divide-x md:divide-line">
            {learning.blocks.map((block, index) => (
              <li
                key={block.title}
                className="group relative border-line p-6 max-md:border-b max-md:last:border-b-0 sm:p-7"
              >
                <div
                  aria-hidden="true"
                  className="absolute inset-0 -z-0 bg-linear-to-b from-gold/[0.07] to-transparent opacity-0 transition-opacity duration-[var(--motion-smooth)] group-hover:opacity-100"
                />
                <div className="relative flex items-start gap-4 md:max-lg:flex-col md:max-lg:gap-3">
                  <span className="relative grid size-12 shrink-0 place-items-center rounded-full bg-navy text-gold-light ring-4 ring-gold/20 transition-transform duration-[var(--motion-smooth)] ease-[var(--ease-premium)] group-hover:scale-110">
                    <Icon name={block.icon} className="size-6" />
                  </span>
                  <div>
                    <p aria-hidden="true" className="text-xs font-semibold tracking-[0.16em] text-gold-dark">
                      0{index + 1}
                    </p>
                    <h3 className="mt-0.5 text-xl font-semibold">{block.title}</h3>
                    <p className="mt-2 text-[0.95rem] leading-relaxed text-slate-text">{block.text}</p>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </Reveal>
      </Container>
    </Section>
  );
}
