/**
 * /faculty - all visible wording (Batch 2C).
 *
 * NO faculty names, photographs, qualifications, experience or biographies
 * are published (not approved). Subject areas come from approved facts.
 * Profiles will be added through the future Admin CMS after approval.
 *
 * `draft: true` = newly proposed wording awaiting owner approval.
 */
import { home } from "@/content/home";
import type { CmsLink, CmsPage, CmsSection, IconName, Visibility } from "@/content/types";
import { site } from "@/lib/site";

type FacultySections = {
  subjects: CmsSection & {
    eyebrow: string;
    heading: string;
    intro: string;
    pendingLabel: string;
    areas: readonly (Visibility & {
      subject: "math" | "science";
      title: string;
      level: string;
      text: string;
      link: CmsLink;
    })[];
  };
  profiles: CmsSection & { title: string; text: string };
  values: CmsSection & {
    eyebrow: string;
    heading: string;
    text: string;
    items: readonly (Visibility & { title: string; icon: IconName })[];
    link: CmsLink;
  };
};

export const facultyPage = {
  meta: {
    title: "Faculty",
    description: "RULINGMIND Academy faculty. Official faculty profiles will be published after approval.",
  },
  breadcrumbs: [{ label: "Home", href: "/" }, { label: "Faculty" }],

  hero: {
    draft: true,
    eyebrow: "Faculty",
    title: "Our faculty",
    intro: "Official faculty profiles will be published on this page after approval.",
    image: { illustration: "faculty", alt: "" },
    pattern: "dots",
    highlights: ["Profiles awaiting approval", "Online academic support"],
    links: [{ label: "Teaching approach", href: "/teaching-method", order: 1, published: true }],
  },

  sections: {
    subjects: {
      order: 1,
      published: true,
      draft: true,
      eyebrow: "Subject areas",
      heading: "Faculty by subject",
      intro: "Faculty profiles will be organised by class and subject.",
      pendingLabel: "Profiles awaiting approval",
      areas: [
        {
          subject: "math",
          title: "Mathematics",
          level: "Class 10",
          text: "Faculty profiles for Class 10 Mathematics will appear here.",
          link: { label: "About Mathematics", href: "/subjects/mathematics" },
          order: 1,
          published: true,
        },
        {
          subject: "science",
          title: "Science",
          level: "Class 10",
          text: "Faculty profiles for Class 10 Science will appear here.",
          link: { label: "About Science", href: "/subjects/science" },
          order: 2,
          published: true,
        },
      ],
    },

    profiles: {
      order: 3,
      published: true,
      draft: true,
      title: "Official faculty profiles",
      text: "Names, qualifications, experience and profiles of the Academy's faculty will be published here after approval.",
    },

    values: {
      order: 2,
      published: true,
      draft: true,
      eyebrow: "Guided by our values",
      heading: site.tagline,
      text: "The Academy's teaching approach is guided by three values.",
      items: home.about.pillars.map((pillar, index) => ({
        title: pillar.title,
        icon: pillar.icon,
        order: index + 1,
        published: true,
      })),
      link: { label: "Teaching method", href: "/teaching-method" },
    },
  },

  cta: {
    draft: true,
    eyebrow: site.tagline,
    heading: "Explore the programmes",
    text: "See every class from 6 to 12, or learn about our teaching approach.",
    links: [
      { label: "Programmes", href: "/programmes", order: 1, published: true },
      { label: "Teaching method", href: "/teaching-method", order: 2, published: true },
      { label: "Contact", href: "/contact", order: 3, published: true },
    ],
    portalText: home.cta.portalText,
  },
} as const satisfies CmsPage<FacultySections>;
