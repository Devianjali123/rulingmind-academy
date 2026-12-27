import { Reveal } from "@/components/motion/Reveal";
import { SubjectCard } from "@/components/site/cards/SubjectCard";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { subjects, visible } from "@/content/academics";
import { home } from "@/content/home";

/** 6. Subjects We Focus On: compact Mathematics and Science cards linking to subject pages. */
export function SubjectsSection() {
  const { subjects: section } = home;

  return (
    <Section id="subjects" tone="light" spacing="compact" aria-labelledby="subjects-heading">
      <Container>
        <SectionHeading id="subjects-heading" eyebrow={section.eyebrow} heading={section.heading} />

        <ul className="mt-7 grid gap-4 md:grid-cols-2 lg:gap-5">
          {visible(subjects).map((subject, index) => (
            <li key={subject.id}>
              <Reveal index={index} className="h-full">
                <SubjectCard
                  name={subject.name}
                  symbol={subject.symbol}
                  level={subject.level}
                  href={subject.href}
                  linkLabel={`${section.linkPrefix} ${subject.name}`}
                  tags={section.boards}
                  tagsLabel={section.boardsLabel}
                />
              </Reveal>
            </li>
          ))}
        </ul>
      </Container>
    </Section>
  );
}
