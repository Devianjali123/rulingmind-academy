/**
 * Enquiry management (Stage 4B-5): types and calls for /api/admin/enquiries/.
 *
 * Filters (form, status, assignee, duplicates, dates, sort, page) may sit in
 * the page address: they hold no personal details. A search term never does:
 * it is kept in the screen's memory only and sent in the body of a POST
 * request (owner decision E14). Django checks the role on every request.
 */

import { adminApi } from "@/lib/admin/api";

export type FormKey =
  | "contact"
  | "student_enquiry"
  | "parent_enquiry"
  | "course_enquiry"
  | "class_enquiry"
  | "callback_request";
export type EnquiryStatus = "new" | "in_progress" | "closed";

export type Choice = { value: string; label: string };
export type Staff = { id: number; name: string; email?: string };
export type Split = { total: number; active: number; closed: number };

export type EnquiryOverview = {
  total: number;
  byStatus: { status: EnquiryStatus; label: string; count: number }[];
  /** Both include closed enquiries (owner decision); active = New and In progress. */
  unassigned: Split;
  assignedToMe: Split;
  byForm: { form: FormKey; label: string; count: number }[];
  staff: Staff[];
  forms: Choice[];
  statuses: Choice[];
  retention: { approved: boolean; message: string };
};

/** One list row: no mobile number, email address, message, student name or notes. */
export type EnquiryRow = {
  reference: string;
  form: FormKey;
  formLabel: string;
  name: string;
  studentClass: number | null;
  status: EnquiryStatus;
  statusLabel: string;
  assignedTo: Staff | null;
  receivedAt: string;
  possibleDuplicate: boolean;
  duplicateOf: string | null;
  privacyRequest: boolean;
};

export type EnquiryPage = {
  results: EnquiryRow[];
  page: number;
  pages: number;
  pageSize: number;
  total: number;
  sort: "newest" | "oldest";
};

export type Brief = {
  reference: string;
  formLabel: string;
  status: EnquiryStatus;
  statusLabel: string;
  receivedAt: string;
};

export type PrivacyRequestRecord = {
  id: number;
  status: "unverified" | "verified" | "completed" | "declined";
  statusLabel: string;
  requester: string;
  requesterLabel: string;
  channel: string;
  channelLabel: string;
  sourceReference: string | null;
  reason: string;
  reasonLabel: string;
  note: string;
  recordedBy: string | null;
  recordedAt: string;
  verificationMethod: string | null;
  verificationMethodLabel: string | null;
  verifiedBy: string | null;
  verifiedAt: string | null;
  completedBy: string | null;
  completedAt: string | null;
  correctedFields: string[];
  declineReason: string | null;
  declineReasonLabel: string | null;
  declinedBy: string | null;
  declinedAt: string | null;
};

export type EnquiryDetail = {
  reference: string;
  form: FormKey;
  formLabel: string;
  status: EnquiryStatus;
  statusLabel: string;
  receivedAt: string;
  assignedTo: Staff | null;
  lockVersion: number;
  privacyRequest: boolean;
  /** In the order the form asks for them; `display` is the wording shown when it was sent. */
  fields: { key: string; label: string; value: string | number | boolean; display: string | null }[];
  /**
   * Answers to the form's additional fields (Form Field Manager), with the label, type and
   * required flag saved with each answer. An emptied answer was emptied by a privacy request.
   */
  additionalAnswers: {
    field: string;
    label: string;
    type: string;
    required: boolean;
    value: string | number | null;
    choiceLabel: string;
    emptied: boolean;
  }[];
  record: {
    formVersion: string;
    privacyNoticeVersion: string;
    privacyAcknowledgedAt: string;
    /** Student Enquiry only: a recorded tick-box, NOT verified consent. */
    guardianConfirmed: boolean | null;
    /** The published field list it was sent with ("" = the form as built in code). */
    fieldSet: string;
  };
  duplicates: {
    duplicateOf: Brief | null;
    markedDuplicates: Brief[];
    possible: (Brief & { matchedOn: ("mobile" | "email")[] })[];
    possibleTotal: number;
  };
  notes: { id: number; author: string | null; createdAt: string; body: string }[];
  history: {
    kind: string;
    label: string;
    from: string;
    to: string;
    fields: string[];
    actor: string | null;
    occurredAt: string;
  }[];
  privacy: {
    requests: PrivacyRequestRecord[];
    hasOpenRequest: boolean;
    /** `emptyOnly`: an optional additional answer, which may only be emptied. */
    correctable: { field: string; label: string; required: boolean; emptyOnly?: boolean }[];
    verificationMethods: Choice[];
    choices: { requester: Choice[]; channel: Choice[]; reason: Choice[]; declineReason: Choice[] };
    retention: string;
  };
};

