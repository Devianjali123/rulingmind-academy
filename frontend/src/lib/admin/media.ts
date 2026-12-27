import { mediaUrl, type MediaRef } from "@/lib/cms/document";

import { adminApi, type AdminApiError } from "./api";

/** Media Library data as returned by /api/admin/media/*, and checks made before uploading. */

export type MediaKind = "image" | "logo" | "banner" | "illustration";
export const KIND_LABELS: Record<MediaKind, string> = {
  image: "Image",
  logo: "Logo",
  banner: "Banner",
  illustration: "Illustration",
};
export const KIND_OPTIONS = (Object.keys(KIND_LABELS) as MediaKind[]).map((value) => ({ value, label: KIND_LABELS[value] }));

/** Where a picture came from (decision M1). Empty: uploaded before Stage 5-3, "Source not recorded". */
export type MediaSource = "" | "own_photo" | "staff" | "licensed_stock" | "other";
export const SOURCE_LABELS: Record<Exclude<MediaSource, "">, string> = {
  own_photo: "Own photo",
  staff: "Staff",
  licensed_stock: "Licensed stock",
  other: "Other",
};
export const SOURCE_OPTIONS = (Object.keys(SOURCE_LABELS) as Exclude<MediaSource, "">[]).map((value) => ({
  value,
  label: SOURCE_LABELS[value],
}));
export const sourceLabel = (source: MediaSource) => (source ? SOURCE_LABELS[source] : "Source not recorded");
export const LICENCE_REMINDER_DAYS = 30;
export type MediaVersion = {
  number: number;
  width: number;
  height: number;
  bytes: number;
  storedBytes: number;
  transparent: boolean;
  sourceFormat: "JPEG" | "PNG" | "WEBP";
  showsPeople: boolean;
  uploadedBy: string | null;
  uploadedAt: string;
};
export type MediaImage = {
  id: string;
  name: string;
  kind: MediaKind;
  description: string;
  altText: string;
  folder: { id: number; name: string } | null;
  lockVersion: number;
  createdAt: string;
  updatedAt: string;
  binnedAt: string | null;
  useCount: number;
  current: MediaVersion;
  // Stage 5-3 details (M1, M2), shown from Stage 5-5.
  source: MediaSource;
  sourceRecorded: boolean;
  /** Licensed stock with both the licence details and the evidence recorded. */
  licensed: boolean;
  licenceDetails: string;
  licenceEvidence: string;
  creditLine: string;
  licenceExpires: string | null;
  /** A reminder only: nothing expires or is removed. */
  licenceExpiring: boolean;
  defaultCaption: string;
  testimonialUses: number;
};
type Place = { section: string; version: number };
export type PageUse = {
  type: "page";
  pageId: number;
  title: string;
  path: string;
  lockVersion: number;
  inReview: boolean;
  draft: Place[];
  live: Place[];
};
/** A site-wide area: the website logo or a sharing image. */
export type SiteUse = { type: "site"; area: string; title: string; isLogo: boolean; draft: Place[]; live: Place[] };
/** A testimonial photo: its reference and status only, never the person (Stage 5-3). */
export type TestimonialUse = {
  type: "testimonial";
  reference: string;
  title: string;
  status: "draft" | "in_review" | "published" | "unpublished" | "archived";
  version: number;
  live: boolean;
  withdrawn: boolean;
};
export type MediaUse = PageUse | SiteUse | TestimonialUse;
export type MediaDetail = MediaImage & {
  versions: MediaVersion[];
  uses: MediaUse[];
  /** Every kept version naming the image: page versions and testimonial history entries. */
  olderPageVersions: number;
  /** How many of those are testimonial history entries. */
  olderTestimonialVersions: number;
};
export type MediaFolder = { id: number; name: string; imageCount: number; isEmpty: boolean };
export type MediaList = {
  results: MediaImage[];
  page: number;
  pages: number;
  found: number;
  total: number;
  binCount: number;
  folders: MediaFolder[];
  limits: Limits;
};
export type Limits = { bytes: number; pixels: number };
export const DEFAULT_LIMITS: Limits = { bytes: 5 * 1024 * 1024, pixels: 25_000_000 };
export const FORMAT_LABEL = { JPEG: "JPEG", PNG: "PNG", WEBP: "WebP" } as const;

