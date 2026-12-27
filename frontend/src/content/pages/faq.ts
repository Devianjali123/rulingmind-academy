/**
 * /faq - all visible wording (Batch 2C).
 *
 * Questions are limited to approved information. Where the answer is not
 * approved yet (fees, schedules, admission procedure, faculty, contact
 * details) the item is marked `status: "awaiting"` and shows an
 * "Awaiting confirmation" badge.
 *
 * `draft: true` = newly proposed wording awaiting owner approval.
 */
import { boardDisclaimer } from "@/content/academics";
import { home } from "@/content/home";
import type { CmsLink, CmsPage, CmsSection, IconName, Visibility } from "@/content/types";
import { site } from "@/lib/site";

export type FaqItem = Visibility & {
  id: string;
  question: string;
  answer: string;
  status: "confirmed" | "awaiting";
};

export type FaqCategory = Visibility & {
  id: string;
  icon: IconName;
  title: string;
  items: readonly FaqItem[];
};

type FaqSections = {
  questions: CmsSection & {
    eyebrow: string;
    heading: string;
    intro: string;
    navLabel: string;
    awaitingLabel: string;
    categories: readonly FaqCategory[];
  };
  more: CmsSection & { icon: IconName; heading: string; text: string; links: readonly (CmsLink & Visibility)[] };
};

const homeFaq = home.faq.items; // Batch 2A drafts, reused word for word

export const faqPage = {
  meta: {
    title: "FAQ",
    description: "Frequently asked questions about RULINGMIND Academy: online academic support for Classes 6 to 12.",
  },
  breadcrumbs: [{ label: "Home", href: "/" }, { label: "FAQ" }],

  hero: {
    draft: true,
    eyebrow: "FAQ",
    title: "Frequently asked questions",
    intro: "Answers based on confirmed information. Anything not yet confirmed is clearly marked.",
    image: { illustration: "faq", alt: "" },
    pattern: "dots",
    highlights: ["Confirmed answers", "Classes 6–12", "3 programmes"],
    links: [{ label: "Browse questions", href: "#faq-questions", order: 1, published: true }],
  },

  sections: {
    questions: {
      order: 1,
      published: true,
      draft: true,
      eyebrow: "Questions",
      heading: "Browse by topic",
      intro: "Select a question to see its answer.",
      navLabel: "FAQ topics",
      awaitingLabel: "Awaiting confirmation",
      categories: [
        {
          id: "about",
          icon: "compass",
          title: "About the Academy",
          order: 1,
          published: true,
          items: [
            {
              id: "school",
              question: homeFaq[0].question,
              answer: homeFaq[0].answer,
              status: "confirmed",
              order: 1,
              published: true,
            },
            {
              id: "format",
              question: "How is academic support offered?",
              answer: "Online. RULINGMIND Academy provides online academic support and coaching.",
              status: "confirmed",
              order: 2,
              published: true,
            },
            {
              id: "who",
              question: "Who is RULINGMIND Academy for?",
              answer: "Students in Classes 6 to 12 in Andhra Pradesh and Telangana.",
              status: "confirmed",
              order: 3,
              published: true,
            },
            {
              id: "affiliation",
              question: "Is the Academy affiliated with an examination board?",
              answer: `No. ${boardDisclaimer}`,
              status: "confirmed",
              order: 4,
              published: true,
            },
          ],
        },
        {
          id: "programmes",
          icon: "book",
          title: "Classes, subjects and boards",
          order: 2,
          published: true,
          items: [
            {
              id: "available",
              question: homeFaq[1].question,
              answer: homeFaq[1].answer,
              status: "confirmed",
              order: 1,
              published: true,
            },
            {
              id: "boards",
              question: "Which boards are covered?",
              answer:
                "For Class 10: CBSE, Telangana SSC and AP SSC. Board details for the other classes will be published after approval.",
              status: "confirmed",
              order: 2,
              published: true,
            },
            {
              id: "other-classes",
              question: "Which programme is my child's class in?",
              answer:
                "Foundation covers Classes 6–8, Excel covers Classes 9–10 and Aspire covers Classes 11–12. Every class has its own page.",
              status: "confirmed",
              order: 3,
              published: true,
            },
          ],
        },
        {
          id: "admissions",
          icon: "clipboard",
          title: "Admissions and fees",
          order: 3,
          published: true,
          items: [
            {
              id: "fees",
              question: "What are the fees?",
              answer: "Fees are awaiting official approval and will be published on the Admissions page.",
              status: "awaiting",
              order: 1,
              published: true,
            },
            {
              id: "schedule",
              question: "When do sessions take place?",
              answer: "Schedules are awaiting official approval and will be published on the Admissions page.",
              status: "awaiting",
              order: 2,
              published: true,
            },
            {
              id: "apply",
              question: "How do I apply?",
              answer:
                "Eligibility and the admission procedure are awaiting official approval. There is no application form on this website.",
              status: "awaiting",
              order: 3,
              published: true,
            },
            {
              id: "faculty",
              question: "Who are the faculty?",
              answer: "Official faculty profiles will be published on the Faculty page after approval.",
              status: "awaiting",
              order: 4,
              published: true,
            },
          ],
        },
        {
          id: "students",
          icon: "laptop",
          title: "Student Login and contact",
          order: 4,
          published: true,
          items: [
            {
              id: "login",
              question: homeFaq[3].question,
              answer: homeFaq[3].answer,
              status: "confirmed",
              order: 1,
              published: true,
            },
            {
              id: "contact",
              question: "How can I contact the Academy?",
              answer: "Official contact details are awaiting approval and will be published on the Contact page.",
              status: "awaiting",
              order: 2,
              published: true,
            },
          ],
        },
      ],
    },

    more: {
      order: 2,
      published: true,
      draft: true,
      icon: "help",
      heading: "Question not answered here?",
      text: "More answers will be added as information is approved.",
      links: [
        { label: "Admissions", href: "/admissions", order: 1, published: true },
        { label: "Contact", href: "/contact", order: 2, published: true },
      ],
    },
  },

  cta: {
    draft: true,
    eyebrow: site.tagline,
    heading: "Still have a question?",
    text: "Choose a class, see the programmes or send an enquiry.",
    links: [
      { label: "Send an enquiry", href: "/enquiry", order: 1, published: true },
      { label: "Programmes", href: "/programmes", order: 2, published: true },
      { label: "About", href: "/about", order: 3, published: true },
    ],
    portalText: home.cta.portalText,
  },
} as const satisfies CmsPage<FaqSections>;
