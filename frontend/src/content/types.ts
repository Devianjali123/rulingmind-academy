/**
 * Shared content shapes for the CMS-ready public pages (Batch 2B onwards).
 *
 * Every page is described as data so that the future Academy Admin
 * Dashboard can manage it without source-code changes:
 * - a page has `meta`, `breadcrumbs`, a `hero`, ordered `sections` and a `cta`;
 * - every section and every card/item carries `order` and `published`;
 * - every section carries `draft` (true = proposed wording awaiting owner
 *   approval, false = approved wording);
 * - icons and illustrations are referenced by name, links by label + href.
 *
 * The layout of each section type is code; its wording, links, icons,
 * artwork choice, visibility and order are data.
 */
import type { IconName } from "@/components/illustrations/Icons";

export type { IconName };

/** Named SVG illustrations (see components/illustrations/registry.tsx). */
export type IllustrationName =
  "about" | "programmes" | "mathematics" | "science" | "teaching" | "admissions" | "contact" | "faq" | "faculty";

export type Visibility = { order: number; published: boolean };

/** Hero background pattern (each page picks one). */
export type HeroPattern = "grid" | "rings" | "dots" | "diagonal" | "waves";

export type CmsLink = { label: string; href: string; external?: boolean };

export type CmsImage = {
  illustration: IllustrationName;
  /** Empty = decorative (the artwork carries no information). */
  alt: string;
};

export type CmsHero = {
  draft: boolean;
  eyebrow: string;
  title: string;
  intro: string;
  image: CmsImage;
  links: readonly (CmsLink & Visibility)[];
  /** Optional background pattern (default "grid"). */
  pattern?: HeroPattern;
  /** Optional short fact chips (approved facts only). */
  highlights?: readonly string[];
};

export type CmsSection = Visibility & { draft: boolean };

export type CmsCta = {
  draft: boolean;
  eyebrow: string;
  heading: string;
  text: string;
  links: readonly (CmsLink & Visibility)[];
  /** Shows the Student Login panel when set. */
  portalText?: string;
};

export type CmsPage<Sections extends Record<string, CmsSection>> = {
  meta: { title: string; description: string };
  breadcrumbs: readonly { label: string; href?: string }[];
  hero: CmsHero;
  sections: Sections;
  cta: CmsCta;
};

/** Section keys of a page, published only, in display order. */
export function sectionOrder<K extends string>(sections: Record<K, CmsSection>): K[] {
  return (Object.keys(sections) as K[])
    .filter((key) => sections[key].published)
    .sort((a, b) => sections[a].order - sections[b].order);
}
