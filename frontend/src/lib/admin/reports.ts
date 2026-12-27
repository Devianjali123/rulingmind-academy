"use client";

import { useCallback, useEffect, useState } from "react";

import { adminApi, AdminApiError } from "./api";

/**
 * Reports and analytics (read-only). The server decides who may open each
 * report and checks it on every request; this file only describes the
 * answers. R9 (testimonials and consent) came with Stage 5-6; an enquiry
 * report does not exist yet.
 */

export type ReportKey =
  | "academic-completeness"
  | "class-offer"
  | "programmes-courses"
  | "batches-fees"
  | "publishing"
  | "media"
  | "testimonials-consent"
  | "admin-activity";

export type ReportListItem = { key: ReportKey; title: string; description: string };

export const REPORT_GROUPS: { label: string; description: string; keys: ReportKey[] }[] = [
  {
    label: "Academic records",
    description: "Classes 6–12, their boards and subjects, courses, batches and fees.",
    keys: ["academic-completeness", "class-offer", "programmes-courses", "batches-fees"],
  },
  {
    label: "Website",
    description: "Pages, settings, review and images.",
    keys: ["publishing", "media"],
  },
  {
    label: "Testimonials",
    description: "Testimonials, consent and what publishing still needs. Counts and references only.",
    keys: ["testimonials-consent"],
  },
  {
    label: "Administration",
    description: "What was done in the Admin Console.",
    keys: ["admin-activity"],
  },
];

export const REPORT_KEYS = REPORT_GROUPS.flatMap((group) => group.keys);

export function isReportKey(value: string): value is ReportKey {
  return (REPORT_KEYS as string[]).includes(value);
}

/** Loading, answer, or the reason there is none (status 403: not allowed). */
export type Loaded<T> = { data: T | null; error: AdminApiError | null; loading: boolean; reload: () => void };

export function useReportApi<T>(path: string | null): Loaded<T> {
  const [round, setRound] = useState(0);
  const reload = useCallback(() => setRound((n) => n + 1), []);
  const [state, setState] = useState<{ key: string; data: T | null; error: AdminApiError | null }>({
    key: "",
    data: null,
    error: null,
  });
  const key = `${path}#${round}`;
  useEffect(() => {
    if (path === null) return;
    let alive = true;
    adminApi<T>(path)
      .then((data) => alive && setState({ key, data, error: null }))
      .catch((problem) => {
        const error =
          problem instanceof AdminApiError ? problem : new AdminApiError(0, { message: "This report could not be loaded." });
        if (alive) setState({ key, data: null, error });
      });
    return () => {
      alive = false;
    };
  }, [path, key]);
  const current = state.key === key;
  return {
    data: current ? state.data : null,
    error: current ? state.error : null,
    loading: path !== null && !current,
    reload,
  };
}

/* --- The parts of the R-1 answers that the dashboard uses ------------------- */

export type ItemState = "entered" | "partly" | "not_entered" | "no_place";

export type CompletenessReport = {
  classes: {
    number: number;
    name: string;
    isRecorded: boolean;
    summary: { entered: number; partly: number; notEntered: number; counted: number; nothingEntered: boolean };
  }[];
};

export type OfferStatus = "available" | "planned" | "paused" | "not_offered" | "not_entered";

export type ClassOfferReport = {
  totals: { boards: Partial<Record<OfferStatus, number>>; subjects: Partial<Record<OfferStatus, number>> };
  boardsEntered: number;
  subjectsEntered: number;
};

export type ProgrammesReport = {
  counts: { programmes: number; courses: number; shown: number; active: number; hidden: number; withoutSubjects: number };
  classesWithoutProgramme: number[];
};

export type BatchesFeesReport = {
  counts: {
    batches: number;
    publishedBatches: number;
    privateBatches: number;
    fees: number;
    approvedFees: number;
    privateFees: number;
  };
};

export type MediaReport = {
  counts: {
    total: number;
    images: number;
    logos: number;
    used: number;
    unused: number;
    binned: number;
    missingAlt: number;
    showsPeople: number;
    storageBytes: number;
  };
};

export const OFFER_LABELS: Record<Exclude<OfferStatus, "not_entered">, string> = {
  available: "Available",
  planned: "Planned",
  paused: "Paused",
  not_offered: "Not offered",
};

