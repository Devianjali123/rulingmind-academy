/**
 * Admin API client (browser only).
 *
 * Same-origin requests to /api/admin/* (Next.js rewrites them to Django in
 * development; Nginx in production). The session cookie is HttpOnly and never
 * touched here. The CSRF token comes from API responses (`csrfToken`) and is
 * kept in memory only, then sent as X-CSRFToken on every state-changing call.
 */

export type RoleKey = "super_admin" | "publisher" | "editor" | "enquiry_manager" | "viewer";

export type AdminUser = {
  id: number;
  email: string;
  firstName: string;
  lastName: string;
  role: { key: RoleKey; name: string } | null;
  mfaEnabled: boolean;
  mfaRequired: boolean;
  recoveryCodesRemaining: number;
  mustChangePassword: boolean;
  previousLogin: string | null;
  passwordChangedAt: string | null;
  /** For showing and hiding controls only; Django checks every request again. */
  permissions: {
    manageUsers: boolean;
    viewAllAudit: boolean;
    viewCms: boolean;
    editContent: boolean;
    approveWording: boolean;
    publishContent: boolean;
    managePages: boolean;
    manageNavigation: boolean;
    manageSettings: boolean;
    viewAcademics: boolean;
    manageAcademics: boolean;
    manageMedia: boolean;
    binMedia: boolean;
    purgeMedia: boolean;
    /** Super Admin and Publisher: CSV and print/PDF of the reports they may open. */
    exportReports: boolean;
    /** Super Admin and Enquiry Manager: the enquiry screens. */
    viewEnquiries: boolean;
    /** Super Admin and Enquiry Manager: status, assignment, notes, duplicates, privacy (Stage 4B-6). */
    changeEnquiries: boolean;
    /** Testimonials (Stage 5-4): Super Admin, Publisher, Editor and Viewer may view. */
    viewTestimonials: boolean;
    /** Super Admin, Publisher, Editor: prepare, edit, send for review, archive. */
    editTestimonials: boolean;
    /** Super Admin, Publisher: approve and publish (never their own work), unpublish. */
    publishTestimonials: boolean;
    /** Super Admin, Publisher, Editor: record that consent was withdrawn. */
    withdrawTestimonialConsent: boolean;
  };
  session: { expiresAt: number | null; idleTimeoutSeconds: number };
};

export type SessionState =
  | { state: "anonymous" }
  | { state: "mfa_required" | "mfa_setup_required"; pending: { email: string } }
  | { state: "authenticated"; user: AdminUser };

export type SessionResponse = SessionState & { csrfToken: string };

export type MfaSetup = {
  secret: string;
  otpauthUri: string;
  qrSvgDataUri: string;
  issuer: string;
  account: string;
};

export type AuditEvent = {
  id: number;
  occurredAt: string;
  actor: { id: number | null; email: string } | null;
  action: string;
  actionLabel: string;
  outcome: "success" | "failure" | "denied";
  reason: string;
  target: { type: string; id: string; label: string } | null;
  changedFields: string[];
};

export type AuditPage = {
  results: AuditEvent[];
  page: number;
  pages: number;
  total: number;
  scope: "all" | "own";
  actions: Record<string, string>;
};

export type ManagedUser = {
  id: number;
  email: string;
  firstName: string;
  lastName: string;
  role: { key: RoleKey; name: string } | null;
  isActive: boolean;
  mfaEnabled: boolean;
  mustChangePassword: boolean;
  lockedOut: boolean;
  lastLogin: string | null;
  dateJoined: string;
};

export type RoleOption = { key: RoleKey; name: string; mfaRequired: boolean };

export type Dashboard = {
  account: AdminUser;
  recentActivity: AuditEvent[];
  activityScope: "all" | "own";
  adminAccounts?: { active: number; inactive: number; byRole: Record<string, number> };
};

