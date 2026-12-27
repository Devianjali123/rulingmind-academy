/**
 * RULINGMIND Academy homepage - ALL visible homepage wording lives here.
 *
 * Content rules (owner-approved):
 * - Online academic support and coaching; NOT a school.
 * - No fees, faculty, results, testimonials, accreditation, contact details,
 *   schedules or teaching methods until the owner approves them.
 * - No board affiliation is claimed (see academics.boardDisclaimer).
 *
 * Review status: every section has `draft`. `draft: false` = approved
 * wording; `draft: true` = newly proposed wording awaiting owner approval
 * (Batch 2A). Drafts are shown on the noindex site for review.
 *
 * CMS-ready: `sections` controls which homepage sections are shown and in
 * what order (`published`, `order`), as the future Admin CMS will.
 */
import { boardDisclaimer } from "@/content/academics";
import { site } from "@/lib/site";

export type HomeSectionId =
  | "about"
  | "learning"
  | "programmes"
  | "curriculum"
  | "subjects"
  | "approach"
  | "getting-started"
  | "parents"
  | "faq"
  | "cta";

export const home = {
  meta: {
    title: `${site.name} | ${site.tagline}`,
    // Approved hero sub-text.
    description: "Online academic support and coaching for Classes 6–12 in Andhra Pradesh and Telangana.",
  },

  /** Section order and visibility (the hero is always first). */
  sections: [
    { id: "about", order: 1, published: true },
    { id: "learning", order: 2, published: true },
    { id: "programmes", order: 3, published: true },
    // Class 10-only sections: hidden so all classes are presented equally
    // (their content stays on /class-10 and its board and subject pages).
    { id: "curriculum", order: 4, published: false },
    { id: "subjects", order: 5, published: false },
    { id: "approach", order: 6, published: true },
    { id: "getting-started", order: 7, published: true },
    { id: "parents", order: 8, published: true },
    { id: "faq", order: 9, published: true },
    { id: "cta", order: 10, published: true },
  ] as const satisfies readonly { id: HomeSectionId; order: number; published: boolean }[],

  // 1. Hero. DRAFT: all seven classes (6–12) are equally available.
  hero: {
    draft: true,
    eyebrow: "Online academic support · Classes 6–12",
    title: site.tagline, // "Explore. Achieve. Lead."
    subtext: "Online academic support and coaching for students in Classes 6 to 12 in Andhra Pradesh and Telangana.",
    primaryCta: { label: "Choose a class", href: "#classes" },
    /** Class strip under the buttons: every class 6–12 links to its page. */
    classStrip: { label: "Choose a class" },
  },

  // 2. About (approved)
  about: {
    draft: true, // Redesign: "Achieve" pillar no longer Class 10-only.
    eyebrow: "About",
    heading: "Academic support, online",
    statement: "RULINGMIND Academy provides online academic support and coaching. We are not a school.",
    pillars: [
      { title: "Explore", icon: "compass", text: "Build curiosity and a clear understanding of every topic." },
      { title: "Achieve", icon: "target", text: "Work steadily towards your academic goals." },
      { title: "Lead", icon: "steps", text: "Grow the confidence to keep learning on your own." },
    ],
  },

  // 3. Learning at RULINGMIND Academy (DRAFT - facts only)
  learning: {
    draft: true,
    eyebrow: "Learning",
    heading: "Learning at RULINGMIND Academy",
    intro: "Academic support for students in Classes 6 to 12, offered online.",
    blocks: [
      { title: "Online", icon: "laptop", text: "Academic support and coaching take place online." },
      {
        title: "Classes 6 to 12",
        icon: "steps",
        text: "Every class from 6 to 12, in three programmes: Foundation, Excel and Aspire.",
      },
      {
        title: "Andhra Pradesh and Telangana",
        icon: "map-pin",
        text: "For students in Andhra Pradesh and Telangana.",
      },
    ],
  },

  // 4. Our Academic Programmes (DRAFT headings; programme facts from academics.ts)
  programmes: {
    draft: true,
    eyebrow: "Programmes · Classes 6–12",
    heading: "Three programmes, seven classes",
    intro: "Foundation, Excel and Aspire cover Classes 6 to 12. Every class has its own page.",
    link: { label: "Compare programmes", href: "/programmes" },
  },

  // 5. Class 10 Curriculum Options (approved heading from Batch 1 boards section)
  curriculum: {
    draft: false,
    eyebrow: "Class 10 curriculum options",
    heading: "Class 10 boards",
    scope: "Class 10 · Mathematics and Science",
    linkPrefix: "View",
    disclaimer: boardDisclaimer,
  },

  // 6. Subjects We Focus On (approved heading from Batch 1)
  subjects: {
    draft: false,
    eyebrow: "Subjects",
    heading: "Class 10 Mathematics and Science",
    boardsLabel: "Boards",
    boards: ["CBSE", "Telangana SSC", "AP SSC"],
    linkPrefix: "View",
  },

  // 7. Our Teaching Approach (DRAFT - values only; no methods, schedules or outcomes)
  approach: {
    draft: true,
    eyebrow: "Teaching approach",
    heading: "Our teaching approach",
    text: "Our approach is guided by the Academy's three values: Explore, Achieve and Lead. Detailed information about our teaching method will be published after approval.",
    steps: ["Explore", "Achieve", "Lead"],
    link: { label: "Teaching method", href: "/teaching-method" },
  },

  // 8. How to Get Started (DRAFT - informational only; no application process)
  gettingStarted: {
    draft: true,
    eyebrow: "Getting started",
    heading: "How to get started",
    steps: [
      {
        title: "Explore programmes",
        text: "See the three programmes and the classes in each.",
        link: { label: "Programmes", href: "/programmes" },
      },
      {
        title: "Choose a class",
        text: "Each class from 6 to 12 has its own page.",
        link: { label: "Choose a class", href: "#classes" },
      },
      {
        title: "Contact the Academy for further information",
        text: "Official contact details will be published on the Contact page after approval.",
        link: { label: "Contact", href: "/contact" },
      },
    ],
  },

  // 9. Information for Parents (approved paragraph and facts from Batch 1)
  parents: {
    draft: true, // Covers Classes 6–12, all equally available.
    eyebrow: "For parents",
    heading: "Information for parents",
    paragraph:
      "RULINGMIND Academy offers online academic support and coaching for Classes 6 to 12, in three programmes: Foundation, Excel and Aspire.",
    factsHeading: "At a glance",
    facts: [
      { label: "Format", value: "Online academic support" },
      { label: "Classes", value: "6 to 12" },
      { label: "Programmes", value: "Foundation, Excel, Aspire" },
      { label: "For", value: "Students in Andhra Pradesh and Telangana" },
    ],
  },

  // 10. FAQ Preview (DRAFT - answers use approved facts only)
  faq: {
    draft: true,
    eyebrow: "FAQ",
    heading: "Frequently asked questions",
    items: [
      {
        question: "Is RULINGMIND Academy a school?",
        answer: "No. RULINGMIND Academy provides online academic support and coaching. We are not a school.",
      },
      {
        question: "Which classes are available?",
        answer:
          "All classes from 6 to 12, in three programmes: Foundation (Classes 6–8), Excel (Classes 9–10) and Aspire (Classes 11–12).",
      },
      {
        question: "Which boards are covered?",
        answer: `For Class 10: CBSE, Telangana SSC and AP SSC. Board details for other classes will be published after approval. ${boardDisclaimer}`,
      },
      {
        question: "Where is Student Login?",
        answer: "Student Login opens the RULINGMIND Academy learning portal at learn.rulingmind.com.",
      },
    ],
    link: { label: "View all FAQs", href: "/faq" },
  },

  // 11. Final Homepage CTA (DRAFT heading)
  cta: {
    draft: true,
    eyebrow: site.tagline,
    heading: "Explore RULINGMIND Academy",
    text: "Find out about our programmes and classes.",
    links: [
      { label: "Send an enquiry", href: "/enquiry" },
      { label: "Programmes", href: "/programmes" },
      { label: "Admissions", href: "/admissions" },
      { label: "Contact", href: "/contact" },
    ],
    portalText: "Already a student? Continue to the learning portal.",
  },
} as const;
