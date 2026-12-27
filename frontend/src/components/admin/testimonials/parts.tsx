"use client";

/**
 * Stage 5-4: small pieces shared by the testimonial screens. Every request is
 * checked again by Django; these only explain what happened in plain words.
 */

import { useId, useState, type ReactNode } from "react";

import { AdminButton, Alert, Badge, Field } from "@/components/admin/ui";
import { AdminApiError } from "@/lib/admin/api";
import { FIELD_LABELS, STATUS_LABELS, STATUS_TONE, type TestimonialStatus } from "@/lib/admin/testimonials";

export function StatusBadge({ status }: { status: TestimonialStatus }) {
  return <Badge tone={STATUS_TONE[status] ?? "slate"}>{STATUS_LABELS[status] ?? status}</Badge>;
}

/** A plain sentence for a failed load, including which filter was refused. */
export function describeError(error: unknown, what: string): string {
  if (error instanceof AdminApiError) {
    if (error.status === 403) return `Your role cannot open ${what}. Ask a Super Admin if you need access.`;
    if (error.status === 404) return "This testimonial was not found. Check the reference and try again.";
    if (error.status === 400) {
      const problems = Object.entries(error.fields).map(
        ([name, messages]) => `${FIELD_LABELS[name] ?? name}: ${messages.join(" ")}`,
      );
      return problems.length ? `${error.message} ${problems.join(" ")}` : error.message;
    }
    if (error.status === 401) return "Your session has ended. Sign in again.";
  }
  return `Could not load ${what}. Check your connection and try again.`;
}

export type Problem = {
  message: string;
  fields: Record<string, string>;
  /** Offer to fetch the latest version. */
  reload: boolean;
  /** Offer to reload the whole page (a new security token). */
  reloadPage?: boolean;
  tone: "error" | "info";
};

/** Plain words for a refused or failed change. */
export function problemOf(error: unknown): Problem {
  const plain = (message: string, extra: Partial<Problem> = {}): Problem => ({
    message,
    fields: {},
    reload: false,
    tone: "error",
    ...extra,
  });
  if (!(error instanceof AdminApiError))
    return plain("The change could not be sent. Check your connection, then reload to see whether it was saved.", {
      reload: true,
    });
  const fields = Object.fromEntries(Object.entries(error.fields).map(([k, v]) => [k, v.join(" ")]));
  switch (error.status) {
    case 400:
      if (error.code === "no_change") return plain(error.message, { tone: "info" });
      return plain(fields.unknown ?? error.message, { fields });
    case 401:
      return plain("Your session has ended. Sign in again; nothing was changed.");
    case 403:
      if (error.code === "own_changes") return plain(error.message);
      if (error.code === "csrf_failed") return plain(error.message, { reloadPage: true });
      return plain("Your role cannot make this change. Nothing was changed.");
    case 404:
      return plain("This testimonial or version was not found. Reload it.", { reload: true });
    case 409:
      return plain(error.message, { reload: true });
    default:
      return plain("The change could not be saved. Reload to see whether it was saved, then try again.", {
        reload: true,
      });
  }
}

export function useAction<T>(done: (value: T, message: string) => void) {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);
  const run = async (call: () => Promise<T>, message: string) => {
    setBusy(true);
    setProblem(null);
    try {
      done(await call(), message);
      return true;
    } catch (error) {
      setProblem(problemOf(error));
      return false;
    } finally {
      setBusy(false);
    }
  };
  return { busy, problem, run, clear: () => setProblem(null) };
}

export function ProblemBox({ problem, onReload }: { problem: Problem | null; onReload?: () => void }) {
  if (!problem) return null;
  const fieldList = Object.entries(problem.fields).filter(([name]) => name !== "unknown");
  return (
    <Alert tone={problem.tone}>
      <span className="block">{problem.message}</span>
      {fieldList.length > 0 && (
        <ul className="mt-2 list-disc pl-5">
          {fieldList.map(([name, message]) => (
            <li key={name}>
              <span className="font-semibold">{FIELD_LABELS[name] ?? name}:</span> {message}
            </li>
          ))}
        </ul>
      )}
      {problem.reload && onReload && (
        <span className="mt-2 block">
          <AdminButton tone="outline" onClick={onReload}>
            Reload the testimonial
          </AdminButton>
        </span>
      )}
      {problem.reloadPage && (
        <span className="mt-2 block">
          <AdminButton tone="outline" onClick={() => window.location.reload()}>
            Reload the page
          </AdminButton>
        </span>
      )}
    </Alert>
  );
}

