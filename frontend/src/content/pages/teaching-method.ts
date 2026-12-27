/**
 * /teaching-method - all visible wording (Batch 2B).
 *
 * The teaching method itself is NOT approved yet. This page only states
 * approved facts: the three values (Explore, Achieve, Lead), online
 * delivery, Student Login to the learning portal, and Classes 6–12 (all equally
 * available). Lesson formats, class sizes, schedules, assessments and outcomes
 * are not described; a clearly labelled placeholder stands in for them.
 *
 * `draft: true` = newly proposed wording awaiting owner approval.
 */
import { home } from "@/content/home";
import { studentLogin } from "@/content/navigation";
import type { CmsLink, CmsPage, CmsSection, IconName, Visibility } from "@/content/types";
import { site } from "@/lib/site";

type TeachingSections = {
  values: CmsSection & {
    eyebrow: string;
    heading: string;
    intro: string;
    stageLabel: string;
    items: readonly (Visibility & { title: string; icon: IconName; text: string })[];
  };
  delivery: CmsSection & {
    eyebrow: string;
    heading: string;
    items: readonly (Visibility & { icon: IconName; title: string; text: string; link: CmsLink })[];
  };
  details: CmsSection & { title: string; text: string };
};

export const teachingMethodPage = {
  meta: {
    title: "Teaching Method",
    description:
      "The RULINGMIND Academy teaching approach is guided by three values: Explore, Achieve and Lead. Online academic support for Classes 6 to 12.",
  },
  breadcrumbs: [{ label: "Home", href: "/" }, { label: "Teaching Method" }],

  hero: {
    draft: true,
    eyebrow: "Teaching method",
    title: "Our teaching approach",
    intro: "Guided by the Academy's three values: Explore, Achieve and Lead.",
    image: { illustration: "teaching", alt: "" },
    pattern: "waves",
    highlights: ["Explore", "Achieve", "Lead"],
    links: [{ label: "See the programmes", href: "/programmes", order: 1, published: true }],
  },

  sections: {
    // Value texts approved (homepage About pillars).
    values: {
      order: 1,
      published: true,
      draft: true,
      eyebrow: "Three values",
      heading: site.tagline,
      intro: "Each value describes a stage of learning.",
      stageLabel: "Stage",
      items: home.about.pillars.map((pillar, index) => ({ ...pillar, order: index + 1, published: true })),
    },

    delivery: {
      order: 2,
      published: true,
      draft: true,
      eyebrow: "How it is offered",
      heading: "Online academic support",
      items: [
        {
          icon: "laptop",
          title: "Online",
          text: "Academic support and coaching take place online.",
          link: { label: "About the Academy", href: "/about" },
          order: 1,
          published: true,
        },
        {
          icon: "external",
          title: "Learning portal",
          text: "Student Login opens the RULINGMIND Academy learning portal at learn.rulingmind.com.",
          link: { label: studentLogin.label, href: studentLogin.href, external: true },
          order: 2,
          published: true,
        },
        {
          icon: "book",
          title: "Classes 6 to 12",
          text: "Every class from 6 to 12, in three programmes: Foundation, Excel and Aspire.",
          link: { label: "Programmes", href: "/programmes" },
          order: 3,
          published: true,
        },
      ],
    },

    details: {
      order: 3,
      published: true,
      draft: true,
      title: "Teaching method details",
      text: "Detailed information about our teaching method will be published here after approval.",
    },
  },

  cta: {
    draft: true,
    eyebrow: site.tagline,
    heading: "Find the right class",
    text: "Choose a class from 6 to 12, or send an enquiry.",
    links: [
      { label: "Programmes", href: "/programmes", order: 1, published: true },
      { label: "Send an enquiry", href: "/enquiry", order: 2, published: true },
      { label: "FAQ", href: "/faq", order: 3, published: true },
    ],
    portalText: home.cta.portalText,
  },
} as const satisfies CmsPage<TeachingSections>;
