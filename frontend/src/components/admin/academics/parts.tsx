"use client";

import Link from "next/link";
import { useState, type FormEvent, type ReactNode } from "react";

import { useUnsavedGuard } from "@/components/admin/editor/useUnsavedGuard";
import { AdminButton, Alert, ConfirmDialog, SelectField, TextField } from "@/components/admin/ui";
import {
  codeFrom,
  startValues,
  toBody,
  type AcademicData,
  type AcademicRow,
  type FieldSpec,
  type FormValues,
  type Use,
} from "@/lib/admin/academics";
import { AdminApiError } from "@/lib/admin/api";
import { useAdminSession } from "@/lib/admin/session";

import { SubjectsField, TimetableField } from "./fields";

export const focusLink =
  "rounded-md font-semibold text-blue-bright underline underline-offset-2 hover:text-navy " +
  "focus-visible:ring-2 focus-visible:ring-blue-bright focus-visible:outline-none";

export function useMay() {
  const { session } = useAdminSession();
  const permissions = session.state === "authenticated" ? session.user.permissions : null;
  return {
    view: permissions?.viewAcademics ?? false,
    manage: permissions?.manageAcademics ?? false,
    approve: permissions?.publishContent ?? false,
    pages: permissions?.managePages ?? false,
  };
}

export function Back({ href, children }: { href: string; children: ReactNode }) {
  return (
    <p className="text-sm">
      <Link href={href} className={focusLink}>
        ← {children}
      </Link>
    </p>
  );
}

export function UseList({ uses }: { uses: Use[] }) {
  return (
    <ul className="max-h-48 list-disc overflow-y-auto pl-5">
      {uses.map((use) => (
        <li key={`${use.kind}-${use.label}`}>
          {use.kind === "page" ? "Page: " : ""}
          {use.label}
        </li>
      ))}
    </ul>
  );
}

/** Asks before typed changes are lost: by Cancel, by a link or by the Back button. */
export function LeaveDialog({ guard, onLeave }: { guard: ReturnType<typeof useUnsavedGuard>; onLeave?: () => void }) {
  return (
    <ConfirmDialog
      open={guard.asking}
      title="Leave without saving?"
      confirmLabel="Discard changes and leave"
      cancelLabel="Keep editing"
      tone="danger"
      onConfirm={() => {
        onLeave?.();
        guard.leave();
      }}
      onCancel={guard.stay}
    >
      Your changes have not been saved. If you leave now, they are discarded.
    </ConfirmDialog>
  );
}

