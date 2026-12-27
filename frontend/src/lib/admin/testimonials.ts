/**
 * Testimonials (Stage 5-4 screens): types and calls for /api/admin/testimonials/.
 *
 * Filters may sit in the page address (no personal details). A search term
 * never does: it is kept in memory and sent in a POST body. Django checks the
 * role, the two-person rule, consent, the T8 claim review and the version on
 * every request; the screens only explain and prevent mistakes.
 */

import { adminApi } from "@/lib/admin/api";

export type TestimonialStatus = "draft" | "in_review" | "published" | "unpublished" | "archived";
export type Choice = { value: string; label: string };
export type PhotoRef = { id: string; version: number };

export type TestimonialOverview = {
  counts: Record<TestimonialStatus, number> & {
    total: number;
    consentIncomplete: number;
    consentWithdrawn: number;
    reviewDue: number;
  };
  programmes: { key: string; name: string }[];
  choices: {
    status: Choice[];
    nameDisplay: Choice[];
    personRole: Choice[];
    consentGivenBy: Choice[];
    consentMethod: Choice[];
  };
  limits: { textMax: number; reviewReminderDays: number };
  permissions: { edit: boolean; publish: boolean; withdrawConsent: boolean; seePrivateConsent: boolean };
  notice: string;
};

/** One list row: no wording and no consent details. */
export type TestimonialRow = {
  reference: string;
  displayName: string;
  personRole: string;
  classNumber: number | null;
  programme: string | null;
  status: TestimonialStatus;
  subjectIsMinor: boolean;
  consentComplete: boolean;
  consentWithdrawn: boolean;
  reviewDue: boolean;
  hasPhoto: boolean;
  possibleClaim: boolean;
  updatedAt: string;
};

export type TestimonialPage = { results: TestimonialRow[]; count: number; page: number; pages: number; pageSize: number };

export type Preview = { displayName: string; caption: string; text: string };

export type Workflow = {
  canEdit: boolean;
  canEditReviewDate: boolean;
  canSubmit: boolean;
  canReturn: boolean;
  canPublish: boolean;
  canUnpublish: boolean;
  canArchive: boolean;
  canRestore: boolean;
  canWithdrawConsent: boolean;
  ownChanges: boolean;
  waitingForAnotherPerson: boolean;
};

export type Photo = PhotoRef & {
  name: string | null;
  altText: string;
  width: number | null;
  height: number | null;
  inBin: boolean;
  files: { square: string; squareSmall: string; original: string };
};

export type Consent = {
  subjectIsMinor: boolean;
  givenBy: string;
  /** null when the role may not see it (Viewer). */
  giverName: string | null;
  date: string | null;
  method: string;
  proofReference: string | null;
  scope: string;
  reviewDate: string | null;
  reviewDue: boolean;
  complete: boolean;
  missing: string[];
  privateDetailsHidden: boolean;
  withdrawn: { at: string; by: string | null; note: string | null } | null;
};

export type TestimonialDetail = {
  reference: string;
  status: TestimonialStatus;
  lockVersion: number;
  personName: string;
  nameDisplay: string;
  displayLabel: string;
  personRole: string;
  classNumber: number | null;
  programme: { key: string; name: string } | null;
  text: string;
  photo: Photo | null;
  textLength: number;
  originalText: string | null;
  wordingLocked: boolean;
  claims: string[];
  claimsWarning: string | null;
  publishNeeds: { confirmNoClaims: boolean; claimReviewReason: boolean };
  consent: Consent;
  preview: Preview;
  workflow: Workflow;
  createdAt: string;
  createdBy: string | null;
  updatedAt: string;
  publishedAt: string | null;
  publishedBy: string | null;
};

export type Snapshot = Record<string, unknown>;

export type HistoryEntry = {
  number: number;
  action: string;
  actionLabel: string;
  at: string;
  by: string | null;
  note: string;
  personApprovedWording: boolean;
  claimsConfirmed: boolean;
  claimsFlagged: boolean;
  claimReviewReason: string;
  snapshot: Snapshot;
  restorable: boolean;
};

export type TestimonialHistory = { reference: string; lockVersion: number; entries: HistoryEntry[] };

export type PreviewResult = {
  preview: Preview;
  textLength: number;
  textMax: number;
  claims: string[];
  claimsWarning: string | null;
  problems: Record<string, string[]>;
};

/* --- Labels -------------------------------------------------------------------------------- */

export const STATUS_LABELS: Record<TestimonialStatus, string> = {
  draft: "Draft",
  in_review: "In review",
  published: "Published",
  unpublished: "Unpublished",
  archived: "Archived",
};
export const STATUS_TONE = {
  draft: "slate",
  in_review: "gold",
  published: "green",
  unpublished: "navy",
  archived: "slate",
} as const;