export function TextArea({
  label,
  help,
  error,
  value,
  onChange,
  maxLength,
  rows = 4,
  id: givenId,
}: {
  label: string;
  help?: string;
  error?: string;
  value: string;
  onChange: (value: string) => void;
  maxLength: number;
  rows?: number;
  id?: string;
}) {
  const autoId = useId();
  const id = givenId ?? autoId;
  const counter = `${value.length} of ${maxLength} characters`;
  return (
    <Field id={id} label={label} help={help ? `${help} ${counter}.` : `${counter}.`} error={error}>
      <textarea
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        maxLength={maxLength}
        rows={rows}
        aria-invalid={error ? true : undefined}
        aria-describedby={[`${id}-help`, error && `${id}-error`].filter(Boolean).join(" ")}
        className={
          "block w-full rounded-xl border bg-white px-4 py-3 text-base text-navy focus-visible:border-blue-bright " +
          "focus-visible:ring-4 focus-visible:ring-blue-bright/20 focus-visible:outline-none " +
          (error ? "border-red-700 bg-red-50/40" : "border-line hover:border-navy/30")
        }
      />
    </Field>
  );
}

export function Checkbox({
  label,
  checked,
  onChange,
  help,
  error,
}: {
  label: ReactNode;
  checked: boolean;
  onChange: (checked: boolean) => void;
  help?: string;
  error?: string;
}) {
  const id = useId();
  const described = [help && `${id}-help`, error && `${id}-error`].filter(Boolean).join(" ") || undefined;
  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-start gap-3">
        <input
          id={id}
          type="checkbox"
          checked={checked}
          onChange={(event) => onChange(event.target.checked)}
          aria-invalid={error ? true : undefined}
          aria-describedby={described}
          className="mt-0.5 size-5 shrink-0 accent-navy focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none"
        />
        <label htmlFor={id} className="text-sm font-semibold text-navy">
          {label}
        </label>
      </div>
      {help && (
        <p id={`${id}-help`} className="pl-8 text-xs leading-relaxed text-slate-text">
          {help}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="pl-8 text-sm font-medium text-red-800">
          {error}
        </p>
      )}
    </div>
  );
}

/** A greyed-out button's reason, linked to it with aria-describedby (as on the enquiry screens). */
export function useHint(hint: string) {
  const id = useId();
  return {
    describedBy: hint ? id : undefined,
    node: hint ? (
      <p id={id} className="text-sm text-slate-text">
        {hint}
      </p>
    ) : null,
  };
}

export function Facts({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-[minmax(10rem,auto)_1fr]">
      {items.map(([term, value]) => (
        <div key={term} className="contents">
          <dt className="text-sm font-semibold text-slate-text">{term}</dt>
          <dd className="min-w-0 text-sm break-words whitespace-pre-line text-navy">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function NotGiven({ children = "Not recorded" }: { children?: ReactNode }) {
  return <span className="text-slate-text">{children}</span>;
}

/** The T8 warning, worded as the owner approved. */
export function ClaimsWarning({ claims }: { claims: string[] }) {
  if (!claims.length) return null;
  return (
    <div role="note" className="rounded-xl border border-gold/60 bg-gold/[0.08] px-4 py-3 text-sm text-navy">
      <p className="font-semibold text-[#7a5c1e]">Possible marks, ranks or achievement claim — review required.</p>
      <p className="mt-1">
        Found: {claims.map((c) => `“${c}”`).join(", ")}. This is a flag for review, not proof of a claim. The person
        publishing it must confirm there is no claim and explain why.
      </p>
    </div>
  );
}

/** How the testimonial would look (preview only; nothing is public yet). */
export function PreviewCard({
  displayName,
  caption,
  text,
  photoUrl,
}: {
  displayName: string;
  caption: string;
  text: string;
  photoUrl?: string | null;
}) {
  return (
    <figure className="rounded-[var(--radius-card)] border border-line bg-gradient-to-br from-white to-mist p-5 shadow-soft">
      <blockquote className="text-base leading-relaxed whitespace-pre-line text-navy">
        {text ? `“${text}”` : <span className="text-slate-text">The wording will appear here.</span>}
      </blockquote>
      <figcaption className="mt-4 flex items-center gap-3 border-t border-gold/40 pt-3">
        {photoUrl && (
          // Admin-only preview of the square crop; decorative next to the name.
          // eslint-disable-next-line @next/next/no-img-element
          <img src={photoUrl} alt="" width={48} height={48} className="size-12 rounded-full object-cover ring-2 ring-gold/50" />
        )}
        <span>
          <span className="block font-semibold text-navy">{displayName || <NotGiven>Name not chosen</NotGiven>}</span>
          {caption && <span className="block text-sm text-slate-text">{caption}</span>}
        </span>
      </figcaption>
      <p className="mt-3 text-xs text-slate-text">Preview only. Testimonials are not shown on the website yet.</p>
    </figure>
  );
}