export class AdminApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly fields: Record<string, string[]>;
  /** Problems in page content, with their location. */
  readonly errors: { path: string; message: string }[];
  readonly attemptsLeft?: number;
  readonly reason?: string;

  constructor(status: number, body: Record<string, unknown> | null) {
    const message = typeof body?.message === "string" ? body.message : "Something went wrong. Please try again.";
    super(message);
    this.status = status;
    this.code = typeof body?.code === "string" ? body.code : "error";
    this.fields = (body?.fields as Record<string, string[]>) ?? {};
    this.errors = Array.isArray(body?.errors) ? (body.errors as { path: string; message: string }[]) : [];
    this.attemptsLeft = typeof body?.attemptsLeft === "number" ? body.attemptsLeft : undefined;
    this.reason = typeof body?.reason === "string" ? body.reason : undefined;
  }
}

/** Fired when the server says the session is gone; the session provider reacts. */
export const UNAUTHORIZED_EVENT = "rm-admin:unauthorized";

let csrfToken = "";
let lastRequestAt = 0;

/** Time of the last API request (the server's idle timer restarts on each one). */
export function lastActivity() {
  return lastRequestAt;
}

type Method = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export async function adminApi<T>(path: string, options: { method?: Method; body?: unknown } = {}): Promise<T> {
  const method = options.method ?? "GET";
  // The browser itself describes a form with a file.
  const form = options.body instanceof FormData ? options.body : null;
  const headers: Record<string, string> = { Accept: "application/json" };
  if (method !== "GET") {
    if (!form) headers["Content-Type"] = "application/json";
    headers["X-CSRFToken"] = csrfToken;
  }

  let response: Response;
  try {
    response = await fetch(`/api/admin/${path}`, {
      method,
      headers,
      credentials: "same-origin",
      cache: "no-store",
      body: method === "GET" ? undefined : (form ?? JSON.stringify(options.body ?? {})),
    });
  } catch {
    throw new AdminApiError(0, {
      code: "network",
      message: "The server could not be reached. Check your connection and try again.",
    });
  }
  lastRequestAt = Date.now();

  let data: Record<string, unknown> | null = null;
  try {
    data = (await response.json()) as Record<string, unknown>;
  } catch {
    data = null;
  }
  if (data && typeof data.csrfToken === "string") csrfToken = data.csrfToken;

  if (!response.ok) {
    const error = new AdminApiError(response.status, data);
    if (response.status === 401 && error.code === "not_authenticated" && typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent(UNAUTHORIZED_EVENT, { detail: error.reason ?? null }));
    }
    throw error;
  }
  return data as T;
}

/**
 * A file from the Admin API (a report CSV). POST with the session's security
 * token, like any other change; the server records the export in the audit log.
 */
export async function adminDownload(
  path: string,
  body: unknown,
): Promise<{ blob: Blob; filename: string; rows: number }> {
  let response: Response;
  try {
    response = await fetch(`/api/admin/${path}`, {
      method: "POST",
      headers: { Accept: "text/csv, application/json", "Content-Type": "application/json", "X-CSRFToken": csrfToken },
      credentials: "same-origin",
      cache: "no-store",
      body: JSON.stringify(body ?? {}),
    });
  } catch {
    throw new AdminApiError(0, {
      code: "network",
      message: "The server could not be reached. Check your connection and try again.",
    });
  }
  lastRequestAt = Date.now();
  if (!response.ok) {
    const data = (await response.json().catch(() => null)) as Record<string, unknown> | null;
    const error = new AdminApiError(response.status, data);
    if (response.status === 401 && error.code === "not_authenticated" && typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent(UNAUTHORIZED_EVENT, { detail: error.reason ?? null }));
    }
    throw error;
  }
  const named = /filename="([^"]+)"/.exec(response.headers.get("Content-Disposition") ?? "");
  return {
    blob: await response.blob(),
    filename: named?.[1] ?? "report.csv",
    rows: Number(response.headers.get("X-Report-Rows") ?? 0),
  };
}

/** "a@b.c" -> plain-English date/time in India Standard Time. */
export function formatDateTime(value: string | number | null | undefined) {
  if (value === null || value === undefined || value === "") return "—";
  const date = typeof value === "number" ? new Date(value * 1000) : new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Kolkata",
  }).format(date);
}

export function displayName(user: { firstName: string; lastName: string; email: string }) {
  const name = `${user.firstName} ${user.lastName}`.trim();
  return name || user.email;
}
