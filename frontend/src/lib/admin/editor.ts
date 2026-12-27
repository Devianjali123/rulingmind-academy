import type { PageKind, PageRecord } from "./cms";
import { recall, type KnownImage } from "./media";

/**
 * Logic of the page editor, without any screen code: reading and changing
 * values by location, comparing versions, carrying changes over to a newer
 * version, checking values, and the temporary copy kept in the browser.
 *
 * Locations use the same form as the server's error messages, for example
 * "sections[2].content.cards[0].title".
 */

/* --- how the server describes fields --- */

export type FieldSpec = {
  kind:
    | "text"
    | "textarea"
    | "href"
    | "boolean"
    | "choice"
    | "reference"
    | "group"
    | "link"
    | "image"
    | "upload"
    | "items"
    | "richtext";
  label: string;
  required: boolean;
  help: string;
  /** Names something in the website code: shown, never changed. */
  fixed?: boolean;
  /** Typed once for a new item, then read-only (a saved choice value). */
  lockedOnceSet?: boolean;
  maxLength?: number;
  placeholders?: string[];
  choices?: string[];
  defaultValue?: string;
  picker?: "icon" | "illustration";
  target?: ReferenceKind;
  /** Uploads only: "logo" offers only images marked as a logo. */
  purpose?: string;
  itemLabel?: string;
  maxItems?: number;
  fields?: NamedField[];
};
export type NamedField = FieldSpec & { name: string };
/** Shared academic records, and (Stage 5-6) published testimonials. */
export type ReferenceKind = "programme" | "class" | "board" | "subject" | "testimonial";

export type SectionTypeSpec = {
  key: string;
  label: string;
  description: string;
  fields: NamedField[];
  layouts: { key: string; label: string; pageKinds: PageKind[] | null }[];
  /** At most once on a page. */
  unique: boolean;
  /** Belongs to website code (the forms): never added, copied or deleted here. */
  locked: boolean;
  pageKinds: PageKind[] | null;
};
export type Library = {
  sectionTypes: SectionTypeSpec[];
  tones: string[];
  spacing: string[];
  limits: { sections: number };
  seo: FieldSpec;
  breadcrumbs: FieldSpec;
  references: Record<ReferenceKind, Record<string, string>>;
};

/* --- the page document --- */

export type Values = Record<string, unknown>;
export type Item = Values & { id: string; visible: boolean };
export type Section = {
  id: string;
  type: string;
  visible: boolean;
  wording: "approved" | "draft";
  settings: Values;
  content: Values;
};
export type PageDocument = { seo: Values; breadcrumbs: Item[]; sections: Section[] };
export type EditablePage = PageRecord & {
  lockVersion: number;
  content: PageDocument;
  /** Names of the uploaded images on this page. */
  images: Record<string, KnownImage>;
};

export type Run = { text: string; bold?: boolean; italic?: boolean; href?: string };
export type Block = { type: "paragraph"; children: Run[] } | { type: "list"; ordered: boolean; items: Run[][] };
export type LinkValue = { label: string; href: string; newTab: boolean };

/* --- locations --- */

type Key = string | number;

function parse(path: string): Key[] {
  return (path.match(/[^.[\]]+/g) ?? []).map((part) => (/^\d+$/.test(part) ? Number(part) : part));
}

function join(path: string, key: Key) {
  return typeof key === "number" ? `${path}[${key}]` : path ? `${path}.${key}` : key;
}

export function getAt(root: unknown, path: string): unknown {
  return parse(path).reduce<unknown>((value, key) => (value as Record<Key, unknown> | undefined)?.[key], root);
}

/** A copy with one value replaced. Everything else keeps its identity, so only that field redraws. */
export function setAt<T>(root: T, path: string, value: unknown): T {
  const write = (current: unknown, keys: Key[]): unknown => {
    if (!keys.length) return value;
    const [key, ...rest] = keys;
    const copy = (Array.isArray(current) ? [...current] : { ...(current as object) }) as Record<Key, unknown>;
    copy[key] = write(copy[key], rest);
    if (copy[key] === undefined && !Array.isArray(copy)) delete copy[key]; // an image that was taken away
    return copy;
  };
  return write(root, parse(path)) as T;
}

