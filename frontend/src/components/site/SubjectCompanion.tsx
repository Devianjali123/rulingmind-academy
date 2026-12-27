import { Reveal } from "@/components/motion/Reveal";
import { SubjectCard } from "@/components/site/cards/SubjectCard";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { boards, subjects, visible, type SubjectId } from "@/content/academics";
import type { CmsLink, Visibility } from "@/content/types";

/** "Also for Class 10": the other Class 10 subject as a compact card. */
export function SubjectCompanion({
  id,
  eyebrow,
  heading,
  text,
  subject,
  links,
  tone = "mist",
}: {
  id: string;
  eyebrow: string;
  heading: string;
  text: string;
  subject: SubjectId;
  links: readonly (CmsLink & Visibility)[];
  tone?: "light" | "mist";
}) {
  const other = subjects.find((item) => item.id === subject);
  const link = visible(links)[0];
  if (!other || !other.published || !link) return null;

  return (
    <Section tone={tone} spacing="compact" aria-labelledby={id}>
      <Container className="grid items-center gap-8 lg:grid-cols-[0.8fr_1.2fr] lg:gap-12">
        <SectionHeading id={id} eyebrow={eyebrow} heading={heading}>
          <p className="mt-3 text-lg text-slate-text">{text}</p>
        </SectionHeading>
        <Reveal index={1}>
          <SubjectCard
            name={other.name}
            symbol={other.symbol}
            level={other.level}
            href={link.href}
            linkLabel={link.label}
            tags={visible(boards).map((board) => board.name)}
          />
        </Reveal>
      </Container>
    </Section>
  );
}
