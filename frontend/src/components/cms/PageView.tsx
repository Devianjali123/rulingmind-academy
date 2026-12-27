import type { ComponentType, ReactNode } from "react";

import { BackgroundOrbs } from "@/components/decor/BackgroundOrbs";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { cn } from "@/lib/cn";
import { bandsOf, type Band, type HeroContent, type PageContent, type SectionValue } from "@/lib/cms/document";

import { BoardProfileBody, BoardsBody, SubjectsBody } from "./BoardsSubjects";
import { CardsBody } from "./Cards";
import { ClassOverviewBody, ClassSelectorBody, RoadmapBody } from "./Classes";
import { ContactDetailsBody, LocationBody } from "./Contact";
import { FactsBody } from "./Facts";
import { FormBody } from "./FormPreview";
import { Hero } from "./Hero";
import type { BodyProps } from "./parts";
import { StepsBody } from "./Steps";
import { TestimonialsBody } from "./Testimonials";
import { CtaBandSection, CtaCardBody, FaqBody, LegalBody, NoticeBody, PortalBody, RelatedBody, TextBody, type CtaContent } from "./Text";

/**
 * A whole page from its stored content. Each kind of section has the designs
 * of the current website; order, visibility, layout, background, spacing and
 * link names come from the stored page.
 */

type Body = ComponentType<BodyProps<never>>;
/** The server checked the content against the library, which these types mirror. */
const body = <C,>(component: ComponentType<BodyProps<C>>) => component as unknown as Body;

const bodies: Record<string, Body> = {
  card_grid: body(CardsBody),
  fact_list: body(FactsBody),
  text_block: body(TextBody),
  pending_notice: body(NoticeBody),
  steps: body(StepsBody),
  faq_list: body(FaqBody),
  programme_overview: body(RoadmapBody),
  class_selector: body(ClassSelectorBody),
  class_overview: body(ClassOverviewBody),
  board_cards: body(BoardsBody),
  subject_cards: body(SubjectsBody),
  board_profile: body(BoardProfileBody),
  related_links: body(RelatedBody),
  contact_details: body(ContactDetailsBody),
  location: body(LocationBody),
  form_section: body(FormBody),
  legal_document: body(LegalBody),
  student_portal: body(PortalBody),
  cta_band: body(CtaCardBody),
  testimonials: body(TestimonialsBody),
};

/** Designs with two columns beside each other. */
const columns: Record<string, string> = {
  "card_grid/badges": "grid items-center gap-8 lg:grid-cols-[1fr_auto] lg:gap-14",
  "fact_list/statement": "grid gap-10 lg:grid-cols-[1.15fr_0.85fr] lg:items-center lg:gap-16",
  "fact_list/panel": "grid items-center gap-10 lg:grid-cols-2 lg:gap-14",
  "steps/path": "grid items-center gap-10 lg:grid-cols-[1fr_1fr] lg:gap-14",
  "faq_list/preview": "grid gap-8 lg:grid-cols-[0.8fr_1.2fr] lg:gap-14",
  "class_overview/overview": "grid gap-5 lg:grid-cols-[0.9fr_1.1fr] lg:items-stretch lg:gap-7",
  "subject_cards/companion": "grid items-center gap-8 lg:grid-cols-[0.8fr_1.2fr] lg:gap-12",
  "board_profile/profile": "grid gap-8 lg:grid-cols-[1.35fr_0.65fr] lg:items-start lg:gap-10",
  "contact_details/channels": "grid gap-8 lg:grid-cols-[0.75fr_1.25fr] lg:gap-12",
  "location/artwork": "grid gap-5 lg:grid-cols-[0.8fr_1.2fr] lg:items-stretch lg:gap-8",
  "form_section/panel-right": "grid gap-8 lg:grid-cols-[1.35fr_0.65fr] lg:gap-10",
  "form_section/panel-left": "grid gap-8 lg:grid-cols-[0.75fr_1.25fr] lg:gap-12",
};