/** The part of the page a location belongs to: "seo", "breadcrumbs" or "sections[2]". */
export function partOf(path: string) {
  return path.match(/^(?:sections\[\d+\]|[a-z]+)/)?.[0] ?? "";
}

/* --- comparing --- */

export function same(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (typeof a !== "object" || typeof b !== "object" || !a || !b) return false;
  if (Array.isArray(a) !== Array.isArray(b)) return false;
  const keys = Object.keys(a);
  return (
    keys.length === Object.keys(b).length &&
    keys.every((key) => Object.hasOwn(b, key) && same((a as Values)[key], (b as Values)[key]))
  );
}

type WithId = Values & { id: string };
/** A list of sections, cards or other items (an empty list counts). */
const isList = (value: unknown): value is WithId[] =>
  Array.isArray(value) && value.every((item) => typeof item?.id === "string");

export type Change = {
  kind: "value" | "added" | "deleted" | "moved";
  /** Location in the changed version. For "deleted" and "moved": the list itself. */
  path: string;
  before: unknown;
  after: unknown;
};

const commonIds = (a: WithId[], b: WithId[]) => a.filter((item) => b.some((other) => other.id === item.id)).map((item) => item.id);

/** Every difference: single values, and sections or cards added, deleted or moved. */
export function changesBetween(before: unknown, after: unknown, path = ""): Change[] {
  if (before === after) return [];
  if (isList(before) && isList(after)) {
    const changes: Change[] = [];
    for (const item of before) if (!after.some((other) => other.id === item.id)) changes.push({ kind: "deleted", path, before: item, after: null });
    after.forEach((item, n) => {
      const old = before.find((other) => other.id === item.id);
      if (old) changes.push(...changesBetween(old, item, join(path, n)));
      else changes.push({ kind: "added", path: join(path, n), before: null, after: item });
    });
    const [was, now] = [commonIds(before, after), commonIds(after, before)];
    if (!same(was, now)) changes.push({ kind: "moved", path, before: was, after: now });
    return changes;
  }
  // An uploaded image is one value: its id and version belong together.
  const picture = path.endsWith(".media");
  if (!picture && before && after && typeof before === "object" && typeof after === "object" && !Array.isArray(before) && !Array.isArray(after)) {
    return [...new Set([...Object.keys(before), ...Object.keys(after)])].flatMap((key) =>
      changesBetween((before as Values)[key], (after as Values)[key], join(path, key)),
    );
  }
  return same(before, after) ? [] : [{ kind: "value", path, before, after }];
}

/** The same place in another version, found by the ids of sections and cards. */
function locate(path: string, from: unknown, to: unknown): string | null {
  let found = "";
  let source = from;
  let target = to;
  for (const key of parse(path)) {
    let there: Key = key;
    if (typeof key === "number") {
      const id = (source as WithId[])[key]?.id;
      there = Array.isArray(target) ? target.findIndex((item) => item?.id === id) : -1;
      if (there === -1) return null;
    }
    if (!target || typeof target !== "object") return null;
    if (there === "media" && !Object.hasOwn(target, there)) return join(found, there); // no image chosen there yet
    if (!Object.hasOwn(target, there)) return null;
    source = (source as Record<Key, unknown>)[key];
    target = (target as Record<Key, unknown>)[there];
    found = join(found, there);
  }
  return found;
}

export type Overlap = { path: string; mine: unknown; theirs: unknown };
export type Merge = {
  document: PageDocument;
  /** My changes that fit (locations in my version). */
  applied: Change[];
  /** Both sides changed the same field: a person has to choose (locations in `document`). */
  overlaps: Overlap[];
  /** My changes that could not be carried over (locations in my version). */
  lost: Change[];
};