export type Filters = {
  q: string;
  folder: string;
  kind: string;
  use: string;
  period: string;
  sort: string;
  source: string;
  licence: string;
};
export const NO_FILTERS: Filters = { q: "", folder: "", kind: "", use: "", period: "", sort: "newest", source: "", licence: "" };

export function listPath(filters: Partial<Filters>, page = 1, bin = false) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) if (value && value !== "newest") query.set(key, value);
  if (page > 1) query.set("page", String(page));
  if (bin) query.set("bin", "1");
  return `media${query.size ? `?${query}` : ""}`;
}

export const currentRef = (image: MediaImage): MediaRef => ({ id: image.id, version: image.current.number });
export const currentUrl = (image: MediaImage, size: "thumb" | "medium" | "large" | "full") => mediaUrl(currentRef(image), size);

export function fileSize(bytes: number) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}
export const dimensions = (size: { width: number; height: number }) => `${size.width} × ${size.height}`;
export const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

/* --- names of images that a page uses, for the editor --- */

export type KnownImage = { name: string; altText: string; current: number };
const known = new Map<string, KnownImage>();
export function remember(images: Record<string, KnownImage>) {
  for (const [id, image] of Object.entries(images)) known.set(id, image);
}
export const recall = (id: string) => known.get(id);
export const knownFrom = (image: MediaImage): KnownImage => ({
  name: image.name,
  altText: image.altText,
  current: image.current.number,
});

/* --- before uploading --- */

export const ACCEPT = "image/jpeg,image/png,image/webp";
export const MAX_FILES = 10;

export type Candidate = {
  key: string;
  file: File;
  name: string;
  /** A small copy for the screen; the file itself is not kept open. */
  preview: string | null;
  width: number;
  height: number;
  problem: string | null;
};

/** "class_9-maths.JPG" -> "Class 9 maths". */
function nameFrom(fileName: string) {
  const text = fileName
    .replace(/\.[^.]*$/, "")
    .replace(/[_-]+/g, " ")
    .replace(/[<>]/g, "")
    .replace(/\s+/g, " ")
    .trim();
  return (text.charAt(0).toUpperCase() + text.slice(1)).slice(0, 120) || "Image";
}

const PREVIEW_SIDE = 360;
let counter = 0;

/**
 * Opens a chosen file in the browser only. Nothing is sent. A small copy is
 * drawn and the large picture is released at once, so that ten photos do not
 * fill the memory of a small laptop.
 */
