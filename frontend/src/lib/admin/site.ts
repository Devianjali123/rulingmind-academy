import { adminApi, AdminApiError } from "./api";
import type { ReviewState } from "./cms";
import { applyEdit, getAt, setAt, type EditablePage, type Library, type NamedField, type PageDocument, type Values } from "./editor";
import type { KnownImage } from "./media";

/**
 * The six site-wide areas, without any screen code.
 *
 * An area is edited and compared with the tools of the page editor: each of
 * its parts takes the place of a page section. `asDocument` and `asContent`
 * change between the two forms; only the area's own form is ever sent.
 */

export type AreaKey = "header" | "footer" | "details" | "contact" | "search" | "legal";
export type AreaRow = {
  key: AreaKey;
  title: string;
  description: string;
  superAdminOnly: boolean;
  isSaved: boolean;
  isPublished: boolean;
  hasUnpublishedChanges: boolean;
  reviewState: ReviewState;
  lockVersion: number;
  publishedAt: string | null;
  updatedAt: string | null;
  updatedBy: string | null;
};
export type AreaListRow = AreaRow & { mayEdit: boolean; mayPublish: boolean };
export type AreaReviewRow = AreaRow & {
  submittedAt: string | null;
  submittedBy: string | null;
  note: string;
  comment: string;
  ownChanges: boolean;
};
type Problem = { path: string; message: string };
export type UnpublishedLink = { path: string; title: string | null };
export type PageTexts = { id: number; path: string; title: string; seoTitle: string; seoDescription: string };
export type Area = AreaListRow & {
  /** False until the database step of this stage has been done. */
  setUp: boolean;
  parts: { key: string; label: string; description: string; fields: NamedField[] }[];
  content: Record<string, Values>;
  images: Record<string, KnownImage>;
  checks: { problems: Problem[]; notices: string[]; unpublishedLinks: UnpublishedLink[] };
  review: { state: ReviewState; comment: string; submittedAt: string | null; submittedBy: string | null };
  publishedBy: string | null;
  /** Two-person rule, for the person signed in. */
  approval?: { inReview: boolean; ownChanges: boolean };
  /** Search engines only: the texts of every page. */
  pages?: PageTexts[];
};

const MENUS: AreaKey[] = ["header", "footer"];
export type AreaGroup = "menus" | "settings";
export const groupOf = (key: string): AreaGroup => (MENUS.includes(key as AreaKey) ? "menus" : "settings");
const KEYS: AreaKey[] = ["header", "footer", "details", "contact", "search", "legal"];
/** The area at an address, if it belongs to this part of the menu. */
export const areaIn = (group: AreaGroup, key: string) => KEYS.find((item) => item === key && groupOf(item) === group);
export const areaUrl = (key: string) => `/admin/${groupOf(key)}/${key}`;
export const areaApi = (key: string) => `cms/site/${encodeURIComponent(key)}`;
export const recoveryName = (key: string) => `site-${key}`;

export const asDocument = (parts: Area["parts"], content: Area["content"]): PageDocument => ({
  seo: {},
  breadcrumbs: [],
  sections: parts.map(({ key }) => ({ id: key, type: key, visible: true, wording: "draft", settings: {}, content: content[key] ?? {} })),
});
const asContent = (document: PageDocument) => Object.fromEntries(document.sections.map((section) => [section.id, section.content]));

export const areaLibrary = (parts: Area["parts"]): Library => ({
  sectionTypes: parts.map((part) => ({ ...part, layouts: [], unique: true, locked: true, pageKinds: null })),
  tones: [],
  spacing: [],
  limits: { sections: parts.length },
  seo: { kind: "group", label: "", required: false, help: "", fields: [] },
  breadcrumbs: { kind: "items", label: "", required: false, help: "", fields: [] },
  references: { programme: {}, class: {}, board: {}, subject: {}, testimonial: {} },
});

/** The area in the form of a page, for the shared editor. */
export const asPage = (area: Area): EditablePage => ({
  id: 0,
  path: "",
  kind: "custom",
  isSystem: true,
  sections: [],
  problems: [],
  ...area,
  content: asDocument(area.parts, area.content),
});