/** Deletions, additions and moves come first, so that later locations stay correct. Approval marks come last. */
const step = (change: Change) =>
  change.kind === "value" ? (change.path.endsWith("].wording") ? 4 : 3) : ["deleted", "added", "moved"].indexOf(change.kind);

/**
 * Carry my changes over to a newer version. Nothing is overwritten silently:
 * where both sides changed the same field, the newer version stays in place
 * until a person chooses, and nothing the other person changed is deleted.
 */
export function carryOver(base: PageDocument, mine: PageDocument, latest: PageDocument): Merge {
  const merge: Merge = { document: latest, applied: [], overlaps: [], lost: [] };
  for (const change of changesBetween(base, mine).sort((a, b) => step(a) - step(b))) {
    const keys = parse(change.path);
    const index = change.kind === "added" ? (keys.pop() as number) : -1;
    const path = locate(keys.reduce<string>(join, ""), mine, merge.document);
    if (path === null) {
      merge.lost.push(change);
      continue;
    }
    const theirs = getAt(merge.document, path);
    if (change.kind === "value") {
      if (same(theirs, change.after)) continue;
      if (!same(theirs, change.before)) {
        merge.overlaps.push({ path, mine: change.after, theirs });
        continue;
      }
      merge.document = applyEdit(merge.document, path, change.after);
    } else {
      const list = theirs as WithId[];
      let next = list;
      if (change.kind === "deleted") {
        const item = list.find((other) => other.id === (change.before as WithId).id);
        if (!item) continue;
        if (same(item, change.before)) next = list.filter((other) => other !== item);
      } else if (change.kind === "added") {
        const own = getAt(mine, keys.reduce<string>(join, "")) as WithId[];
        const previous = own.slice(0, index).findLast((item) => list.some((other) => other.id === item.id));
        const at = previous ? list.findIndex((other) => other.id === previous.id) + 1 : 0;
        next = list.toSpliced(at, 0, change.after as WithId);
      } else {
        const [was, now] = [change.before as string[], change.after as string[]];
        const here = list.filter((item) => was.includes(item.id)).map((item) => item.id);
        if (same(here, was.filter((id) => here.includes(id)))) {
          const queue = now.filter((id) => here.includes(id)).map((id) => list.find((item) => item.id === id)!);
          next = list.map((item) => (here.includes(item.id) ? queue.shift()! : item));
        }
      }
      if (next === list) {
        merge.lost.push(change);
        continue;
      }
      merge.document = applyEdit(merge.document, path, next);
    }
    merge.applied.push(change);
  }
  // My approval covers only the words I saw.
  merge.document.sections.forEach((section, n) => {
    const [seen, old] = [mine, latest].map((document) => document.sections.find((item) => item.id === section.id));
    if (section.wording === "approved" && old?.wording !== "approved" && !same(section.content, seen?.content)) {
      merge.document = setAt(merge.document, `sections[${n}].wording`, "draft");
    }
  });
  return merge;
}

/**
 * Change one value. New words in a section are draft wording again, for every
 * role: approval is always a separate, deliberate step.
 */
export function applyEdit(document: PageDocument, path: string, value: unknown): PageDocument {
  const section = path.match(/^(sections\[\d+\])\.content\b/)?.[1];
  const next = tidySections(setAt(document, path, value));
  return section && getAt(next, `${section}.wording`) === "approved" ? setAt(next, `${section}.wording`, "draft") : next;
}

/** The first section has nothing above it to share a band with. */
function tidySections(document: PageDocument): PageDocument {
  return document.sections[0]?.settings.joined ? setAt(document, "sections[0].settings.joined", false) : document;
}

/* --- adding, copying and moving sections and cards --- */

/** Ids are never shown. The random end keeps two people's new cards apart. */
function newId(stem: string) {
  return `${stem.replaceAll("_", "-").slice(0, 30)}-${Math.random().toString(36).slice(2, 8)}`;
}

