/**
 * /admissions - all visible wording (Batch 2C).
 *
 * Only approved facts are stated as confirmed: all classes 6–12 in three
 * programmes (equally available), online format, and the published Class 10
 * subjects and boards. Fees, schedules, eligibility
 * and admission procedures are NOT approved: they are shown as "Awaiting
 * approval". There is no application form. Batch 2D: a programme
 * availability section (class data from academics.ts) and links to the
 * /enquiry form (an enquiry is not an application).
 *
 * `draft: true` = newly proposed wording awaiting owner approval.
 */
import { home } from "@/content/home";
import type { CmsLink, CmsPage, CmsSection, IconName, Visibility } from "@/content/types";
import { site } from "@/lib/site";

export type AdmissionStatus = "confirmed" | "awaiting";

type AdmissionsSections = {
  status: CmsSection & {
    eyebrow: string;
    heading: string;
    intro: string;
    statusLabels: Record<AdmissionStatus, string>;
    items: readonly (Visibility & { icon: IconName; label: string; value: string; status: AdmissionStatus })[];
  };
  programmes: CmsSection & { eyebrow: string; heading: string; intro: string; link: CmsLink };
  explore: CmsSection & {
    eyebrow: string;
    heading: string;
    intro: string;
    steps: readonly (Visibility & { icon: IconName; title: string; text: string; link: CmsLink })[];
  };
  procedure: CmsSection & { title: string; text: string; note: string };
};

export const admissionsPage = {
  meta: {
    title: "Admissions",
    description:
      "Admissions information for RULINGMIND Academy, Classes 6–12. Fees, schedules, eligibility and procedures are awaiting approval.",
  },
  breadcrumbs: [{ label: "Home", href: "/" }, { label: "Admissions" }],

  hero: {
    draft: true,
    eyebrow: "Admissions",
    title: "Admissions information",
    intro:
      "Online enquiries for every class from 6 to 12 will open after the privacy notice and consent arrangements are approved. Fees, schedules, eligibility and admission procedures will be published after approval.",
    image: { illustration: "admissions", alt: "" },
    pattern: "diagonal",
    highlights: ["Classes 6–12", "3 programmes", "Fees awaiting approval"],
    links: [
      { label: "See what is confirmed", href: "#admissions-status", order: 1, published: true },
      { label: "Send an enquiry", href: "/enquiry", order: 2, published: true },
      { label: "Read the FAQ", href: "/faq", order: 3, published: true },
    ],
  },

  sections: {
    status: {
      order: 1,
      published: true,
      draft: true,
      eyebrow: "Current status",
      heading: "What is confirmed so far",
      intro: "Confirmed details are listed first. Everything else is awaiting official approval.",
      statusLabels: { confirmed: "Confirmed", awaiting: "Awaiting approval" },
      items: [
        {
          icon: "book",
          label: "Classes",
          value: "All classes from 6 to 12",
          status: "confirmed",
          order: 1,
          published: true,
        },
        {
          icon: "compass",
          label: "Class 10 subjects",
          value: "Mathematics and Science",
          status: "confirmed",
          order: 2,
          published: true,
        },
        {
          icon: "landmark",
          label: "Class 10 boards",
          value: "CBSE, Telangana SSC, AP SSC",
          status: "confirmed",
          order: 3,
          published: true,
        },
        {
          icon: "laptop",
          label: "Format",
          value: "Online academic support and coaching",
          status: "confirmed",
          order: 4,
          published: true,
        },
        {
          icon: "steps",
          label: "Programmes",
          value: "Foundation (Classes 6–8), Excel (Classes 9–10) and Aspire (Classes 11–12)",
          status: "confirmed",
          order: 5,
          published: true,
        },
        {
          icon: "document",
          label: "Fees",
          value: "To be published after approval",
          status: "awaiting",
          order: 6,
          published: true,
        },
        {
          icon: "calendar",
          label: "Schedules",
          value: "To be published after approval",
          status: "awaiting",
          order: 7,
          published: true,
        },
        {
          icon: "users",
          label: "Eligibility",
          value: "To be published after approval",
          status: "awaiting",
          order: 8,
          published: true,
        },
        {
          icon: "clipboard",
          label: "Admission procedure",
          value: "To be published after approval",
          status: "awaiting",
          order: 9,
          published: true,
        },
      ],
    },

    programmes: {
      order: 2,
      published: true,
      draft: true,
      eyebrow: "Classes 6–12",
      heading: "Choose a class",
      intro: "All seven classes are available. Choose a class to see its page.",
      link: { label: "Send an enquiry", href: "/enquiry" },
    },

    explore: {
      order: 3,
      published: true,
      draft: true,
      eyebrow: "In the meantime",
      heading: "Explore before you enquire",
      intro: "Find out more about the Academy.",
      steps: [
        {
          icon: "landmark",
          title: "Choose a class",
          text: "Every class from 6 to 12 has its own page.",
          link: { label: "Programmes", href: "/programmes" },
          order: 1,
          published: true,
        },
        {
          icon: "compass",
          title: "Read about our approach",
          text: "Explore, Achieve and Lead.",
          link: { label: "Teaching method", href: "/teaching-method" },
          order: 2,
          published: true,
        },
        {
          icon: "steps",
          title: "Read the FAQ",
          text: "Answers to common questions.",
          link: { label: "FAQ", href: "/faq" },
          order: 3,
          published: true,
        },
      ],
    },

    procedure: {
      order: 4,
      published: true,
      draft: true,
      title: "Fees, schedules, eligibility and admission procedure",
      text: "These details are awaiting official approval and will be published here once approved.",
      note: "There is no application form on this website. Sending an enquiry does not reserve a place or guarantee admission.",
    },
  },

  cta: {
    draft: true,
    eyebrow: site.tagline,
    heading: "Questions about admissions?",
    text: "Send an enquiry, read the frequently asked questions or see how to contact the Academy.",
    links: [
      { label: "Send an enquiry", href: "/enquiry", order: 1, published: true },
      { label: "FAQ", href: "/faq", order: 2, published: true },
      { label: "Contact", href: "/contact", order: 3, published: true },
    ],
    portalText: home.cta.portalText,
  },
} as const satisfies CmsPage<AdmissionsSections>;
