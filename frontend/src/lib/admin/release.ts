import type { PageRow, RevisionRow } from "./cms";
import {
  changesBetween,
  choiceLabel,
  describeChange,
  isEmptyValue,
  SETTING_LABEL,
  toneLabel,
  valueText,
  type Block,
  type Change,
  type EditablePage,
  type FieldSpec,
  type Library,
  type PageDocument,
  type Run,
  type Section,
  type Values,
} from "./editor";
import type { KnownImage } from "./media";

/** Review, comparing and publishing, without any screen code. */

/** Another page or a site-wide area that links to a page. */
export type LinkFrom =
  | { key: string; type: "page"; pageId: number; title: string; path: string; draft: string[]; live: string[] }
  | { key: string; type: "site"; area: string; title: string; draft: string[]; live: string[] };

export type Checks = {
  lockVersion: number;
  problems: { path: string; message: string }[];
  /** Visible sections whose wording is not approved yet. */
  unapproved: { id: string; title: string }[];
  /** `title` is null when there is no such page. */
  unpublishedLinks: { path: string; title: string | null }[];
  linkedFrom: LinkFrom[];
  wasPublished: boolean;
};

export type ReviewRow = PageRow & {
  submittedAt: string | null;
  submittedBy: string | null;
  note: string;
  comment: string;
  unapprovedCount: number;
  /** Two-person rule: the person signed in changed it. */
  ownChanges: boolean;
};

export type Version = RevisionRow & { content: PageDocument; images: Record<string, KnownImage> };

export const VERSION_KIND: Record<RevisionRow["kind"], string> = {
  save: "Draft saved",
  submit: "Submitted for review",
  publish: "Published",
  restore: "Earlier version restored",
  import: "Original website content imported",
};

/** The version a draft is compared with at first: the live one, or the original import. */
export const usualBase = (versions: RevisionRow[]) =>
  (versions.find((row) => row.isLive) ?? versions.find((row) => row.kind === "import"))?.number ?? null;

/** "Open day 2027" becomes "/open-day-2027". */
export const addressFrom = (name: string) =>
  `/${name
    .normalize("NFKD")
    .toLowerCase()
    .replace(/[^a-z0-9\s-]/g, "")
    .trim()
    .replace(/[\s-]+/g, "-")}`;

/** Core pages can never be unpublished, so the first publication needs extra care. */
export const isFirstForCorePage = (page: EditablePage) => page.isSystem && !page.isPublished;

/* --- values in words --- */

const runText = (runs: Run[]) => runs.map((run) => (run.href ? `${run.text} (link: ${run.href})` : run.text)).join("");
const blocksInFull = (blocks: Block[]) =>
  blocks.map((block) => (block.type === "paragraph" ? runText(block.children) : block.items.map((item) => `• ${runText(item)}`).join("\n"))).join("\n");

const isBlocks = (value: unknown): value is Block[] =>
  Array.isArray(value) && value.length > 0 && value.every((block) => block?.type === "paragraph" || block?.type === "list");

function inWords(library: Library, spec: FieldSpec | undefined, value: unknown): string {
  if (isBlocks(value)) return blocksInFull(value);
  if (spec?.kind === "reference" && spec.target && value !== null && value !== undefined) {
    return library.references[spec.target][String(value)] ?? String(value);
  }
  return spec?.kind === "choice" && typeof value === "string" && value ? choiceLabel(value) : valueText(value);
}

/** The field that a location inside one section belongs to. */
function specAt(library: Library, section: Section, keys: string[]): FieldSpec | undefined {
  let spec: FieldSpec | undefined;
  let fields = library.sectionTypes.find((type) => type.key === section.type)?.fields;
  for (const key of keys.filter((part) => !/^\d+$/.test(part))) {
    spec = fields?.find((field) => field.name === key);
    fields = spec?.fields;
  }
  return spec;
}

export type Row = { label: string; text: string };

/** Everything written in one section, so that its wording can be read and approved. */
export function wordsOf(library: Library, section: Section): Row[] {
  const fields = library.sectionTypes.find((type) => type.key === section.type)?.fields ?? [];
  return fields.flatMap((field) => rows(library, field, section.content[field.name], field.label));
}