export function emptyValue(spec: FieldSpec): unknown {
  if (spec.kind === "items" || spec.kind === "richtext") return [];
  if (spec.kind === "boolean") return false;
  if (spec.kind === "choice") return spec.defaultValue ?? "";
  if (spec.kind === "reference") return null;
  if (spec.kind === "upload") return {};
  if (spec.fields) return emptyValues(spec.fields);
  return "";
}
const emptyValues = (fields: NamedField[]): Values => Object.fromEntries(fields.map((field) => [field.name, emptyValue(field)]));

/** True for a card or section that was just added. */
export const isBlank = (fields: NamedField[], values: Values) =>
  fields.every((field) => same(values[field.name], emptyValue(field)));

export const newItem = (spec: FieldSpec): Item => ({
  id: newId((spec.itemLabel ?? "item").toLowerCase().replace(/[^a-z0-9]+/g, "-")),
  visible: true,
  ...emptyValues(spec.fields ?? []),
});
export const copyItem = (item: Item): Item => ({ ...item, id: newId(item.id) });

export const layoutsFor = (type: SectionTypeSpec, kind: PageKind) =>
  type.layouts.filter((layout) => !layout.pageKinds || layout.pageKinds.includes(kind));

export const newSection = (type: SectionTypeSpec, kind: PageKind): Section => ({
  id: newId(type.key),
  type: type.key,
  visible: true,
  wording: "draft",
  settings: { layout: layoutsFor(type, kind)[0]?.key ?? "", tone: "auto", spacing: "auto", anchor: "", joined: false },
  content: emptyValues(type.fields),
});
/** Same content and design. Approval and the link name belong to one section only. */
export const copySection = (section: Section): Section => ({
  ...section,
  id: newId(section.id),
  wording: "draft",
  settings: { ...section.settings, anchor: "" },
});

/** Section types that may be added to this page now. */
export const addableTypes = (library: Library, document: PageDocument, kind: PageKind) =>
  library.sectionTypes.filter(
    (type) =>
      !type.locked &&
      (!type.pageKinds || type.pageKinds.includes(kind)) &&
      !(type.unique && document.sections.some((section) => section.type === type.key)),
  );

export function moved<T>(list: T[], from: number, to: number): T[] {
  const next = list.toSpliced(from, 1);
  next.splice(to, 0, list[from]);
  return next;
}

/** How many links on this page lead to this section. */
export function linksTo(document: PageDocument, section: Section) {
  const anchor = section.settings.anchor;
  return anchor ? JSON.stringify(document).split(`"#${anchor}"`).length - 1 : 0;
}

/* --- words for locations and values --- */

function childSpec(spec: FieldSpec | undefined, name: string): FieldSpec | undefined {
  return spec?.fields?.find((field) => field.name === name);
}

export function sectionName(library: Library, section: Section) {
  const title = section.content.heading || section.content.title;
  const label = library.sectionTypes.find((type) => type.key === section.type)?.label ?? "Section";
  return { title: typeof title === "string" && title ? title : label, label };
}

const TITLE_FIELDS = ["title", "label", "heading", "question", "legend", "text", "rangeLabel"];
const REFERENCE_FIELDS: Record<string, ReferenceKind> = {
  programme: "programme",
  classLevel: "class",
  board: "board",
  subject: "subject",
  testimonial: "testimonial",
};

/** What a card is about, for its heading in the editor. */
export function itemName(library: Library, item: Values): string {
  for (const [name, kind] of Object.entries(REFERENCE_FIELDS)) {
    if (item[name] === undefined || item[name] === null) continue;
    const key = String(item[name]);
    const found = library.references[kind]?.[key];
    if (found) return found;
    // A testimonial that is no longer published, or whose consent was withdrawn (Stage 5-6).
    return kind === "testimonial" ? `${key} (cannot be shown now)` : key;
  }
  const name = TITLE_FIELDS.map((field) => item[field]).find((value) => typeof value === "string" && value);
  return (name as string | undefined) ?? "";
}

