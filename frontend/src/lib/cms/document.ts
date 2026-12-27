import type { IconName, IllustrationName, HeroPattern } from "@/content/types";

/**
 * The content of a page as the CMS stores it, and the small rules for showing
 * it: hidden items, the shared names and the background of each section.
 * Used by the admin preview and, in CMS mode, the public website (Phase 2D);
 * no screen code here.
 */

export type Entry = { id: string; visible: boolean };
export type LinkValue = { label: string; href: string; newTab: boolean };
/** One exact version of an image in the Media Library. */
/** An uploaded image in one place. `caption` is this place's own caption (Stage 5-3); empty means the image's default. */
export type MediaRef = {
  id: string;
  version: number;
  caption?: string;
  /**
   * Public website only (Phase 2D): the public address without the size, the
   * caption to show (this place's own, or else the image's default), the
   * credit line and the size of the picture. Absent in the Admin Console.
   */
  src?: string;
  credit?: string;
  width?: number;
  height?: number;
};
/** Built-in artwork, or an uploaded image (`media`), which takes its place. */
export type ImageValue = { illustration: IllustrationName | ""; alt: string; media?: MediaRef };
export const hasImage = (image: ImageValue | undefined) => Boolean(image?.media || image?.illustration);

/**
 * Address of a picture. On the public website (Phase 2D) the server sends a
 * public address with each image it may show; anywhere else the address is
 * the Admin Console's, which only signed-in administrators can open.
 */
export const mediaUrl = ({ id, version, src }: MediaRef, size: "thumb" | "medium" | "large" | "full") =>
  src ? `${src}/${size}` : `/api/admin/media/${id}/file/${version}/${size}`;
/** The square crop of a testimonial photo (Stage 5-3); public address on the public website (Phase 2D). */
export const squareUrl = ({ id, version, src }: { id: string; version: number; src?: string }, small = false) =>
  src ? `${src}/${small ? "squaresm" : "square"}` : `/api/admin/media/${id}/file/${version}/${small ? "squaresm" : "square"}/`;
export type IconValue = IconName | "";
export type StatusValue = "none" | "confirmed" | "awaiting";

export type Inline = { text: string; bold?: boolean; italic?: boolean; href?: string };
export type Block =
  | { type: "paragraph"; children: Inline[] }
  | { type: "list"; ordered?: boolean; items: Inline[][] };

export type Tone = "light" | "mist" | "dark";

export type SectionValue = {
  id: string;
  type: string;
  visible: boolean;
  wording: "approved" | "draft";
  settings: {
    layout: string;
    tone: "auto" | "light" | "muted" | "navy";
    spacing: "auto" | "compact" | "normal" | "spacious";
    anchor: string;
    joined: boolean;
  };
  content: unknown;
};

export type Breadcrumb = Entry & { label: string; href: string };

/**
 * A testimonial as visitors would see it (Stage 5-6): the name the person
 * chose, the caption, their words and the photo. Nothing from the consent
 * record. The server sends only testimonials that may be shown now.
 */
export type ShownTestimonial = {
  displayName: string;
  caption: string;
  text: string;
  photo: { id: string; version: number; altText: string; src?: string } | null;
};

/** Names of the shared academic records. A missing record shows its key. */
export type SharedRecords = {
  programmes: Record<string, { name: string }>;
  classes: Record<string, { name: string; programme: string | null }>;
  boards: Record<string, { name: string; fullName: string }>;
  subjects: Record<string, { name: string }>;
  /** Only the testimonials of this page that may be shown now; any other is left out. */
  testimonials?: Record<string, ShownTestimonial>;
};

export type PageContent = {
  path: string;
  kind: string;
  title: string;
  classLevel: number | null;
  board: string | null;
  content: { seo: { title: string; description: string }; breadcrumbs: Breadcrumb[]; sections: SectionValue[] };
  shared: SharedRecords;
  /** On the public website (Phase 2D): the forms are the working ones, not drawings. */
  live?: boolean;
};

