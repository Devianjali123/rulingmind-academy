/**
 * /about - all visible wording (Batch 2B).
 *
 * Approved facts only: online academic support and coaching; not a school;
 * students in Andhra Pradesh and Telangana; Classes 6–12 in three
 * programmes (all equally available); values Explore,
 * Achieve, Lead; independence disclaimer. No history, team, faculty,
 * qualifications, results or achievements (not approved).
 *
 * `draft: true` = newly proposed wording awaiting owner approval.
 */
import { boardDisclaimer } from "@/content/academics";
import { home } from "@/content/home";
import type { CmsLink, CmsPage, CmsSection, IconName, Visibility } from "@/content/types";
import { site } from "@/lib/site";

type AboutSections = {
  identity: CmsSection & {
    eyebrow: string;
    heading: string;
    statement: string;
    facts: readonly (Visibility & { icon: IconName; label: string; value: string })[];
  };
  values: CmsSection & {
    eyebrow: string;
    heading: string;
    intro: string;
    items: readonly (Visibility & { title: string; icon: IconName; text: string })[];
  };
  offer: CmsSection & {
    eyebrow: string;
    heading: string;
    intro: string;
    cards: readonly (Visibility & { icon: IconName; title: string; text: string; link: CmsLink })[];
    note: string;
    noteLink: CmsLink;
  };
  independence: CmsSection & { eyebrow: string; heading: string; text: string };
  story: CmsSection & { title: string; text: string };
};

export const aboutPage = {
  meta: {
    title: "About",
    description:
      "RULINGMIND Academy provides online academic support and coaching for students in Andhra Pradesh and Telangana. We are not a school.",
  },
  breadcrumbs: [{ label: "Home", href: "/" }, { label: "About" }],

  hero: {
    draft: true,
    eyebrow: "About",
    title: "About RULINGMIND Academy",
    intro: "Online academic support and coaching for students in Andhra Pradesh and Telangana.",
    image: { illustration: "about", alt: "" },
    pattern: "rings",
    highlights: ["Online academic support", "Not a school", "Andhra Pradesh · Telangana"],
    links: [{ label: "Our programmes", href: "/programmes", order: 1, published: true }],
  },

  sections: {
    // Heading and statement approved (homepage About); fact labels are draft.
    identity: {
      order: 1,
      published: true,
      draft: true,
      eyebrow: "Who we are",
      heading: home.about.heading, // approved: "Academic support, online"
      statement: home.about.statement, // approved
      facts: [
        { icon: "laptop", label: "Format", value: "Online academic support and coaching", order: 1, published: true },
        { icon: "map-pin", label: "For", value: "Students in Andhra Pradesh and Telangana", order: 2, published: true },
        { icon: "steps", label: "Classes", value: "Classes 6 to 12", order: 3, published: true },
      ],
    },

    // Value texts approved (homepage About pillars); heading = approved tagline.
    values: {
      order: 2,
      published: true,
      draft: true,
      eyebrow: "Our values",
      heading: site.tagline,
      intro: "The Academy's name and tagline carry three values.",
      items: home.about.pillars.map((pillar, index) => ({ ...pillar, order: index + 1, published: true })),
    },

    offer: {
      order: 3,
      published: true,
      draft: true,
      eyebrow: "Programmes",
      heading: "What the Academy offers",
      intro: "Online academic support and coaching for every class from 6 to 12.",
      cards: [
        {
          icon: "compass",
          title: "Foundation",
          text: "Classes 6, 7 and 8.",
          link: { label: "Class 6", href: "/class-6" },
          order: 1,
          published: true,
        },
        {
          icon: "target",
          title: "Excel",
          text: "Classes 9 and 10.",
          link: { label: "Class 9", href: "/class-9" },
          order: 2,
          published: true,
        },
        {
          icon: "steps",
          title: "Aspire",
          text: "Classes 11 and 12.",
          link: { label: "Class 11", href: "/class-11" },
          order: 3,
          published: true,
        },
        {
          icon: "laptop",
          title: "Online",
          text: "For students in Andhra Pradesh and Telangana.",
          link: { label: "Teaching method", href: "/teaching-method" },
          order: 4,
          published: true,
        },
      ],
      note: "Every class from 6 to 12 has its own page.",
      noteLink: { label: "See all programmes", href: "/programmes" },
    },

    // Text approved (independence disclaimer); eyebrow and heading draft.
    independence: {
      order: 4,
      published: true,
      draft: true,
      eyebrow: "Independence",
      heading: "An independent academic support provider",
      text: boardDisclaimer,
    },

    story: {
      order: 5,
      published: true,
      draft: true,
      title: "Our story and team",
      text: "Information about the Academy's background and team will be published here after approval.",
    },
  },

  cta: {
    draft: true,
    eyebrow: site.tagline,
    heading: "Find the right starting point",
    text: "See the programmes, choose a class and learn how the Academy approaches learning.",
    links: [
      { label: "Programmes", href: "/programmes", order: 1, published: true },
      { label: "Send an enquiry", href: "/enquiry", order: 2, published: true },
      { label: "Teaching method", href: "/teaching-method", order: 3, published: true },
    ],
    portalText: home.cta.portalText,
  },
} as const satisfies CmsPage<AboutSections>;