const CHOICE_LABEL: Record<string, string> = {
  none: "No status",
  confirmed: "Confirmed",
  awaiting: "Awaiting approval",
  auto: "Automatic",
  2: "2 columns",
  3: "3 columns",
  4: "4 columns",
  whatsapp: "WhatsApp",
  social: "Social account",
  hours: "Opening hours",
};
/** "arrow-right" -> "Arrow right". */
export const choiceLabel = (choice: string) =>
  CHOICE_LABEL[choice] ?? choice.charAt(0).toUpperCase() + choice.slice(1).replaceAll("-", " ");
const TONES: Record<string, string> = { auto: "Automatic", light: "White", muted: "Light grey", navy: "Navy blue" };
export const toneLabel = (tone: string) => TONES[tone] ?? choiceLabel(tone);

export const SETTING_LABEL: Record<string, string> = {
  layout: "Layout",
  tone: "Background",
  spacing: "Space above and below",
  joined: "Joined to the section above",
  anchor: "Link name",
};

/** For example "Page banner › Button 2 › Link address". */
export function describePath(library: Library, document: PageDocument, path: string): string {
  const keys = parse(path);
  const words: string[] = [];
  let spec: FieldSpec | undefined;
  if (keys[0] === "sections" && typeof keys[1] === "number" && document.sections[keys[1]]) {
    const section = document.sections[keys[1]];
    words.push(sectionName(library, section).title);
    const own = { wording: "Wording approval", visible: "Shown or hidden" }[String(keys[2])];
    if (own) return [...words, own].join(" › ");
    if (keys[2] === "settings") return [...words, "Design", SETTING_LABEL[String(keys[3])]].join(" › ");
    const type = library.sectionTypes.find((item) => item.key === section.type);
    spec = type && { kind: "group", label: type.label, required: false, help: "", fields: type.fields };
    keys.splice(0, 3);
  } else if (keys[0] === "seo" || keys[0] === "breadcrumbs") {
    spec = library[keys[0]];
    words.push(spec.label);
    keys.splice(0, 1);
  }
  for (const key of keys) {
    if (spec?.kind === "richtext") break;
    if (typeof key === "number") words[words.length - 1] = `${spec?.itemLabel ?? "Item"} ${key + 1}`;
    else {
      const child = childSpec(spec, key);
      if (child) words.push(child.label);
      else if (key === "visible") words.push("Shown or hidden");
      else if (key === "media") words.push("Image from the Media Library");
      spec = child;
    }
  }
  return words.join(" › ") || "Page";
}

const nameOf = (library: Library, item: unknown) =>
  item && typeof item === "object" && "content" in item ? sectionName(library, item as Section).title : itemName(library, item as Values);

/** One change in words. `document` is the changed version. */
export function describeChange(library: Library, document: PageDocument, change: Change): string {
  if (change.kind === "value") return describePath(library, document, change.path);
  const list = change.path === "sections" ? "Sections" : describePath(library, document, change.path);
  if (change.kind === "added") {
    const name = nameOf(library, change.after);
    return `${list}${list.includes(name) ? "" : ` “${name}”`} (added)`;
  }
  return change.kind === "deleted" ? `${list}: “${nameOf(library, change.before) || "item"}” (deleted)` : `${list} (new order)`;
}

const runsText = (runs: Run[]) => runs.map((run) => run.text).join("");
export const blocksText = (blocks: Block[]) =>
  blocks.map((block) => (block.type === "paragraph" ? runsText(block.children) : block.items.map(runsText).join(", "))).join("\n");

