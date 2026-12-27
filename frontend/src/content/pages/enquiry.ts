/**
 * /enquiry - all visible wording (Batch 2D). ALL DRAFT.
 *
 * The form itself (fields, options, messages) is in content/forms.ts.
 * Live submissions stay disabled until the privacy notice is approved
 * (backend setting ACADEMY_FORMS_ENABLED, off by default).
 */
import { home } from "@/content/home";
import type { CmsPage, CmsSection, IconName, Visibility } from "@/content/types";
import { site } from "@/lib/site";

type EnquirySections = {
  form: CmsSection & {
    eyebrow: string;
    heading: string;
    asideHeading: string;
    points: readonly (Visibility & { icon: IconName; title: string; text: string })[];
    privacyLink: { label: string; href: string };
  };
};

export const enquiryPage = {
  meta: {
    title: "Enquiry",
    description: "Send an enquiry to RULINGMIND Academy about any class from 6 to 12.",
  },
  breadcrumbs: [{ label: "Home", href: "/" }, { label: "Admissions", href: "/admissions" }, { label: "Enquiry" }],

  hero: {
    draft: true,
    eyebrow: "Enquiry",
    title: "Send an enquiry",
    intro: "Parents and guardians can ask about any class from 6 to 12: Foundation, Excel and Aspire.",
    image: { illustration: "admissions", alt: "" },
    pattern: "waves",
    highlights: ["Classes 6–12", "For parents and guardians", "No place reserved"],
    links: [
      { label: "Go to the form", href: "#enquiry-form", order: 1, published: true },
      { label: "See the programmes", href: "/programmes", order: 2, published: true },
    ],
  },

  sections: {
    form: {
      order: 1,
      published: true,
      draft: true,
      eyebrow: "Enquiry form",
      heading: "Tell us about the student",
      asideHeading: "Before you start",
      points: [
        {
          icon: "users",
          title: "For parents and guardians",
          text: "A parent or guardian is the contact for students under 18.",
          order: 1,
          published: true,
        },
        {
          icon: "book",
          title: "Every class, 6 to 12",
          text: "Choose the student's class; the programme is set automatically.",
          order: 2,
          published: true,
        },
        {
          icon: "clipboard",
          title: "No place is reserved",
          text: "An enquiry does not guarantee admission or enrolment. Fees and schedules are awaiting approval.",
          order: 3,
          published: true,
        },
        {
          icon: "shield",
          title: "Only what is needed",
          text: "Do not include Aadhaar numbers, passwords, payment details or school records.",
          order: 4,
          published: true,
        },
      ],
      privacyLink: { label: "Read the privacy notice (draft)", href: "/privacy-policy#form-privacy" },
    },
  },

  cta: {
    draft: true,
    eyebrow: site.tagline,
    heading: "Prefer to read first?",
    text: "See what is confirmed for admissions, or read the frequently asked questions.",
    links: [
      { label: "Admissions", href: "/admissions", order: 1, published: true },
      { label: "FAQ", href: "/faq", order: 2, published: true },
      { label: "Contact", href: "/contact", order: 3, published: true },
    ],
    portalText: home.cta.portalText,
  },
} as const satisfies CmsPage<EnquirySections>;
