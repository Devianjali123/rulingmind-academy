/**
 * /programmes - all visible wording (Batch 2B).
 *
 * Programme facts (names, classes) come from academics.ts. All seven
 * classes (6–12) are equally available and presented the same way.
 * No fees, schedules, batch sizes or admission process (not approved).
 * No enrol buttons.
 *
 * `draft: true` = newly proposed wording awaiting owner approval.
 */
import { home } from "@/content/home";
import type { CmsPage, CmsSection, IconName, Visibility } from "@/content/types";
import { site } from "@/lib/site";

type ProgrammesSections = {
  roadmap: CmsSection & { eyebrow: string; heading: string; intro: string; classLabel: string };
  included: CmsSection & {
    eyebrow: string;
    heading: string;
    items: readonly (Visibility & { icon: IconName; title: string; text: string })[];
  };
  details: CmsSection & { title: string; text: string };
};

export const programmesPage = {
  meta: {
    title: "Programmes",
    description:
      "RULINGMIND Academy programme bands: Foundation (Classes 6–8), Excel (Classes 9–10) and Aspire (Classes 11–12).",
  },
  breadcrumbs: [{ label: "Home", href: "/" }, { label: "Programmes" }],

  hero: {
    draft: true,
    eyebrow: "Programmes",
    title: "Academic programmes",
    intro: "Three programme bands cover every class from 6 to 12: Foundation, Excel and Aspire.",
    image: { illustration: "programmes", alt: "" },
    pattern: "diagonal",
    highlights: ["3 programmes", "7 classes", "Online"],
    links: [
      { label: "Choose a class", href: "#prog-roadmap-heading", order: 1, published: true },
      { label: "Send an enquiry", href: "/enquiry", order: 2, published: true },
    ],
  },

  sections: {
    roadmap: {
      order: 1,
      published: true,
      draft: true,
      eyebrow: "Programme bands",
      heading: "From Class 6 to Class 12",
      intro: "Each band covers a range of classes, and every class has its own page.",
      classLabel: "Class",
    },

    included: {
      order: 2,
      published: true,
      draft: true,
      eyebrow: "In every programme",
      heading: "Every class includes",
      items: [
        {
          icon: "laptop",
          title: "Online academic support",
          text: "Online academic support and coaching. RULINGMIND Academy is not a school.",
          order: 1,
          published: true,
        },
        {
          icon: "map-pin",
          title: "Andhra Pradesh and Telangana",
          text: "For students in Andhra Pradesh and Telangana.",
          order: 2,
          published: true,
        },
        {
          icon: "external",
          title: "Learning portal",
          text: "Students continue to the learning portal through Student Login.",
          order: 3,
          published: true,
        },
      ],
    },

    details: {
      order: 3,
      published: true,
      draft: true,
      title: "Programme details",
      text: "Fees, batches, schedules and admission details will be published here after approval.",
    },
  },

  cta: {
    draft: true,
    eyebrow: site.tagline,
    heading: "Ask about any class",
    text: "Learn more about the Academy. Online enquiries about any class from 6 to 12 will open after the privacy notice and consent arrangements are approved.",
    links: [
      { label: "Send an enquiry", href: "/enquiry", order: 1, published: true },
      { label: "Admissions", href: "/admissions", order: 2, published: true },
      { label: "About the Academy", href: "/about", order: 3, published: true },
      { label: "Teaching method", href: "/teaching-method", order: 4, published: true },
    ],
    portalText: home.cta.portalText,
  },
} as const satisfies CmsPage<ProgrammesSections>;
