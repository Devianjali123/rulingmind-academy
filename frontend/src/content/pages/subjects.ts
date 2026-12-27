/**
 * /subjects/mathematics and /subjects/science - all visible wording (Batch 2B).
 *
 * Approved facts only: Class 10; available for CBSE, Telangana SSC and
 * AP SSC; online academic support. Board-specific syllabus coverage, topic
 * lists, timetables and fees are NOT published (not approved): a clearly
 * labelled placeholder stands in for them.
 *
 * `draft: true` = newly proposed wording awaiting owner approval.
 */
import type { SubjectId } from "@/content/academics";
import { home } from "@/content/home";
import type { CmsLink, CmsPage, CmsSection, IconName, Visibility } from "@/content/types";
import { site } from "@/lib/site";

type SubjectSections = {
  glance: CmsSection & {
    eyebrow: string;
    heading: string;
    facts: readonly (Visibility & { icon: IconName; label: string; value: string })[];
  };
  boards: CmsSection & {
    eyebrow: string;
    heading: string;
    intro: string;
    linkPrefix: string;
    disclaimerVisible: boolean;
  };
  syllabus: CmsSection & { title: string; text: string };
  related: CmsSection & {
    eyebrow: string;
    heading: string;
    /** Subject shown as the companion card. */
    subject: SubjectId;
    text: string;
    links: readonly (CmsLink & Visibility)[];
  };
};

const glanceFacts = (subject: string) =>
  [
    { icon: "book", label: "Class", value: "Class 10", order: 1, published: true },
    { icon: "landmark", label: "Boards", value: "CBSE, Telangana SSC, AP SSC", order: 2, published: true },
    { icon: "laptop", label: "Format", value: `Online academic support in ${subject}`, order: 3, published: true },
    { icon: "map-pin", label: "For", value: "Students in Andhra Pradesh and Telangana", order: 4, published: true },
  ] as const;

const cta = (other: { label: string; href: string }) =>
  ({
    draft: true,
    eyebrow: site.tagline,
    heading: "Choose your board",
    text: "Each board has its own Class 10 page.",
    links: [
      { label: "Class 10", href: "/class-10", order: 1, published: true },
      { ...other, order: 2, published: true },
      { label: "Programmes", href: "/programmes", order: 3, published: true },
    ],
    portalText: home.cta.portalText,
  }) as const;

export const subjectPages = {
  mathematics: {
    meta: {
      title: "Class 10 Mathematics",
      description:
        "Online academic support in Class 10 Mathematics for CBSE, Telangana SSC and AP SSC students in Andhra Pradesh and Telangana.",
    },
    breadcrumbs: [{ label: "Home", href: "/" }, { label: "Class 10", href: "/class-10" }, { label: "Mathematics" }],
    hero: {
      draft: true,
      eyebrow: "Class 10 subject",
      title: "Mathematics",
      intro: "Online academic support in Class 10 Mathematics for CBSE, Telangana SSC and AP SSC students.",
      image: { illustration: "mathematics", alt: "" },
      pattern: "grid",
      highlights: ["Class 10", "CBSE · Telangana SSC · AP SSC"],
      links: [{ label: "Choose your board", href: "#boards", order: 1, published: true }],
    },
    sections: {
      glance: {
        order: 1,
        published: true,
        draft: true,
        eyebrow: "At a glance",
        heading: "Class 10 Mathematics",
        facts: glanceFacts("Mathematics"),
      },
      boards: {
        order: 2,
        published: true,
        draft: true,
        eyebrow: "By board",
        heading: "Mathematics for your board",
        intro: "Choose your board to see its Class 10 page.",
        linkPrefix: "View",
        disclaimerVisible: true,
      },
      syllabus: {
        order: 3,
        published: true,
        draft: true,
        title: "Mathematics syllabus coverage",
        text: "Board-specific syllabus coverage for Class 10 Mathematics will be published here after approval.",
      },
      related: {
        order: 4,
        published: true,
        draft: true,
        eyebrow: "Also for Class 10",
        heading: "Class 10 Science",
        subject: "science",
        text: "Science is also available for all three boards.",
        links: [{ label: "View Science", href: "/subjects/science", order: 1, published: true }],
      },
    },
    cta: cta({ label: "Science", href: "/subjects/science" }),
  },

  science: {
    meta: {
      title: "Class 10 Science",
      description:
        "Online academic support in Class 10 Science for CBSE, Telangana SSC and AP SSC students in Andhra Pradesh and Telangana.",
    },
    breadcrumbs: [{ label: "Home", href: "/" }, { label: "Class 10", href: "/class-10" }, { label: "Science" }],
    hero: {
      draft: true,
      eyebrow: "Class 10 subject",
      title: "Science",
      intro: "Online academic support in Class 10 Science for CBSE, Telangana SSC and AP SSC students.",
      image: { illustration: "science", alt: "" },
      pattern: "dots",
      highlights: ["Class 10", "CBSE · Telangana SSC · AP SSC"],
      links: [{ label: "Choose your board", href: "#boards", order: 1, published: true }],
    },
    sections: {
      glance: {
        order: 1,
        published: true,
        draft: true,
        eyebrow: "At a glance",
        heading: "Class 10 Science",
        facts: glanceFacts("Science"),
      },
      boards: {
        order: 2,
        published: true,
        draft: true,
        eyebrow: "By board",
        heading: "Science for your board",
        intro: "Choose your board to see its Class 10 page.",
        linkPrefix: "View",
        disclaimerVisible: true,
      },
      syllabus: {
        order: 3,
        published: true,
        draft: true,
        title: "Science syllabus coverage",
        text: "Board-specific syllabus coverage for Class 10 Science will be published here after approval.",
      },
      related: {
        order: 4,
        published: true,
        draft: true,
        eyebrow: "Also for Class 10",
        heading: "Class 10 Mathematics",
        subject: "mathematics",
        text: "Mathematics is also available for all three boards.",
        links: [{ label: "View Mathematics", href: "/subjects/mathematics", order: 1, published: true }],
      },
    },
    cta: cta({ label: "Mathematics", href: "/subjects/mathematics" }),
  },
} as const satisfies Record<SubjectId, CmsPage<SubjectSections>>;