export async function prepare(file: File, limits: Limits): Promise<Candidate> {
  counter += 1;
  const base = { key: `file-${counter}`, file, name: nameFrom(file.name), preview: null, width: 0, height: 0 };
  if (!ACCEPT.split(",").includes(file.type)) {
    const photo = /\.hei[cf]$/i.test(file.name) ? " Save iPhone photos as JPEG first." : "";
    return { ...base, problem: `Only JPEG, PNG and WebP images can be used.${photo}` };
  }
  if (file.size > limits.bytes) {
    return { ...base, problem: `This file is ${fileSize(file.size)}. The limit is ${fileSize(limits.bytes)}.` };
  }
  const url = URL.createObjectURL(file);
  const picture = new Image();
  try {
    picture.src = url;
    await picture.decode();
    const { naturalWidth: width, naturalHeight: height } = picture;
    if (width * height > limits.pixels) {
      const problem = `This image has ${Math.round(width * height / 1e6)} megapixels. The limit is ${limits.pixels / 1e6}.`;
      return { ...base, width, height, problem };
    }
    const scale = Math.min(1, PREVIEW_SIDE / Math.max(width, height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(width * scale));
    canvas.height = Math.max(1, Math.round(height * scale));
    canvas.getContext("2d")?.drawImage(picture, 0, 0, canvas.width, canvas.height);
    return { ...base, width, height, preview: canvas.toDataURL("image/webp", 0.8), problem: null };
  } catch {
    return { ...base, problem: "This file is damaged or is not an image." };
  } finally {
    picture.src = "";
    URL.revokeObjectURL(url);
  }
}

export type Confirmations = { rights: boolean; people: boolean; consent: boolean };
export const NOT_CONFIRMED: Confirmations = { rights: false, people: false, consent: false };
export const isConfirmed = ({ rights, people, consent }: Confirmations) => rights && (!people || consent);

function form(file: File, confirmed: Confirmations, fields: Record<string, string>) {
  const body = new FormData();
  body.set("file", file);
  body.set("rightsConfirmed", String(confirmed.rights));
  body.set("showsPeople", String(confirmed.people));
  body.set("consentConfirmed", String(confirmed.consent));
  for (const [key, value] of Object.entries(fields)) body.set(key, value);
  return body;
}

/** Where an upload came from: the same for every picture of one upload. */
export type SourceDetails = {
  source: MediaSource;
  licenceDetails: string;
  licenceEvidence: string;
  creditLine: string;
  licenceExpires: string;
};
export const NO_SOURCE: SourceDetails = { source: "", licenceDetails: "", licenceEvidence: "", creditLine: "", licenceExpires: "" };
/** What is still missing before uploading, in plain words (Django checks again). */
export function sourceProblems(details: SourceDetails): Partial<Record<keyof SourceDetails, string>> {
  const found: Partial<Record<keyof SourceDetails, string>> = {};
  if (!details.source) found.source = "Choose where the image came from.";
  if (details.source === "licensed_stock") {
    if (!details.licenceDetails.trim()) found.licenceDetails = "Licensed stock needs the licence details.";
    if (!details.licenceEvidence.trim()) found.licenceEvidence = "Licensed stock needs where the licence evidence is kept.";
  }
  return found;
}
export const sourceFields = (details: SourceDetails): Record<string, string> => ({
  source: details.source,
  ...(details.source === "licensed_stock" && {
    licenceDetails: details.licenceDetails.trim(),
    licenceEvidence: details.licenceEvidence.trim(),
  }),
  ...(details.creditLine.trim() && { creditLine: details.creditLine.trim() }),
  ...(details.licenceExpires && { licenceExpires: details.licenceExpires }),
});

export const uploadImage = (file: File, confirmed: Confirmations, fields: Record<string, string>) =>
  adminApi<MediaDetail>("media", { method: "POST", body: form(file, confirmed, fields) });

/* --- changing images --- */

export type Changed = { updatedPages: number; image: MediaDetail };
const pageRows = (pages: PageUse[]) => pages.map((page) => ({ id: page.pageId, lockVersion: page.lockVersion }));

export const replaceImage = (image: MediaDetail, file: File, confirmed: Confirmations, pages: PageUse[]) =>
  adminApi<Changed>(`media/${image.id}/replace`, {
    method: "POST",
    body: form(file, confirmed, { lockVersion: String(image.lockVersion), pages: JSON.stringify(pageRows(pages)) }),
  });

export const chooseVersion = (image: MediaDetail, version: number, pages: PageUse[]) =>
  adminApi<Changed>(`media/${image.id}/versions/${version}/use`, {
    method: "POST",
    body: { lockVersion: image.lockVersion, pages: pageRows(pages) },
  });

export const imageAction = (image: MediaImage, action: "bin" | "restore" | "purge") =>
  adminApi<MediaDetail>(`media/${image.id}/${action}`, { method: "POST", body: { lockVersion: image.lockVersion } });

/** The first message that belongs to a field, or the general one. */
export const messageOf = (problem: AdminApiError) => Object.values(problem.fields)[0]?.[0] ?? problem.message;