/** "menu.items[0].label" on the server is "sections[0].content.items[0].label" in the editor. */
function editorPath(parts: Area["parts"], path: string) {
  const [, key = "", rest = ""] = path.match(/^([A-Za-z]+)(.*)$/) ?? [];
  const index = parts.findIndex((part) => part.key === key);
  return index < 0 ? path : `sections[${index}].content${rest}`;
}

export async function saveArea(area: Pick<Area, "key" | "parts">, lockVersion: number, document: PageDocument) {
  try {
    const answer = await adminApi<{ saved: boolean; area: Area }>(`${areaApi(area.key)}/draft`, {
      method: "PUT",
      body: { lockVersion, content: asContent(document) },
    });
    return { saved: answer.saved, page: asPage(answer.area) };
  } catch (problem) {
    if (!(problem instanceof AdminApiError) || !problem.errors.length) throw problem;
    throw new AdminApiError(problem.status, {
      code: problem.code,
      message: problem.message,
      errors: problem.errors.map((item) => ({ ...item, path: editorPath(area.parts, item.path) })),
    });
  }
}

/* --- "this is official" belongs to the words it was ticked for --- */

const PLACES = ["confirmed", "visible", "id", "onContactPage", "inFooter"];
type Confirmable = Values & { confirmed?: boolean };
const words = (value: Confirmable) => JSON.stringify(Object.entries(value).filter(([name]) => !PLACES.includes(name)));

/** Changing an approved detail takes its approval away. */
export function applyAreaEdit(document: PageDocument, path: string, value: unknown): PageDocument {
  const next = applyEdit(document, path, value);
  const [, parent = "", name = ""] = path.match(/^(.*)\.([A-Za-z]+)$/) ?? [];
  const owner = getAt(next, parent) as Confirmable | undefined;
  return owner?.confirmed === true && !PLACES.includes(name) ? setAt(next, `${parent}.confirmed`, false) : next;
}

/** After combining two people's changes: an approval stays only with words that were approved. */
export function keepHonest(merged: PageDocument, versions: PageDocument[]): PageDocument {
  const approved = new Set<string>();
  const each = (value: unknown, found: (item: Confirmable, path: string) => void, path = ""): void => {
    if (!value || typeof value !== "object") return;
    if ((value as Confirmable).confirmed === true) found(value as Confirmable, path);
    for (const [key, item] of Object.entries(value)) each(item, found, Array.isArray(value) ? `${path}[${key}]` : path ? `${path}.${key}` : key);
  };
  for (const version of versions) each(version, (item) => approved.add(words(item)));
  let result = merged;
  each(merged, (item, path) => {
    if (!approved.has(words(item))) result = setAt(result, `${path}.confirmed`, false);
  });
  return result;
}

/* --- search results --- */

export type SearchSample = PageTexts & { shownTitle: string; shownDescription: string; hidden: boolean; remarks: string[] };
const TITLE_FITS = 60;
const DESCRIPTION_FITS = 160;

/** How each page may look in a search engine, and what could be better. */
export function searchSamples(content: Area["content"], pages: PageTexts[]): SearchSample[] {
  const defaults = content.defaults as { titleEnding?: string; description?: string };
  const single = (content.exceptions?.pages ?? []) as { page: string; visible: boolean; hideFromSearch: boolean }[];
  return pages.map((page) => {
    // The homepage title already names the website.
    const ending = page.path === "/" ? "" : (defaults?.titleEnding ?? "");
    const shownTitle = [page.seoTitle, ending].filter(Boolean).join(" ");
    const shownDescription = page.seoDescription || (defaults?.description ?? "");
    const remarks = [
      !page.seoTitle && "No title",
      shownTitle.length > TITLE_FITS && `Title may be cut off (${shownTitle.length} characters, about ${TITLE_FITS} fit)`,
      !page.seoDescription && (shownDescription ? "Uses the default description" : "No description"),
      shownDescription.length > DESCRIPTION_FITS && `Description may be cut off (${shownDescription.length} characters, about ${DESCRIPTION_FITS} fit)`,
    ].filter((text): text is string => Boolean(text));
    return {
      ...page,
      shownTitle,
      shownDescription,
      hidden: single.some((item) => item.visible && item.page === page.path && item.hideFromSearch),
      remarks,
    };
  });
}
