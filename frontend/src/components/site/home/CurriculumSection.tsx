import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { BoardCard } from "@/components/site/cards/BoardCard";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { boards, visible } from "@/content/academics";
import { home } from "@/content/home";

/** 5. Class 10 Curriculum Options: CBSE, Telangana SSC, AP SSC, each linking to its page. */
export function CurriculumSection() {
  const { curriculum } = home;

  return (
    <Section id="boards" tone="mist" spacing="compact" aria-labelledby="curriculum-heading">
      <Container>
        <SectionHeading id="curriculum-heading" eyebrow={curriculum.eyebrow} heading={curriculum.heading} />

        <ul className="mt-7 grid gap-4 sm:grid-cols-3 lg:gap-5">
          {visible(boards).map((board, index) => (
            <li key={board.id}>
              <Reveal index={index} className="h-full">
                <BoardCard
                  name={board.name}
                  motif={board.motif}
                  href={board.href}
                  scope={curriculum.scope}
                  linkLabel={`${curriculum.linkPrefix} ${board.name}`}
                />
              </Reveal>
            </li>
          ))}
        </ul>

        <Reveal index={3}>
          <p className="mt-6 flex max-w-3xl gap-3 text-sm leading-relaxed text-slate-text">
            <Icon name="document" className="size-5 shrink-0 text-gold-dark" />
            {curriculum.disclaimer}
          </p>
        </Reveal>
      </Container>
    </Section>
  );
}
