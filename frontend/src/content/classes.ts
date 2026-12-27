/**
 * Classes 6–12: wording for the class selector and the seven class pages
 * (/class-6 … /class-12). ALL DRAFT.
 *
 * All seven classes are equally available and share ONE page template, so
 * every class is presented the same way. Only approved facts are stated
 * (online academic support and coaching, the programme band, students in
 * Andhra Pradesh and Telangana). Details that are not decided yet (fees,
 * batches, schedules, faculty) are shown as "To be published after approval".
 *
 * Boards and subjects are listed per class in `classDetails`; only Class 10
 * has published details so far (with links to its existing board and subject
 * pages). Other classes say their details will be published after approval.
 *
 * Text templates use {class}, {programme} and {range} placeholders, filled
 * from academics.ts. CMS-ready: per-class overrides go in `overrides`.
 */
import { allClassLevels, boards, programmeForClass, subjects, visible } from "@/content/academics";
import type { CmsLink, IconName, Visibility } from "@/content/types";
import { site } from "@/lib/site";

export const classSelector = {
  draft: true,
  eyebrow: "Classes 6–12",
  heading: "Choose a class",
  intro: "Three programme bands cover Classes 6 to 12. Choose a class to see its page.",
  classLabel: "Class",
  linkLabel: "View class",
  currentLabel: "You are here",
} as const;

type Fact = Visibility & { icon: IconName; label: string; value: string; status: "confirmed" | "awaiting" };

type ClassCopy = {
  eyebrow: string;
  title: string;
  intro: string;
  overviewHeading: string;
  overviewText: string;
  facts: readonly Fact[];
  bandHeading: string;
  bandIntro: string;
  links: readonly (CmsLink & Visibility)[];
  cta: { heading: string; text: string; links: readonly (CmsLink & Visibility)[] };
};

const template: ClassCopy = {
  eyebrow: "{programme} · {range}",
  title: "Class {class}",
  intro: "Online academic support and coaching for Class {class} students in Andhra Pradesh and Telangana.",
  overviewHeading: "About Class {class}",
  overviewText:
    "Class {class} is part of the {programme} programme. Online enquiries will open after the privacy notice and consent arrangements are approved; an enquiry does not reserve a place.",
  facts: [
    {
      icon: "steps",
      label: "Programme",
      value: "{programme} ({range})",
      status: "confirmed",
      order: 1,
      published: true,
    },
    {
      icon: "laptop",
      label: "Format",
      value: "Online academic support and coaching",
      status: "confirmed",
      order: 2,
      published: true,
    },
    {
      icon: "map-pin",
      label: "For",
      value: "Students in Andhra Pradesh and Telangana",
      status: "confirmed",
      order: 3,
      published: true,
    },
    {
      icon: "calendar",
      label: "Batches and schedules",
      value: "To be published after approval",
      status: "awaiting",
      order: 4,
      published: true,
    },
    {
      icon: "users",
      label: "Faculty",
      value: "To be published after approval",
      status: "awaiting",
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
  ],
  bandHeading: "All classes",
  bandIntro: "Every class from 6 to 12 has its own page. See where Class {class} fits.",
  links: [
    { label: "Send an enquiry", href: "/enquiry", order: 1, published: true },
    { label: "See all programmes", href: "/programmes", order: 2, published: true },
  ],
  cta: {
    heading: "Ask about Class {class}",
    text: "Explore the programmes and the way we teach. Online enquiries about Class {class} will open after the privacy notice and consent arrangements are approved.",
    links: [
      { label: "Send an enquiry", href: "/enquiry", order: 1, published: true },
      { label: "Programmes", href: "/programmes", order: 2, published: true },
      { label: "Teaching method", href: "/teaching-method", order: 3, published: true },
      { label: "FAQ", href: "/faq", order: 4, published: true },
    ],
  },
};

/** Per-class wording overrides (none yet). */
const overrides: Partial<Record<number, Partial<ClassCopy>>> = {};

/**
 * Published boards and subjects per class. Only Class 10 has approved
 * details so far; add other classes here once they are approved.
 */
type DetailLink = { key: string; label: string; href: string };
export const classDetails: Partial<Record<number, { subjects: readonly DetailLink[]; boards: readonly DetailLink[] }>> =
  {
    10: {
      subjects: visible(subjects).map((s) => ({ key: s.id, label: s.name, href: s.href })),
      boards: visible(boards).map((b) => ({ key: b.id, label: b.name, href: b.href })),
    },
  };

export const classPageLabels = {
  breadcrumbProgrammes: "Programmes",
  factsEyebrow: "At a glance",
  bandClassesLabel: "Classes in {programme}",
  awaitingLabel: "Awaiting approval",
  subjectsLabel: "Subjects",
  boardsLabel: "Boards",
  detailsPending: "Subjects and boards for Class {class} will be published after approval.",
  tagline: site.tagline,
} as const;

/** Fills {class}, {programme} and {range} for one class. */
export function fillClass(text: string, classNumber: number) {
  const programme = programmeForClass(classNumber);
  const values: Record<string, string> = {
    class: String(classNumber),
    programme: programme?.name ?? "",
    range: programme?.classes ?? "",
  };
  return text.replace(/\{(\w+)\}/g, (match, key: string) => values[key] ?? match);
}

/** Wording for one class page, with placeholders filled. */
export function classPage(classNumber: number) {
  const level = allClassLevels.find((item) => item.number === classNumber);
  const programme = programmeForClass(classNumber);
  if (!level || !programme) throw new Error(`Class ${classNumber} is not offered.`);
  const copy = { ...template, ...overrides[classNumber] };
  const fill = (text: string) => fillClass(text, classNumber);
  return {
    classNumber,
    programme,
    level,
    details: classDetails[classNumber],
    eyebrow: fill(copy.eyebrow),
    title: fill(copy.title),
    intro: fill(copy.intro),
    overviewHeading: fill(copy.overviewHeading),
    overviewText: fill(copy.overviewText),
    facts: copy.facts.map((fact) => ({ ...fact, value: fill(fact.value) })),
    bandHeading: fill(copy.bandHeading),
    bandIntro: fill(copy.bandIntro),
    links: copy.links,
    cta: { ...copy.cta, heading: fill(copy.cta.heading), text: fill(copy.cta.text) },
  };
}
