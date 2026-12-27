import Link from "next/link";

import { Icon } from "@/components/illustrations/Icons";
import { Reveal } from "@/components/motion/Reveal";
import { FaqList } from "@/components/site/FaqList";
import { SectionHeading } from "@/components/site/SectionHeading";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { home } from "@/content/home";

/** 10. FAQ Preview: a few factual questions + link to /faq. */
export function FaqPreviewSection() {
  const { faq } = home;

  return (
    <Section tone="light" spacing="compact" aria-labelledby="faq-heading">
      <Container className="grid gap-8 lg:grid-cols-[0.8fr_1.2fr] lg:gap-14">
        <SectionHeading id="faq-heading" eyebrow={faq.eyebrow} heading={faq.heading}>
          <Link
            href={faq.link.href}
            className="group mt-5 inline-flex items-center gap-1.5 text-sm font-semibold text-blue-bright"
          >
            {faq.link.label}
            <Icon name="arrow-right" className="size-4 transition-transform group-hover:translate-x-1" />
          </Link>
        </SectionHeading>
        <Reveal index={1}>
          <FaqList items={faq.items} />
        </Reveal>
      </Container>
    </Section>
  );
}
