import { CmsOr, metadataFor } from "@/components/cms/CmsRoute";
import type { Metadata } from "next";
import type { ComponentType } from "react";

import { AboutSection } from "@/components/site/home/AboutSection";
import { ApproachSection } from "@/components/site/home/ApproachSection";
import { CurriculumSection } from "@/components/site/home/CurriculumSection";
import { FaqPreviewSection } from "@/components/site/home/FaqPreviewSection";
import { FinalCtaSection } from "@/components/site/home/FinalCtaSection";
import { GettingStartedSection } from "@/components/site/home/GettingStartedSection";
import { HeroSection } from "@/components/site/home/HeroSection";
import { LearningSection } from "@/components/site/home/LearningSection";
import { ParentsSection } from "@/components/site/home/ParentsSection";
import { ProgrammesSection } from "@/components/site/home/ProgrammesSection";
import { SubjectsSection } from "@/components/site/home/SubjectsSection";
import { home, type HomeSectionId } from "@/content/home";

// Still noindex: inherited from the root layout until launch is approved.
const ownMetadata: Metadata = {
  title: { absolute: home.meta.title },
  description: home.meta.description,
};

const sectionComponents: Record<HomeSectionId, ComponentType> = {
  about: AboutSection,
  learning: LearningSection,
  programmes: ProgrammesSection,
  curriculum: CurriculumSection,
  subjects: SubjectsSection,
  approach: ApproachSection,
  "getting-started": GettingStartedSection,
  parents: ParentsSection,
  faq: FaqPreviewSection,
  cta: FinalCtaSection,
};

/**
 * Homepage (11 sections: hero + 10 ordered sections). Static: no forms,
 * cookies, analytics, tracking or third-party embeds. Wording comes from
 * src/content/home.ts; sections are shown in `order` when `published`
 * (the future Admin CMS will control both).
 */
function OwnHomePage() {
  const sections = [...home.sections].filter((section) => section.published).sort((a, b) => a.order - b.order);

  return (
    <>
      <HeroSection />
      {sections.map(({ id }) => {
        const SectionComponent = sectionComponents[id];
        return <SectionComponent key={id} />;
      })}
    </>
  );
}

/* Phase 2D: with the CMS master switch on, the published CMS page at this address;
   otherwise this page and its metadata, unchanged. */
export const generateMetadata = metadataFor("/", ownMetadata);

export default function HomePage() {
  return (
    <CmsOr path="/">
      <OwnHomePage />
    </CmsOr>
  );
}
