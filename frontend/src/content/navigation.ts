/**
 * Site-wide navigation and footer content, shared by every public page.
 * Later this can come from the Admin CMS: each link has `order` and
 * `published`, and only published links are shown (see visibleLinks).
 *
 * Some destinations are built in a later batch; until then they show the
 * branded 404 page.
 */
import { allClassLevels } from "@/content/academics";
import { site } from "@/lib/site";

/** Classes 6–12 from academics.ts: label, page and availability. */
const classLinks: readonly NavLink[] = allClassLevels.map((level, index) => ({
  label: `Class ${level.number}`,
  href: level.href,
  description: `${level.programmeName} · ${level.programmeClasses}`,
  order: index + 1,
  published: true,
}));

export type NavLink = {
  label: string;
  href: string;
  order: number;
  published: boolean;
  /** Optional short line under the label (dropdown items). */
  description?: string;
};

/**
 * A menu entry without its own page that groups links (desktop dropdown,
 * nested list in the phone menu). It counts as the current section when the
 * page path starts with `activePrefix` or matches one of its links.
 */
export type NavGroup = {
  label: string;
  activePrefix: string;
  order: number;
  published: boolean;
  children: readonly NavLink[];
};

export type NavItem = NavLink | NavGroup;

export function isNavGroup(item: NavItem): item is NavGroup {
  return "children" in item;
}

/** Sorted, published entries only. */
export function visibleLinks<T extends { order: number; published: boolean }>(links: readonly T[]): T[] {
  return links.filter((link) => link.published).sort((a, b) => a.order - b.order);
}

/** External learning portal (Moodle). It may not be live yet. */
export const studentLogin = {
  label: "Student Login",
  href: site.learningPortalUrl, // https://learn.rulingmind.com
} as const;

export const mainNavigation: readonly NavItem[] = [
  { label: "Home", href: "/", order: 1, published: true },
  { label: "About", href: "/about", order: 2, published: true },
  { label: "Programmes", href: "/programmes", order: 3, published: true },
  {
    label: "Subjects",
    activePrefix: "/subjects",
    order: 4,
    published: true,
    children: [
      { label: "Mathematics", href: "/subjects/mathematics", description: "Class 10", order: 1, published: true },
      { label: "Science", href: "/subjects/science", description: "Class 10", order: 2, published: true },
    ],
  },
  {
    // Every class 6–12, all equally available.
    label: "Classes",
    activePrefix: "/class-",
    order: 5,
    published: true,
    children: classLinks,
  },
  { label: "Teaching Method", href: "/teaching-method", order: 6, published: true },
  { label: "Contact", href: "/contact", order: 7, published: true },
];

export const footer = {
  // Approved positioning statement.
  description: "RULINGMIND Academy provides online academic support and coaching. We are not a school.",
  columns: [
    {
      heading: "Academy",
      order: 1,
      links: [
        { label: "About", href: "/about", order: 1, published: true },
        { label: "Programmes", href: "/programmes", order: 2, published: true },
        { label: "Teaching Method", href: "/teaching-method", order: 3, published: true },
        { label: "Admissions", href: "/admissions", order: 4, published: true },
        { label: "Enquiry", href: "/enquiry", order: 5, published: true },
        { label: "Faculty", href: "/faculty", order: 6, published: true },
        { label: "FAQ", href: "/faq", order: 7, published: true },
        { label: "Contact", href: "/contact", order: 8, published: true },
      ] as readonly NavLink[],
    },
    {
      heading: "Classes",
      order: 2,
      links: allClassLevels.map((level, index) => ({
        label: `Class ${level.number}`,
        href: level.href,
        order: index + 1,
        published: true,
      })) as readonly NavLink[],
    },
    {
      // Published subject and board pages (currently Class 10).
      heading: "Subjects and boards",
      order: 3,
      links: [
        { label: "Mathematics", href: "/subjects/mathematics", order: 1, published: true },
        { label: "Science", href: "/subjects/science", order: 2, published: true },
        { label: "CBSE", href: "/class-10/cbse", order: 3, published: true },
        { label: "Telangana SSC", href: "/class-10/telangana-ssc", order: 4, published: true },
        { label: "AP SSC", href: "/class-10/ap-ssc", order: 5, published: true },
      ] as readonly NavLink[],
    },
  ],
  legal: [
    { label: "Privacy Policy", href: "/privacy-policy", order: 1, published: true },
    { label: "Terms", href: "/terms", order: 2, published: true },
  ] as readonly NavLink[],
  copyright: `© 2026 ${site.name}`,
} as const;
