"use client";

import { useCallback, useEffect, useState } from "react";

import { adminApi, AdminApiError } from "./api";

/** Website CMS data as returned by /api/admin/cms/*. */
export type PageKind = "home" | "standard" | "class" | "board" | "subject" | "form" | "legal" | "custom";
export type ReviewState = "none" | "in_review" | "changes_requested";

export type PageRow = {
  id: number;
  path: string;
  kind: PageKind;
  title: string;
  isSystem: boolean;
  isPublished: boolean;
  hasUnpublishedChanges: boolean;
  reviewState: ReviewState;
  lockVersion: number;
  publishedAt: string | null;
  updatedAt: string | null;
  /** null until a person changes the page (the import has no author). */
  updatedBy: string | null;
};

type CountKey = "total" | "draft" | "published" | "unpublishedChanges" | "inReview" | "changesRequested";

export type CmsOverview = {
  counts: Record<CountKey, number>;
  awaitingReview: (PageRow & { submittedAt: string | null; submittedBy: string | null })[];
  recentlyEdited: (PageRow & { editedAt: string; editedBy: string | null })[];
  /** Site-wide areas (header, footer and others) waiting for review. */
  areasInReview: number;
  importedAt: string | null;
};

export type ClassRow = {
  number: number;
  name: string;
  programme: string | null;
  page: (PageRow & { sectionCount: number; draftWordingCount: number }) | null;
};

/** One of the six website forms and the page that holds it (Forms screen). */
export type FormRow = {
  form: string;
  title: string;
  page:
    | (PageRow & { inDraft: boolean; inPublished: boolean; sectionCount: number; draftWordingCount: number })
    | null;
  /** Further form pages that also hold this form (normally 0). */
  otherPages: number;
};

export type PageRecord = PageRow & {
  /** The class, board and subject that the page belongs to, if any. */
  classLevel?: number | null;
  board?: string | null;
  subject?: string | null;
  sections: { id: string; typeLabel: string; heading: string; visible: boolean; wording: "approved" | "draft" }[];
  review: { state: ReviewState; comment: string; submittedAt: string | null; submittedBy: string | null };
  problems: { path: string; message: string }[];
  /** Two-person rule, for the person signed in. */
  approval?: { inReview: boolean; ownChanges: boolean };
};

export type RevisionRow = {
  number: number;
  kind: "save" | "submit" | "publish" | "restore" | "import";
  note: string;
  author: string | null;
  createdAt: string;
  isLive: boolean;
};

export const KIND_LABEL: Record<PageKind, string> = {
  home: "Homepage",
  standard: "Standard page",
  class: "Class page",
  board: "Board page",
  subject: "Subject page",
  form: "Form page",
  legal: "Legal page",
  custom: "Custom page",
};
export const KIND_ORDER = Object.keys(KIND_LABEL) as PageKind[];

export const STATUS_LABEL = {
  draft: "Draft",
  published: "Published",
  changes: "Unpublished changes",
  in_review: "Waiting for review",
  changes_requested: "Changes requested",
} as const;
export type PageStatus = keyof typeof STATUS_LABEL;

export function isStatus(value: string | null): value is PageStatus {
  return value !== null && Object.hasOwn(STATUS_LABEL, value);
}

/** Every status that applies; the first one says whether the page is live. */
export function statusesOf(page: Pick<PageRow, "isPublished" | "hasUnpublishedChanges" | "reviewState">): PageStatus[] {
  const statuses: PageStatus[] = [page.isPublished ? "published" : "draft"];
  if (page.isPublished && page.hasUnpublishedChanges) statuses.push("changes");
  if (page.reviewState !== "none") statuses.push(page.reviewState);
  return statuses;
}

/** Homepage first, then by type; Class 6 comes before Class 10. */
export function sortPages(pages: readonly PageRow[]): PageRow[] {
  return [...pages].sort(
    (a, b) =>
      KIND_ORDER.indexOf(a.kind) - KIND_ORDER.indexOf(b.kind) ||
      a.path.localeCompare(b.path, "en", { numeric: true }),
  );
}

type Loaded<T> = { path: string; data: T | null; error: string | null };

/** Loads one admin resource when the screen opens, and again after `reload()`. */
export function useAdminData<T>(path: string): { data: T | null; error: string | null; reload: () => void } {
  const [round, setRound] = useState(0);
  const reload = useCallback(() => setRound((n) => n + 1), []);
  const [state, setState] = useState<Loaded<T>>({ path, data: null, error: null });
  useEffect(() => {
    let alive = true;
    adminApi<T>(path)
      .then((data) => {
        if (alive) setState({ path, data, error: null });
      })
      .catch((problem) => {
        const error = problem instanceof AdminApiError ? problem.message : "This information could not be loaded.";
        if (alive) setState({ path, data: null, error });
      });
    return () => {
      alive = false;
    };
  }, [path, round]);
  return state.path === path ? { ...state, reload } : { data: null, error: null, reload };
}