/** Field names as staff know them (also used for the history comparison). */
export const FIELD_LABELS: Record<string, string> = {
  personName: "Person's name",
  nameDisplay: "Name shown as",
  displayLabel: "Anonymous label",
  personRole: "Role",
  classNumber: "Class",
  programme: "Programme",
  text: "Wording",
  photo: "Photo",
  subjectIsMinor: "Under 18",
  consentGivenBy: "Consent given by",
  consentGiverName: "Name of the person who gave consent",
  consentDate: "Consent date",
  consentMethod: "Consent method",
  consentProofReference: "Where the proof is kept",
  consentScope: "Consent scope",
  consentReviewDate: "Consent review date (reminder only)",
  consentWithdrawn: "Consent withdrawn",
  status: "Status",
  wordingNote: "Correction note",
  personApprovedWording: "Person's approval",
  confirmNoClaims: "Confirmation",
  claimReviewReason: "Reason",
  note: "Note",
  lockVersion: "Version",
  unknown: "Request",
};

export const CLAIMS_WARNING = "Possible marks, ranks or achievement claim — review required.";

/* --- Filters ------------------------------------------------------------------------------- */

export const FILTER_NAMES = ["status", "role", "class", "programme", "consent", "minor", "review", "sort", "page"] as const;
export type FilterName = (typeof FILTER_NAMES)[number];
export type Filters = Record<FilterName, string>;
export const NO_FILTERS = Object.fromEntries(FILTER_NAMES.map((name) => [name, ""])) as Filters;

export function filterBody(filters: Filters): Record<string, string | number> {
  const body: Record<string, string | number> = {};
  for (const name of FILTER_NAMES) {
    const value = filters[name];
    if (value) body[name] = name === "page" ? Number(value) || 1 : value;
  }
  return body;
}

export const REFERENCE_PATTERN = /^TST-[A-HJ-NP-Z2-9]{8}$/;

/* --- Calls --------------------------------------------------------------------------------- */

const one = (reference: string, path = "") => `testimonials/${encodeURIComponent(reference)}/${path}`;

export function loadOverview() {
  return adminApi<TestimonialOverview>("testimonials/overview/");
}

/** GET with filters only; with a search term, a POST so the term never reaches an address. */
export function loadList(filters: Filters, search: string) {
  const body = filterBody(filters);
  if (search) return adminApi<TestimonialPage>("testimonials/search/", { method: "POST", body: { ...body, q: search } });
  const query = new URLSearchParams(Object.entries(body).map(([k, v]) => [k, String(v)])).toString();
  return adminApi<TestimonialPage>(query ? `testimonials/?${query}` : "testimonials/");
}

export function loadTestimonial(reference: string) {
  return adminApi<TestimonialDetail>(one(reference));
}

export function loadHistory(reference: string) {
  return adminApi<TestimonialHistory>(one(reference, "history/"));
}

export function previewTestimonial(fields: Record<string, unknown>) {
  return adminApi<PreviewResult>("testimonials/preview/", { method: "POST", body: fields });
}

export function createTestimonial(fields: Record<string, unknown>) {
  return adminApi<TestimonialDetail>("testimonials/create/", { method: "POST", body: fields });
}

const post = (reference: string, path: string, body: Record<string, unknown>) =>
  adminApi<TestimonialDetail>(one(reference, path), { method: "POST", body });

export const editTestimonial = (reference: string, body: Record<string, unknown>) => post(reference, "edit/", body);
export const submitForReview = (reference: string, lockVersion: number) => post(reference, "submit/", { lockVersion });
export const returnToDraft = (reference: string, lockVersion: number, note: string) =>
  post(reference, "return/", { lockVersion, note });
export const publishTestimonial = (reference: string, lockVersion: number, claimReviewReason: string) =>
  post(reference, "publish/", { lockVersion, confirmNoClaims: true, claimReviewReason });
export const unpublishTestimonial = (reference: string, lockVersion: number, note: string) =>
  post(reference, "unpublish/", { lockVersion, note });
export const archiveTestimonial = (reference: string, lockVersion: number, note: string) =>
  post(reference, "archive/", { lockVersion, note });
export const restoreTestimonial = (reference: string, lockVersion: number) => post(reference, "restore/", { lockVersion });
/** Needs no version: someone else's edit can never block a withdrawal (owner decision). */
export const withdrawConsent = (reference: string, note: string) => post(reference, "withdraw-consent/", { note });
export const restoreRevision = (reference: string, number: number, body: Record<string, unknown>) =>
  post(reference, `history/${number}/restore/`, body);

export const NOTE_MAX = 500;
export const WITHDRAWAL_NOTE_MAX = 300;
