/**
 * /contact - all visible wording (Batch 2C).
 *
 * NO contact details are published: phone, email, address and social media
 * are clearly labelled placeholders until management approves them.
 *
 * CMS: when a detail is approved, set its `value` (and `href`, e.g.
 * "tel:..." / "mailto:...") and `status: "published"`; the card then shows
 * the value instead of the placeholder.
 *
 * Batch 2D: a contact form section (wording in content/forms.ts). Live
 * submissions stay disabled until the privacy notice is approved.
 *
 * `draft: true` = newly proposed wording awaiting owner approval.
 */
import { studentLogin } from "@/content/navigation";
import type { CmsLink, CmsPage, CmsSection, IconName, Visibility } from "@/content/types";
import { site } from "@/lib/site";

/**
 * Official location and map (CMS settings). While `status` is "pending" the
 * page shows a placeholder and loads NO map service. When approved, set
 * `address`, `directionsUrl` (a verified destination URL) and, only if a map
 * embed is separately approved, `mapEmbedUrl`; then `status: "published"`.
 */
export type ContactLocation = {
  status: "pending" | "published";
  addressLines: readonly string[];
  directionsUrl: string;
  directionsLabel: string;
  mapEmbedUrl: string;
  mapTitle: string;
};

export type ContactDetail = Visibility & {
  id: "phone" | "email" | "address" | "social";
  icon: IconName;
  label: string;
  status: "pending" | "published";
  /** Approved value (empty while pending). */
  value: string;
  href?: string;
  placeholder: string;
};

type ContactSections = {
  details: CmsSection & {
    eyebrow: string;
    heading: string;
    intro: string;
    pendingLabel: string;
    items: readonly ContactDetail[];
  };
  location: CmsSection & {
    eyebrow: string;
    heading: string;
    intro: string;
    pendingLabel: string;
    placeholder: string;
    placeholderNote: string;
    artworkCaption: string;
    addressHeading: string;
    location: ContactLocation;
  };
  form: CmsSection & { eyebrow: string; heading: string; intro: string; enquiryLink: CmsLink & { text: string } };
  answers: CmsSection & {
    eyebrow: string;
    heading: string;
    intro: string;
    links: readonly (Visibility & { icon: IconName; title: string; text: string; link: CmsLink })[];
  };
  students: CmsSection & { eyebrow: string; heading: string; text: string; link: CmsLink };
  privacy: CmsSection & { heading: string; text: string; link: CmsLink };
};

export const contactPage = {
  meta: {
    title: "Contact",
    description:
      "Contact RULINGMIND Academy. Official phone, email, address and social media details will be published after approval.",
  },
  breadcrumbs: [{ label: "Home", href: "/" }, { label: "Contact" }],

  hero: {
    draft: true,
    eyebrow: "Contact",
    title: "Contact RULINGMIND Academy",
    intro: "Official contact details will be published on this page after approval.",
    image: { illustration: "contact", alt: "" },
    pattern: "rings",
    highlights: ["Contact form", "Enquiry form", "Details awaiting approval"],
    links: [
      { label: "Send a message", href: "#contact-form", order: 1, published: true },
      { label: "Send an enquiry", href: "/enquiry", order: 2, published: true },
      { label: "Read the FAQ", href: "/faq", order: 3, published: true },
    ],
  },

  sections: {
    details: {
      order: 1,
      published: true,
      draft: true,
      eyebrow: "Official contact details",
      heading: "How to reach the Academy",
      intro: "Each official channel appears here once it is approved.",
      pendingLabel: "Awaiting approval",
      items: [
        {
          id: "phone",
          icon: "phone",
          label: "Phone",
          status: "pending",
          value: "",
          placeholder: "The official phone number will be published here.",
          order: 1,
          published: true,
        },
        {
          id: "email",
          icon: "mail",
          label: "Email",
          status: "pending",
          value: "",
          placeholder: "The official email address will be published here.",
          order: 2,
          published: true,
        },
        {
          id: "address",
          icon: "map-pin",
          label: "Address",
          status: "pending",
          value: "",
          placeholder: "The official address will be published here.",
          order: 3,
          published: true,
        },
        {
          id: "social",
          icon: "share",
          label: "Social media",
          status: "pending",
          value: "",
          placeholder: "Official social media accounts will be listed here.",
          order: 4,
          published: true,
        },
      ],
    },

    location: {
      order: 2,
      published: true,
      draft: true,
      eyebrow: "Location",
      heading: "Academy location",
      intro:
        "RULINGMIND Academy provides online academic support. The official location will be listed here once approved.",
      pendingLabel: "Awaiting approval",
      placeholder: "Official Academy location and map will be published after approval.",
      placeholderNote: "No map service is loaded on this page until a location is approved.",
      artworkCaption: "Illustration only. Not a real location.",
      addressHeading: "Address",
      location: {
        status: "pending",
        addressLines: [],
        directionsUrl: "",
        directionsLabel: "Get directions",
        mapEmbedUrl: "",
        mapTitle: "Map showing the RULINGMIND Academy location",
      },
    },

    form: {
      order: 3,
      published: true,
      draft: true,
      eyebrow: "Contact form",
      heading: "Send a message",
      intro: "Ask a general question, or make a request about your personal information.",
      enquiryLink: {
        text: "Asking about a class or programme for a student?",
        label: "Use the enquiry form",
        href: "/enquiry",
      },
    },

    answers: {
      order: 4,
      published: true,
      draft: true,
      eyebrow: "Find answers",
      heading: "Information available now",
      intro: "These pages answer the most common questions.",
      links: [
        {
          icon: "help",
          title: "FAQ",
          text: "Answers based on confirmed information.",
          link: { label: "Read the FAQ", href: "/faq" },
          order: 1,
          published: true,
        },
        {
          icon: "clipboard",
          title: "Admissions",
          text: "What is confirmed and what is awaiting approval.",
          link: { label: "Admissions", href: "/admissions" },
          order: 2,
          published: true,
        },
        {
          icon: "book",
          title: "Programmes",
          text: "Every class from 6 to 12.",
          link: { label: "Programmes", href: "/programmes" },
          order: 3,
          published: true,
        },
      ],
    },

    students: {
      order: 5,
      published: true,
      draft: true,
      eyebrow: "Current students",
      heading: "Learning portal",
      text: "Student Login opens the RULINGMIND Academy learning portal at learn.rulingmind.com.",
      link: { label: studentLogin.label, href: studentLogin.href, external: true },
    },

    privacy: {
      order: 6,
      published: true,
      draft: true,
      heading: "Your privacy",
      text: "Online submissions stay switched off until the privacy notice is approved. Read the draft notice to see what the forms would collect and why.",
      link: { label: "Privacy notice (draft)", href: "/privacy-policy#form-privacy" },
    },
  },

  cta: {
    draft: true,
    eyebrow: site.tagline,
    heading: "Explore RULINGMIND Academy",
    text: "Find out about the programmes and classes.",
    links: [
      { label: "Send an enquiry", href: "/enquiry", order: 1, published: true },
      { label: "Programmes", href: "/programmes", order: 2, published: true },
      { label: "Admissions", href: "/admissions", order: 3, published: true },
    ],
  },
} as const satisfies CmsPage<ContactSections>;