export function valueText(value: unknown): string {
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (Array.isArray(value)) {
    const formatted = value.every((block) => block?.type === "paragraph" || block?.type === "list");
    return (formatted ? blocksText(value as Block[]) : `${value.length} items`) || "(empty)";
  }
  if (value && typeof value === "object" && "version" in value && "id" in value) {
    return `${recall(String(value.id))?.name ?? "An uploaded image"} (version ${value.version})`;
  }
  return value === null || value === undefined || value === "" ? "(empty)" : String(value);
}

/* --- checking values (the server checks everything again) --- */

const SEGMENT = "[a-z0-9]+(?:-[a-z0-9]+)*";
const INTERNAL = new RegExp(`^/(?:${SEGMENT}(?:/${SEGMENT})*)?(?:#[a-z0-9][a-z0-9-]*)?$`);

export function hrefProblem(value: string): string | undefined {
  if (!value) return "Choose or enter a link.";
  if (value.length > 500) return "This link is too long.";
  if (/\s/.test(value)) return "Links cannot contain spaces.";
  if (value.startsWith("/")) {
    if (!INTERNAL.test(value)) return "Website addresses look like /about or /class-10#boards, in lowercase.";
    return /^\/(admin|api|_next)/.test(value) ? "Links to the admin area are not allowed." : undefined;
  }
  if (value.startsWith("#")) return /^#[a-z0-9][a-z0-9-]*$/.test(value) ? undefined : "Use lowercase letters, numbers and - only.";
  if (/^https:\/\//i.test(value)) {
    const url = URL.canParse(value) ? new URL(value) : null;
    if (!url || !url.hostname.includes(".")) return "Enter a complete web address, for example https://www.example.com.";
    return url.username || url.password ? "Web addresses cannot contain a user name or password." : undefined;
  }
  if (/^mailto:/i.test(value)) return /^[^@,?]+@[^@,?]+\.[^@,?]+$/.test(value.slice(7)) ? undefined : "Enter one email address.";
  if (/^tel:/i.test(value)) return /^\+?[0-9]{6,15}$/.test(value.slice(4)) ? undefined : "Enter a phone number, for example +91 and 10 digits.";
  return "Web addresses must start with https://.";
}

const HTML_LIKE = /<\s*[A-Za-z!/?]/;
const NO_HTML = "HTML is not allowed. Use plain text.";

/** Characters as the server counts them (an emoji is one character). */
export const lengthOf = (text: string) => [...text.trim()].length;

/** The problem with one field's own value, if any. */
export function problemWith(spec: FieldSpec, value: unknown): string | undefined {
  if (spec.fixed) return undefined;
  if (spec.kind === "text" || spec.kind === "textarea") {
    const text = String(value ?? "").trim();
    if (!text) return spec.required ? "This is required." : undefined;
    if (spec.maxLength && lengthOf(text) > spec.maxLength) return `Use ${spec.maxLength} characters or fewer.`;
    if (HTML_LIKE.test(text)) return NO_HTML;
    const tokens = spec.placeholders;
    if (tokens?.length && [...text.matchAll(/\{([^{}]*)\}/g)].some((match) => !tokens.includes(match[1]))) {
      return `Use only these placeholders: ${tokens.map((token) => `{${token}}`).join(", ")}.`;
    }
    return undefined;
  }
  if (spec.kind === "href") return value || spec.required ? hrefProblem(String(value ?? "")) : undefined;
  if (spec.kind === "reference") return spec.required && value === null ? "Choose one of the options." : undefined;
  if (spec.kind === "choice") return spec.required && !value ? "Choose one of the options." : undefined;
  if (spec.kind === "richtext") {
    const text = blocksText(value as Block[]);
    if (!text.trim()) return spec.required ? "This is required." : undefined;
    const length = [...text.replaceAll("\n", "")].length;
    if (spec.maxLength && length > spec.maxLength) return `Use ${spec.maxLength} characters or fewer.`;
    return HTML_LIKE.test(text) ? NO_HTML : undefined;
  }
  return undefined;
}

export type Problems = Record<string, string>;