export const FILTER_NAMES = ["form", "status", "assigned", "duplicates", "from", "to", "sort", "page"] as const;
export type FilterName = (typeof FILTER_NAMES)[number];
export type Filters = Record<FilterName, string>;
export const NO_FILTERS = Object.fromEntries(FILTER_NAMES.map((name) => [name, ""])) as Filters;

/** The filters that the server should receive (empty ones left out). */
export function filterBody(filters: Filters): Record<string, string | number> {
  const body: Record<string, string | number> = {};
  for (const name of FILTER_NAMES) {
    const value = filters[name];
    if (!value) continue;
    body[name] = name === "page" ? Number(value) || 1 : value;
  }
  return body;
}

export function loadOverview() {
  return adminApi<EnquiryOverview>("enquiries/overview/");
}

/**
 * The list. Without a search term it is a GET with the filters in the query;
 * with one, a POST to search/ with everything in the body, so the term never
 * reaches an address, a server log line or the browser history.
 */
export function loadList(filters: Filters, search: string) {
  const body = filterBody(filters);
  if (search) return adminApi<EnquiryPage>("enquiries/search/", { method: "POST", body: { ...body, q: search } });
  const query = new URLSearchParams(Object.entries(body).map(([k, v]) => [k, String(v)])).toString();
  return adminApi<EnquiryPage>(query ? `enquiries/?${query}` : "enquiries/");
}

/** Opening an enquiry is recorded in the audit log (reference only). */
export function loadEnquiry(reference: string) {
  return adminApi<EnquiryDetail>(`enquiries/${encodeURIComponent(reference)}/`);
}

export const REFERENCE_PATTERN = /^[A-Z]{3}-[A-Z2-9]{8}$/;

export const STATUS_LABELS: Record<string, string> = { new: "New", in_progress: "In progress", closed: "Closed" };
export const STATUS_TONE = { new: "gold", in_progress: "navy", closed: "slate" } as const;
export const PRIVACY_TONE = { unverified: "gold", verified: "navy", completed: "green", declined: "slate" } as const;
export const METHOD_LABELS: Record<string, string> = {
  email_on_record: "Reply received from the email address on the enquiry",
  mobile_on_record: "Confirmed through the mobile number on the enquiry",
};
export const FIELD_NAMES: Record<string, string> = {
  name: "name",
  mobile: "mobile number",
  email: "email address",
  student_name: "student name",
  status: "status",
  assigned_to: "assigned staff member",
  duplicate_of: "duplicate mark",
  notes: "notes",
};

/* --- Actions (Stage 4B-6). Each answers with the enquiry's new detail. ---------------------- */

const post = (reference: string, path: string, body: Record<string, unknown>) =>
  adminApi<EnquiryDetail>(`enquiries/${encodeURIComponent(reference)}/${path}`, { method: "POST", body });

export const NOTE_MAX = 2000;
export const PRIVACY_NOTE_MAX = 500;

export function changeStatus(reference: string, status: EnquiryStatus, lockVersion: number) {
  return post(reference, "status/", { status, lockVersion });
}

/** `assignee` null removes the assignment. */
export function changeAssignee(reference: string, assignee: number | null, lockVersion: number) {
  return post(reference, "assignee/", { assignee, lockVersion });
}

/** Notes are add-only: there is no call to edit or remove one. */
export function addNote(reference: string, body: string) {
  return post(reference, "notes/", { body });
}

/** `duplicateOf` null clears the mark. */
export function changeDuplicate(reference: string, duplicateOf: string | null, lockVersion: number) {
  return post(reference, "duplicate/", { duplicateOf, lockVersion });
}

export type NewPrivacyRequest = {
  requester: string;
  channel: string;
  sourceReference?: string;
  reason: string;
  note: string;
};

export function recordPrivacyRequest(reference: string, request: NewPrivacyRequest) {
  return post(reference, "privacy-requests/", request);
}

export function verifyPrivacyRequest(reference: string, id: number, method: string) {
  return post(reference, `privacy-requests/${id}/verify/`, { method });
}

export function declinePrivacyRequest(reference: string, id: number, reason: string) {
  return post(reference, `privacy-requests/${id}/decline/`, { reason });
}

/**
 * Applies a verified correction. Only changed fields are sent; the server
 * overwrites them and keeps the old values nowhere (decision P10).
 */
export function applyCorrection(reference: string, id: number, changes: Record<string, string>, lockVersion: number) {
  return post(reference, `privacy-requests/${id}/apply/`, { changes, lockVersion });
}