const grid = <div aria-hidden="true" className="bg-grid-light mask-fade pointer-events-none absolute inset-0 -z-10" />;
const navyGrid = (
  <>
    <BackgroundOrbs />
    <div aria-hidden="true" className="bg-grid-dark mask-fade pointer-events-none absolute inset-0 -z-10" />
  </>
);
const glow = (position: string) => (
  <div aria-hidden="true" className={cn("pointer-events-none absolute -z-10 rounded-full bg-gold/10 blur-3xl", position)} />
);

/** Decoration behind a design, on its usual light background or on navy. */
const backdrops: Record<string, ReactNode> = {
  "card_grid/value-cards": (
    <>
      <div
        aria-hidden="true"
        className="bg-grid-light mask-fade pointer-events-none absolute inset-x-0 top-0 -z-10 h-[28rem]"
      />
      {glow("-top-40 right-0 size-[26rem]")}
    </>
  ),
  "card_grid/icon-rows": (
    <div aria-hidden="true" className="bg-dots-light mask-fade pointer-events-none absolute inset-0 -z-10 opacity-60" />
  ),
  "fact_list/panel": glow("top-1/4 -right-40 size-[30rem]"),
  "fact_list/graph-paper": grid,
  "class_selector/text-link": (
    <>
      <div aria-hidden="true" className="bg-dots-light mask-fade pointer-events-none absolute inset-0 -z-10 opacity-70" />
      {glow("top-10 left-1/2 size-[26rem] -translate-x-1/2")}
    </>
  ),
  "class_selector/plain": grid,
  "contact_details/channels": grid,
  "form_section/panel-right": grid,
  "student_portal/band": <BackgroundOrbs />,
};

const keyOf = (section: SectionValue) => `${section.type}/${section.settings.layout}`;
const headingId = (section: SectionValue) => `${section.id}-heading`;

function nameFor(section: SectionValue) {
  const { heading, title } = section.content as { heading?: string; title?: string };
  return heading || title ? { "aria-labelledby": headingId(section) } : {};
}

function SectionBody({ section, page, dark, joined }: { section: SectionValue; page: PageContent; dark: boolean; joined: boolean }) {
  const Content = bodies[section.type];
  if (!Content) return null;
  return (
    <Content
      content={section.content as never}
      layout={section.settings.layout}
      id={headingId(section)}
      anchor={section.settings.anchor}
      page={page}
      dark={dark}
      joined={joined}
    />
  );
}

function BandView({ band, page }: { band: Band; page: PageContent }) {
  const [first, ...joined] = band.sections;
  const { settings } = first;
  const anchor = settings.anchor || undefined;
  if (first.type === "hero") {
    return (
      <div id={anchor}>
        <Hero content={first.content as HeroContent} layout={settings.layout} page={page} />
      </div>
    );
  }
  if (keyOf(first) === "cta_band/band") {
    return <CtaBandSection content={first.content as CtaContent} id={headingId(first)} anchor={anchor} />;
  }

  const dark = band.tone === "dark";
  const narrow = page.kind === "legal";
  const spacious = settings.spacing === "spacious";
  const layout = columns[keyOf(first)];
  const content = <SectionBody section={first} page={page} dark={dark} joined={false} />;
  return (
    <Section
      id={anchor}
      tone={band.tone}
      spacing={spacious ? "none" : settings.spacing === "normal" ? "default" : "compact"}
      className={cn(anchor && "scroll-mt-20", spacious && "py-16 lg:py-24")}
      {...nameFor(first)}
    >
      {dark && first.type !== "student_portal" ? navyGrid : backdrops[keyOf(first)]}
      {joined.length === 0 ? (
        <Container size={narrow ? "narrow" : "default"} className={layout}>
          {content}
        </Container>
      ) : (
        <Container size={narrow ? "narrow" : "default"}>
          <div className={layout}>{content}</div>
          {joined.map((section) => (
            <section
              key={section.id}
              id={section.settings.anchor || undefined}
              className={cn("scroll-mt-24", narrow ? "mt-6" : "mt-12", columns[keyOf(section)])}
              {...nameFor(section)}
            >
              <SectionBody section={section} page={page} dark={dark} joined />
            </section>
          ))}
        </Container>
      )}
    </Section>
  );
}

export function PageView({ page }: { page: PageContent }) {
  return bandsOf(page.content.sections).map((band) => <BandView key={band.sections[0].id} band={band} page={page} />);
}