function collect(spec: FieldSpec, value: unknown, path: string, found: Problems) {
  const children = (values: Values, at: string) =>
    spec.fields?.forEach((field) => collect(field, values[field.name], `${at}.${field.name}`, found));
  if (spec.kind === "items") {
    const items = value as Item[];
    if (spec.required && !items.length) found[path] = "Add at least one item.";
    items.forEach((item, n) => children(item, `${path}[${n}]`));
  } else if (spec.kind === "link" && !spec.required && isEmptyValue(value)) return;
  else if (spec.fields) children(value as Values, path);
  else {
    const problem = problemWith(spec, value);
    if (problem) found[path] = problem;
  }
}

export function checkDocument(library: Library, document: PageDocument): Problems {
  const found: Problems = {};
  collect(library.seo, document.seo, "seo", found);
  collect(library.breadcrumbs, document.breadcrumbs, "breadcrumbs", found);
  document.sections.forEach((section, n) => {
    library.sectionTypes
      .find((type) => type.key === section.type)
      ?.fields.forEach((field) => collect(field, section.content[field.name], `sections[${n}].content.${field.name}`, found));
    const anchor = String(section.settings.anchor ?? "");
    const used = document.sections.findIndex((other) => other.settings.anchor === anchor) !== n;
    if (anchor && !/^[a-z][a-z0-9-]{0,39}$/.test(anchor)) {
      found[`sections[${n}].settings.anchor`] = "Start with a letter. Use lowercase letters, numbers and - only (40 at most).";
    } else if (anchor && used) found[`sections[${n}].settings.anchor`] = "Another section of this page already has this link name.";
  });
  return found;
}

/** Nothing filled in. Yes/no values and groups always count as filled in. */
export function isEmptyValue(value: unknown): boolean {
  if (value === "" || value === null || value === undefined) return true;
  if (Array.isArray(value)) return value.length === 0;
  if (typeof value !== "object") return false;
  if ("href" in value && "label" in value) return !value.href && !value.label;
  if (!Object.keys(value).length) return true; // no image chosen
  return "illustration" in value && !value.illustration && !("media" in value && value.media);
}

/* --- temporary copy in this browser --- */

export type Recovery = { savedAt: number; lockVersion: number; base: PageDocument; document: PageDocument };

const PREFIX = "rm-admin:page-recovery:v1:";
const KEEP_MS = 7 * 24 * 60 * 60 * 1000;
/** Per person and page (or site-wide area), so another account on this computer is never offered it. */
const recoveryKey = (userId: number, pageId: number | string) => `${PREFIX}${userId}:${pageId}`;

const looksLikeDocument = (value: unknown): value is PageDocument =>
  Boolean(value) && typeof value === "object" && Array.isArray((value as PageDocument).sections) && "seo" in (value as object);

export function readRecovery(userId: number, pageId: number | string): Recovery | null {
  try {
    for (const key of Object.keys(window.localStorage).filter((name) => name.startsWith(PREFIX))) {
      const copy = JSON.parse(window.localStorage.getItem(key) ?? "null") as Recovery | null;
      const usable = copy && looksLikeDocument(copy.base) && looksLikeDocument(copy.document) && Date.now() - copy.savedAt < KEEP_MS;
      if (!usable) window.localStorage.removeItem(key);
      else if (key === recoveryKey(userId, pageId)) return copy;
    }
  } catch {
    // Storage is blocked or damaged: there is simply nothing to recover.
  }
  return null;
}

/** False when the browser refuses to keep a copy. */
export function writeRecovery(userId: number, pageId: number | string, copy: Omit<Recovery, "savedAt">): boolean {
  try {
    window.localStorage.setItem(recoveryKey(userId, pageId), JSON.stringify({ ...copy, savedAt: Date.now() }));
    return true;
  } catch {
    return false;
  }
}

export function clearRecovery(userId: number, pageId: number | string) {
  try {
    window.localStorage.removeItem(recoveryKey(userId, pageId));
  } catch {
    // Nothing stored.
  }
}