/** One form for every kind of record. */
export function RecordForm({
  fields,
  row,
  data,
  address,
  saveLabel,
  note,
  onSave,
  onCancel,
  onLatest,
}: {
  fields: FieldSpec[];
  row: AcademicRow | null;
  data: AcademicData;
  /** Where the form is shown; Back leads here. */
  address: string;
  saveLabel: string;
  note?: ReactNode;
  onSave: (body: Record<string, unknown>) => Promise<void>;
  onCancel: () => void;
  /** After someone else changed the record. */
  onLatest: () => void;
}) {
  const [start] = useState(() => startValues(fields, row));
  const [values, setValues] = useState<FormValues>(start);
  const [ownCode, setOwnCode] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<AdminApiError | null>(null);
  const [discarding, setDiscarding] = useState(false);
  const dirty = fields.some(({ key }) => values[key] !== start[key]);
  const guard = useUnsavedGuard(dirty, address);

  const set = (key: string, value: string | boolean) =>
    setValues((current) => {
      const next = { ...current, [key]: value };
      const codeField = fields.find((field) => field.kind === "code");
      // The short code follows the name until it is typed by hand.
      if (key === "name" && !row && !ownCode && codeField) next.key = codeFrom(String(value), codeField.max);
      return next;
    });

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const sent = fields.filter((field) => !row || field.kind !== "code");
    try {
      await onSave({ ...toBody(sent, values), ...(row && { updatedAt: row.updatedAt }) });
    } catch (problem) {
      setError(problem instanceof AdminApiError ? problem : new AdminApiError(0, null));
      setBusy(false);
    }
  }

  const problems = (key: string) => error?.fields[key]?.join(" ");
  const general = error && (error.fields.nonField?.join(" ") ?? (Object.keys(error.fields).length ? null : error.message));
  const unnamed = Object.entries(error?.fields ?? {}).filter(([key]) => key !== "nonField" && !fields.some((field) => field.key === key));
  return (
    <form onSubmit={submit} noValidate className="grid gap-4 md:grid-cols-2">
      {fields.map((field) => {
        const label = field.required ? field.label : `${field.label} (optional)`;
        const value = values[field.key];
        const shared = { label, help: field.help, error: problems(field.key), className: field.max && field.max > 200 ? "md:col-span-2" : undefined };
        if (typeof value === "boolean")
          return (
            <label key={field.key} className="flex min-h-11 items-center gap-3 text-sm font-semibold text-navy md:col-span-2">
              <input
                type="checkbox"
                checked={value}
                onChange={(event) => set(field.key, event.target.checked)}
                className="size-5 shrink-0 accent-navy"
              />
              <span>
                {field.label}
                {problems(field.key) && <span className="block font-medium text-red-800">{problems(field.key)}</span>}
              </span>
            </label>
          );
        const own = { label, help: field.help, error: problems(field.key), value, onChange: (next: string) => set(field.key, next) };
        if (field.kind === "subjects")
          return <SubjectsField key={field.key} {...own} offerings={data.offerings ?? []} classes={data["class-levels"] ?? []} />;
        if (field.kind === "timetable") return <TimetableField key={field.key} {...own} />;
        if (field.kind === "choice" || field.kind === "record") {
          const records = field.source ? (data[field.source] ?? []) : [];
          const options =
            field.options ??
            [
              { value: "", label: records.length ? "Choose" : "Nothing has been entered yet" },
              // A hidden record can stay, but is not offered for new choices.
              ...records
                .filter((item) => item.isActive || String(item.id) === start[field.key])
                .map((item) => ({ value: String(item.id), label: item.label })),
            ];
          return <SelectField key={field.key} {...shared} value={value} onChange={(next) => set(field.key, next)} options={options} />;
        }
        const fixed = field.kind === "code" && row !== null;
        return (
          <TextField
            key={field.key}
            {...shared}
            help={fixed ? "Fixed, because pages use it." : field.help}
            type={field.kind === "date" ? "date" : "text"}
            inputMode={field.kind === "number" ? "numeric" : field.kind === "amount" ? "decimal" : undefined}
            value={value}
            onChange={(next) => {
              if (field.kind === "code") setOwnCode(next !== "");
              set(field.key, next);
            }}
            disabled={fixed}
            maxLength={field.max}
            autoComplete="off"
            spellCheck={field.kind === "text"}
          />
        );
      })}
      {note && <div className="text-sm text-slate-text md:col-span-2">{note}</div>}
      {(general || unnamed.length > 0) && (
        <div className="md:col-span-2">
          <Alert tone="error">
            {general}
            {unnamed.map(([key, messages]) => (
              <p key={key}>{messages.join(" ")}</p>
            ))}
            {error?.code === "edit_conflict" && (
              <button type="button" className="mt-1 block font-semibold underline" onClick={onLatest}>
                Discard my changes and load the latest version
              </button>
            )}
          </Alert>
        </div>
      )}
      <div className="flex flex-wrap gap-2 md:col-span-2">
        <AdminButton type="submit" tone="primary" busy={busy} disabled={!dirty}>
          {saveLabel}
        </AdminButton>
        <AdminButton tone="outline" disabled={busy} onClick={() => (dirty ? setDiscarding(true) : onCancel())}>
          Cancel
        </AdminButton>
      </div>
      <LeaveDialog guard={guard} />
      <ConfirmDialog
        open={discarding}
        title="Discard your changes?"
        confirmLabel="Discard changes"
        cancelLabel="Keep editing"
        tone="danger"
        onConfirm={onCancel}
        onCancel={() => setDiscarding(false)}
      >
        What you typed has not been saved.
      </ConfirmDialog>
    </form>
  );
}