export type HeroContent = {
  eyebrow: string;
  title: string;
  intro: string;
  image: ImageValue;
  icon: IconValue;
  artworkLabel: string;
  accent: string;
  pattern: HeroPattern;
  highlights: (Entry & { text: string })[];
  links: (Entry & LinkValue)[];
  showPortalButton: boolean;
  classStripLabel: string;
};

/** Visible items, in their stored order. */
export const shown = <T extends Entry>(items: readonly T[] | undefined): T[] => (items ?? []).filter((item) => item.visible);

export const hasLink = (link: { label: string; href: string } | undefined) => Boolean(link?.label && link.href);

/** Designs that only exist on navy; a chosen background does not change them. */
const ALWAYS_NAVY = new Set(["hero", "cta_band/band", "card_grid/badges", "fact_list/orbit", "steps/path", "student_portal"]);

/** Designs that have their own picture, or no place for one, and the field this concerns. */
const WITHOUT_IMAGE: Record<string, string> = {
  "hero/class": "image",
  "hero/board": "image",
  "card_grid/badges": "cards",
  "programme_overview/roadmap": "classes",
  "class_overview/overview": "classes",
};

/** Whether an uploaded image was chosen in a place that this design does not show. */
export function hidesImage(type: string, layout: string, content: Record<string, unknown>) {
  const field = WITHOUT_IMAGE[`${type}/${layout}`];
  return Boolean(field) && (JSON.stringify(content[field]) ?? "").includes('"media":{');
}

export const isAlwaysNavy = (type: string, layout: string) => ALWAYS_NAVY.has(type) || ALWAYS_NAVY.has(`${type}/${layout}`);

/** The soft background each design has on the website. Every other design is white. */
const USUALLY_MIST = new Set([
  "card_grid/numbered-panel",
  "card_grid/initials",
  "card_grid/icon-rows",
  "fact_list/panel",
  "text_block/centred",
  "steps/journey",
  "cta_band/centred-card",
  "class_selector/plain",
  "class_selector/button",
  "board_cards",
  "subject_cards/companion",
  "contact_details",
  "form_section",
  "testimonials/cards",
]);
/** These simply contrast with the band above them. */
const CONTRASTING = new Set(["pending_notice", "text_block/simple", "legal_document", "related_links"]);

export type Band = { tone: Tone; sections: SectionValue[] };

/**
 * Visible sections grouped into bands. A joined section shares the band (and
 * background) above it; designs that are always navy keep their own band.
 */
export function bandsOf(sections: readonly SectionValue[]): Band[] {
  const bands: Band[] = [];
  let soft: Tone = "light"; // the last band that was not navy
  let joinable = false;
  for (const section of sections.filter((item) => item.visible)) {
    const { layout, tone, joined } = section.settings;
    const navy = isAlwaysNavy(section.type, layout);
    const last = bands.at(-1);
    if (joined && !navy && joinable && last) {
      last.sections.push(section);
      continue;
    }
    const names = [section.type, `${section.type}/${layout}`];
    const usual: Tone = names.some((name) => CONTRASTING.has(name))
      ? soft === "light"
        ? "mist"
        : "light"
      : names.some((name) => USUALLY_MIST.has(name))
        ? "mist"
        : "light";
    const chosen: Tone = navy ? "dark" : tone === "auto" ? usual : tone === "muted" ? "mist" : tone === "navy" ? "dark" : "light";
    if (chosen !== "dark") soft = chosen;
    bands.push({ tone: chosen, sections: [section] });
    joinable = !navy;
  }
  return bands;
}

/** Classes of a programme band, as chosen on the page. */
export function classesOf<T extends Entry & { classLevel: number | null }>(shared: SharedRecords, classes: readonly T[], programme: string): T[] {
  return shown(classes).filter((item) => shared.classes[String(item.classLevel)]?.programme === programme);
}