function rows(library: Library, spec: FieldSpec, value: unknown, label: string): Row[] {
  if (isEmptyValue(value) || value === false) return [];
  if (spec.kind === "items") {
    return (value as Values[]).flatMap((item, n) => {
      const name = `${spec.itemLabel ?? "Item"} ${n + 1}${item.visible === false ? " (hidden)" : ""}`;
      return (spec.fields ?? []).flatMap((field) => rows(library, field, item[field.name], `${name} › ${field.label}`));
    });
  }
  if (spec.kind === "link") {
    const link = value as { label: string; href: string; newTab: boolean };
    return [{ label, text: `${link.label} (${link.href}${link.newTab ? ", new tab" : ""})` }];
  }
  if (spec.kind === "image") {
    const image = value as { illustration: string; alt: string; media?: { id: string; version: number } };
    const name = image.media ? valueText(image.media) : `Built-in artwork: ${image.illustration}`;
    return [{ label, text: image.alt ? `${name}. Alternative text: ${image.alt}` : name }];
  }
  if (spec.kind === "upload") return [{ label, text: valueText((value as Values).media) }];
  if (spec.fields) {
    return spec.fields.flatMap((field) => rows(library, field, (value as Values)[field.name], `${label} › ${field.label}`));
  }
  return [{ label, text: inWords(library, spec, value) }];
}

/* --- comparing two versions --- */

export type Difference = { label: string; before: string | null; after: string | null; note?: string };
export type SectionReport = { section: Section; state: "new" | "changed" | "same"; differences: Difference[] };
export type Report = {
  /** Search text and breadcrumbs. */
  page: Difference[];
  sections: SectionReport[];
  removed: Section[];
  reordered: boolean;
  count: number;
};

function difference(library: Library, document: PageDocument, change: Change, section?: Section): Difference {
  const words = describeChange(library, document, change);
  // Inside a section its own name is not repeated.
  const label = section ? words.slice(words.indexOf(" › ") + 3) : words;
  if (change.kind !== "value") return { label, before: null, after: null };
  const keys = change.path.match(/[^.[\]]+/g) ?? [];
  if (section && keys[2] === "settings") {
    const type = library.sectionTypes.find((item) => item.key === section.type);
    const shown = (value: unknown) => {
      if (keys[3] === "layout") return type?.layouts.find((layout) => layout.key === value)?.label ?? valueText(value);
      if (keys[3] === "tone") return toneLabel(String(value));
      return keys[3] === "spacing" ? choiceLabel(String(value)) : valueText(value);
    };
    return { label: `Design › ${SETTING_LABEL[keys[3]]}`, before: shown(change.before), after: shown(change.after) };
  }
  if (section && keys[2] === "visible") {
    return { label: "Section", before: change.before ? "Shown" : "Hidden", after: change.after ? "Shown" : "Hidden" };
  }
  const spec = section && specAt(library, section, keys.slice(3));
  const [before, after] = [change.before, change.after].map((value) => inWords(library, spec, value));
  return { label, before, after, note: before === after ? "Only the formatting changed (bold, italic or list)." : undefined };
}

/** What `after` changes compared with an earlier version (none: everything is new). */
export function compare(library: Library, before: PageDocument | null, after: PageDocument): Report {
  const changes = before ? changesBetween(before, after).filter((change) => !change.path.endsWith("].wording")) : [];
  const indexOf = (change: Change) => Number(change.path.match(/^sections\[(\d+)\]/)?.[1] ?? -1);
  const sections = after.sections.map((section, n): SectionReport => {
    const own = changes.filter((change) => indexOf(change) === n);
    const isNew = !before || own.some((change) => change.kind === "added" && change.path === `sections[${n}]`);
    return {
      section,
      state: isNew ? "new" : own.length ? "changed" : "same",
      differences: isNew ? [] : own.map((change) => difference(library, after, change, section)),
    };
  });
  const whole = changes.filter((change) => change.path === "sections");
  const page = changes.filter((change) => !change.path.startsWith("sections")).map((change) => difference(library, after, change));
  const removed = whole.filter((change) => change.kind === "deleted").map((change) => change.before as Section);
  const reordered = whole.some((change) => change.kind === "moved");
  return {
    page,
    sections,
    removed,
    reordered,
    count: page.length + sections.filter((item) => item.state !== "same").length + removed.length + (reordered ? 1 : 0),
  };
}