export function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} bytes`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/* --- Full answers of the academic reports (Stage R-3 screens) ----------------- */

/** Every report answer carries the filters that the server actually applied. */
export type ReportAnswer = { key: ReportKey; title: string; generatedAt: string; filters: Record<string, string | number> };

export type CompletenessItem = {
  key: string;
  label: string;
  state: ItemState;
  detail: Record<string, unknown>;
};

export type CompletenessFull = ReportAnswer & {
  classes: (CompletenessReport["classes"][number] & { items: CompletenessItem[] })[];
};

export type OfferChoice = { id: number; name: string; isActive: boolean; status: OfferStatus };
export type OfferCombination = { boardId: number; board: string; subjectId: number; subject: string; status: OfferStatus };
type StatusCounts = Partial<Record<OfferStatus, number>>;

export type ClassOfferFull = ReportAnswer &
  ClassOfferReport & {
    classes: {
      number: number;
      name: string;
      isRecorded: boolean;
      boards: OfferChoice[];
      subjects: OfferChoice[];
      combinations: OfferCombination[];
      counts: { boards: StatusCounts; subjects: StatusCounts; combinations: StatusCounts };
    }[];
    totals: ClassOfferReport["totals"] & { combinations: StatusCounts };
  };

export type ProgrammesFull = ReportAnswer &
  ProgrammesReport & {
    programmes: { id: number; name: string; key: string; isActive: boolean; classes: number[]; courses: number }[];
    courses: {
      id: number;
      name: string;
      key: string;
      isActive: boolean;
      classes: number[];
      boards: string[];
      subjects: string[];
      combinations: number;
      batches: number;
      publishedBatches: number;
      fees: number;
      approvedFees: number;
    }[];
  };

export type BatchStatus = "planned" | "open" | "full" | "closed";
export type FeePeriod = "one_time" | "monthly" | "quarterly" | "term" | "annual";

export type BatchesFeesFull = ReportAnswer & {
  counts: BatchesFeesReport["counts"] & {
    batchesByStatus: Partial<Record<BatchStatus, number>>;
    feesByPeriod: Partial<Record<FeePeriod, number>>;
  };
  batches: {
    id: number;
    name: string;
    course: string;
    courseId: number;
    academicYear: string;
    deliveryMode: string | null;
    status: BatchStatus;
    isPublished: boolean;
    isActive: boolean;
    startsOn: string | null;
    endsOn: string | null;
    capacity: number | null;
    daysEntered: boolean;
    fees: number;
  }[];
  fees: {
    id: number;
    label: string;
    linkedTo: { type: "course" | "batch"; id: number; name: string };
    amount: string;
    currency: string;
    period: FeePeriod;
    isApproved: boolean;
    isActive: boolean;
  }[];
};

/* --- Words for the values the server sends (display only) -------------------- */

export const ITEM_LABELS: Record<ItemState, string> = {
  entered: "Entered",
  partly: "Partly entered",
  not_entered: "Not entered yet",
  no_place: "No place to record this yet",
};

export const OFFER_STATUS_LABELS: Record<OfferStatus, string> = { ...OFFER_LABELS, not_entered: "Not entered yet" };

export const COURSE_STATUS_LABELS = { active: "Shown", hidden: "Hidden" } as const;

export const BATCH_STATUS_LABELS: Record<BatchStatus, string> = {
  planned: "Planned",
  open: "Open for enquiries",
  full: "Full",
  closed: "Closed",
};

export const BATCH_FEE_FILTER_LABELS: Record<BatchStatus | "public" | "private", string> = {
  ...BATCH_STATUS_LABELS,
  public: "Published batches and approved fees",
  private: "Private (not published or not approved)",
};

export const PERIOD_LABELS: Record<FeePeriod, string> = {
  one_time: "One time",
  monthly: "Per month",
  quarterly: "Per quarter",
  term: "Per term",
  annual: "Per year",
};

/** An amount exactly as entered, written the Indian way (no rounding). */
export function formatAmount(amount: string, currency: string) {
  const [whole, part] = amount.split(".");
  const grouped = Number(whole).toLocaleString("en-IN");
  return `${currency === "INR" ? "₹" : `${currency} `}${grouped}${part ? `.${part}` : ""}`;
}

/* --- Publishing, media and admin activity (Stage R-4 screens) --------------------- */

export type Series = { size: "day" | "week" | "month"; points: { start: string; count: number }[] };

export type PageState = "published" | "draft" | "unpublished_changes" | "in_review" | "changes_requested";

export type PublishingFull = ReportAnswer & {
  pages: {
    id: number;
    title: string;
    path: string;
    kind: string;
    classNumber: number | null;
    isSystem: boolean;
    states: PageState[];
    publishedAt: string | null;
    submittedAt: string | null;
    submittedBy: string | null;
    waitingDays: number | null;
  }[];
  areas: {
    key: string;
    title: string;
    isSaved: boolean;
    states: PageState[];
    submittedAt: string | null;
    submittedBy: string | null;
    waitingDays: number | null;
  }[];
  counts: {
    pages: number;
    byState: Record<PageState, number>;
    byKind: Record<string, number>;
    areas: number;
    areasByState: Record<PageState, number>;
  };
  waiting: {
    type: "page" | "site";
    id?: number;
    key?: string;
    title: string;
    submittedAt: string | null;
    submittedBy: string | null;
    waitingDays: number | null;
  }[];
  activity: { action: string; label: string; count: number; denied: number }[];
  published: Series;
  submitted: Series;
};

export type MediaState = "used" | "unused" | "binned" | "missing_alt" | "shows_people";

export type MediaFull = ReportAnswer & {
  counts: MediaReport["counts"] & { currentBytes: number };
  images: {
    uid: string;
    name: string;
    kind: "image" | "logo";
    folder: string | null;
    states: MediaState[];
    uses: number;
    bytes: number | null;
    width: number | null;
    height: number | null;
    uploadedAt: string;
    binnedAt: string | null;
  }[];
  shown: number;
  matching: number;
};

export type Outcome = "success" | "failure" | "denied";

export type ActivityFull = ReportAnswer & {
  scope: "all" | "own";
  counts: { events: number } & Record<Outcome, number>;
  security: { signInFailed: number; lockedOut: number; mfaFailed: number; accessDenied: number; sessionsEnded: number };
  byAction: { action: string; label: string; count: number; denied: number; failed: number }[];
  series: Series;
  byPerson?: {
    id: number | null;
    email: string | null;
    role: string | null;
    isActive: boolean;
    count: number;
    denied: number;
    lastAt: string | null;
  }[];
};

export const PAGE_STATE_LABELS: Record<PageState, string> = {
  published: "Published",
  draft: "Not published yet",
  unpublished_changes: "Unpublished changes",
  in_review: "Waiting for review",
  changes_requested: "Changes requested",
};

export const MEDIA_STATE_LABELS: Record<MediaState, string> = {
  used: "Used",
  unused: "Not used anywhere",
  binned: "In the recycle bin",
  missing_alt: "Missing a description",
  shows_people: "Shows people",
};

/* --- R9: testimonials and consent (Stage 5-6) ------------------------------------- */

export type TestimonialStatusKey = "draft" | "in_review" | "published" | "unpublished" | "archived";
export type TestimonialFlag =
  | "consent_complete"
  | "consent_incomplete"
  | "consent_withdrawn"
  | "review_due"
  | "possible_claim"
  | "has_photo"
  | "on_pages";
export type TestimonialRequirement =
  | "consentGivenBy"
  | "consentGiverName"
  | "consentDate"
  | "consentMethod"
  | "consentProofReference"
  | "consentScope"
  | "guardianConsent"
  | "claimExplanation";
export type TestimonialPhotoState = "shown" | "not_shown" | "protected" | "problem";

/** No names, words or consent details: references and flags only. */
export type TestimonialsFull = ReportAnswer & {
  counts: {
    total: number;
    byStatus: Record<TestimonialStatusKey, number>;
    consentComplete: number;
    consentIncomplete: number;
    consentWithdrawn: number;
    reviewDue: number;
    reviewOverdue: number;
    possibleClaims: number;
    photos: { total: number; shown: number; notShown: number; protected: number; problem: number };
    notYetPublished: number;
    readyToPublish: number;
    missing: Record<TestimonialRequirement, number>;
    pages: { testimonialsOnPages: number; onLivePages: number; onPagesNotShown: number };
  };
  reviewReminderDays: number;
  testimonials: {
    reference: string;
    status: TestimonialStatusKey;
    states: (TestimonialStatusKey | TestimonialFlag)[];
    reviewOverdue: boolean;
    photo: TestimonialPhotoState | null;
    missing: TestimonialRequirement[];
    pages: number;
    livePages: number;
    shownNow: boolean;
    updatedAt: string;
  }[];
  shown: number;
  matching: number;
};

export const TESTIMONIAL_STATUS_LABELS: Record<TestimonialStatusKey, string> = {
  draft: "Draft",
  in_review: "In review",
  published: "Published",
  unpublished: "Unpublished",
  archived: "Archived",
};

/** The status filter of R9: a status, or one of the flags. */
export const TESTIMONIAL_FILTER_LABELS: Record<TestimonialStatusKey | TestimonialFlag, string> = {
  ...TESTIMONIAL_STATUS_LABELS,
  consent_complete: "Consent complete",
  consent_incomplete: "Consent incomplete",
  consent_withdrawn: "Consent withdrawn",
  review_due: "Consent review due",
  possible_claim: "Possible claim (check)",
  has_photo: "Has a photo",
  on_pages: "On website pages",
};

export const REQUIREMENT_LABELS: Record<TestimonialRequirement, string> = {
  consentGivenBy: "Who gave consent",
  consentGiverName: "Name of the person who gave consent",
  consentDate: "Consent date",
  consentMethod: "Consent method",
  consentProofReference: "Where the proof is kept",
  consentScope: "Consent scope",
  guardianConsent: "Parent or guardian consent (under 18)",
  claimExplanation: "Explanation of a possible claim, when publishing",
};

export const PHOTO_STATE_LABELS: Record<TestimonialPhotoState, string> = {
  shown: "Shown",
  not_shown: "Not shown (not published)",
  protected: "Protected (never shown again)",
  problem: "Left out (no longer acceptable)",
};

export const OUTCOME_LABELS: Record<Outcome, string> = { success: "Success", failure: "Failed", denied: "Denied" };

/* --- Exports: CSV and the print view (Stage R-5) ------------------------------------ */

/** The print view: the same table as the CSV file, prepared (and recorded) by the server. */
export type PrintAnswer = {
  key: ReportKey;
  title: string;
  description: string;
  generatedAt: string;
  filters: Record<string, string | number>;
  filterWords: { name: string; value: string }[];
  scope: "all" | "own" | null;
  head: string[];
  rows: (string | number)[][];
  rowCount: number;
  limit: number;
};

/** The most rows one export may have (the server refuses more). */
export const EXPORT_LIMIT = 5000;
