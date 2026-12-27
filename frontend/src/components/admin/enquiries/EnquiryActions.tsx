"use client";

/**
 * Stage 4B-6: the changes staff can make on an enquiry, using the approved
 * 4B-3 and 4B-4 API. Every request is checked again by Django (role, MFA,
 * version, two-person rule); the screen only explains and prevents mistakes.
 * Nothing typed here is kept in browser storage or the page address.
 */

import { useId, useState, type FormEvent, type ReactNode } from "react";

import { AdminButton, Alert, ConfirmDialog, Field, SelectField, TextField } from "@/components/admin/ui";
import { AdminApiError } from "@/lib/admin/api";
import {
  addNote,
  applyCorrection,
  changeAssignee,
  changeDuplicate,
  changeStatus,
  declinePrivacyRequest,
  FIELD_NAMES,
  NOTE_MAX,
  PRIVACY_NOTE_MAX,
  recordPrivacyRequest,
  REFERENCE_PATTERN,
  verifyPrivacyRequest,
  type Choice,
  type EnquiryDetail,
  type EnquiryStatus,
  type PrivacyRequestRecord,
  type Staff,
} from "@/lib/admin/enquiries";

/* --- Shared: running an action and explaining what went wrong -------------------------------- */

type Problem = {
  message: string;
  fields: Record<string, string>;
  /** Offer to fetch the latest version of the enquiry. */
  reload: boolean;
  /** Offer to reload the whole page (a new security token). */
  reloadPage?: boolean;
  tone: "error" | "info";
};

/** Plain words for a refused or failed change. `reload` offers to fetch the latest version. */
export function problemOf(error: unknown): Problem {
  const plain = (message: string, extra: Partial<Problem> = {}): Problem => ({
    message,
    fields: {},
    reload: false,
    tone: "error",
    ...extra,
  });
  if (!(error instanceof AdminApiError))
    return plain("The change could not be sent. Check your connection, then reload the enquiry to see whether it was saved.", {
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
      if (error.code === "second_person_required") return plain(error.message);
      // The security token is missing or old (for example after the browser cleared its cookies).
      if (error.code === "csrf_failed") return plain(error.message, { reloadPage: true });
      return plain("Your role cannot change enquiries. Nothing was changed.");
    case 404:
      return plain("This enquiry or request was not found. Reload the enquiry.", { reload: true });
    case 409:
      // edit_conflict, request_state, not_verified, open_request_exists
      return plain(error.message, { reload: true });
    case 429:
      return plain(error.message);
    default:
      return plain("The change could not be saved. Reload the enquiry to see whether it was saved, then try again.", {
        reload: true,
      });
  }
}

export type Act = {
  /** Shows the new detail and announces `message`. */
  done: (detail: EnquiryDetail, message: string) => void;
  /** Fetches the latest version of the enquiry. */
  reload: () => void;
};

function useAction(act: Act) {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);
  const run = async (call: () => Promise<EnquiryDetail>, message: string) => {
    setBusy(true);
    setProblem(null);
    try {
      act.done(await call(), message);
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

function ProblemBox({ problem, act }: { problem: Problem | null; act: Act }) {
  if (!problem) return null;
  return (
    <Alert tone={problem.tone}>
      <span className="block">{problem.message}</span>
      {problem.reload && (
        <span className="mt-2 block">
          <AdminButton tone="outline" onClick={act.reload}>
            Reload the enquiry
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

function ActionBlock({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-3 border-t border-line pt-4 first:border-t-0 first:pt-0">
      <h3 className="text-sm font-semibold text-navy">{title}</h3>
      {children}
    </section>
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
}: {
  label: string;
  help?: string;
  error?: string;
  value: string;
  onChange: (value: string) => void;
  maxLength: number;
  rows?: number;
}) {
  const id = useId();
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

/**
 * Why a button is greyed out. Shown next to the button and linked to it
 * (aria-describedby), so keyboard and screen-reader users learn what is still
 * needed. The button stays disabled until the hint is empty.
 */
function useHint(hint: string) {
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

const choose = (choices: Choice[], placeholder: string) => [{ value: "", label: placeholder }, ...choices];
const fieldValue = (detail: EnquiryDetail, key: string) => {
  const value = detail.fields.find((f) => f.key === key)?.value;
  return value === undefined || value === null ? "" : String(value);
};

/* --- Status and assignment ------------------------------------------------------------------ */

export function HandlingActions({
  detail,
  staff,
  me,
  act,
}: {
  detail: EnquiryDetail;
  staff: Staff[] | null;
  me: { id: number };
  act: Act;
}) {
  const [status, setStatus] = useState<EnquiryStatus>(detail.status);
  const current = detail.assignedTo ? String(detail.assignedTo.id) : "";
  const [assignee, setAssignee] = useState(current);
  const statusAction = useAction(act);
  const assignAction = useAction(act);
  const options = [{ value: "", label: "No one (unassigned)" }, ...(staff ?? []).map((s) => ({ value: String(s.id), label: s.name }))];
  if (detail.assignedTo && !(staff ?? []).some((s) => s.id === detail.assignedTo?.id))
    options.push({ value: current, label: `${detail.assignedTo.name} (cannot be given new enquiries)` });
  const canTakeIt = (staff ?? []).some((s) => s.id === me.id) && current !== String(me.id);
  const statusHint = useHint(status === detail.status ? "Choose a different status to save it." : "");
  const assignHint = useHint(assignee === current ? "Choose a different person, or no one, to save the assignment." : "");
  const assign = (value: string) => {
    const id = value ? Number(value) : null;
    const name = id === null ? null : (staff ?? []).find((s) => s.id === id)?.name;
    void assignAction.run(
      () => changeAssignee(detail.reference, id, detail.lockVersion),
      id === null ? "Assignment removed. The enquiry is now unassigned." : `Assigned to ${name}.`,
    );
  };
  return (
    <div className="flex flex-col gap-4">
      <ActionBlock title="Change status">
        <form
          className="flex flex-col gap-3"
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            const label = { new: "New", in_progress: "In progress", closed: "Closed" }[status];
            void statusAction.run(() => changeStatus(detail.reference, status, detail.lockVersion), `Status changed to ${label}.`);
          }}
        >
          <SelectField
            label="Status"
            value={status}
            onChange={(value) => {
              setStatus(value as EnquiryStatus);
              statusAction.clear();
            }}
            options={[
              { value: "new", label: "New" },
              { value: "in_progress", label: "In progress" },
              { value: "closed", label: "Closed" },
            ]}
            error={statusAction.problem?.fields.status}
          />
          <div>
            <AdminButton
              type="submit"
              tone="navy"
              busy={statusAction.busy}
              disabled={Boolean(statusHint.describedBy)}
              aria-describedby={statusHint.describedBy}
            >
              Save status
            </AdminButton>
          </div>
          {statusHint.node}
          <ProblemBox problem={statusAction.problem} act={act} />
        </form>
      </ActionBlock>
      <ActionBlock title="Assignment">
        {staff === null ? (
          <p className="text-sm text-slate-text">Loading the staff list…</p>
        ) : (
          <form
            className="flex flex-col gap-3"
            onSubmit={(event: FormEvent) => {
              event.preventDefault();
              assign(assignee);
            }}
          >
            <SelectField
              label="Assign to"
              help="Only active Super Admin and Enquiry Manager accounts can be given enquiries."
              value={assignee}
              onChange={(value) => {
                setAssignee(value);
                assignAction.clear();
              }}
              options={options}
              error={assignAction.problem?.fields.assignee}
            />
            <div className="flex flex-wrap gap-2">
              <AdminButton
                type="submit"
                tone="navy"
                busy={assignAction.busy}
                disabled={Boolean(assignHint.describedBy)}
                aria-describedby={assignHint.describedBy}
              >
                {assignee === "" && current ? "Remove assignment" : "Save assignment"}
              </AdminButton>
              {canTakeIt && (
                <AdminButton tone="outline" disabled={assignAction.busy} onClick={() => assign(String(me.id))}>
                  Assign to me
                </AdminButton>
              )}
            </div>
            {assignHint.node}
            <ProblemBox problem={assignAction.problem} act={act} />
          </form>
        )}
      </ActionBlock>
    </div>
  );
}

/* --- Notes (add-only) ------------------------------------------------------------------------ */

export function NoteForm({ detail, act }: { detail: EnquiryDetail; act: Act }) {
  const [text, setText] = useState("");
  const [confirming, setConfirming] = useState(false);
  const action = useAction(act);
  const tooLong = text.length > NOTE_MAX;
  const hint = useHint(
    !text.trim() ? "Write the note first. It can then be added." : tooLong ? `Shorten the note to ${NOTE_MAX} characters or fewer.` : "",
  );
  return (
    <form
      className="flex flex-col gap-3 border-t border-line pt-4"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (text.trim()) setConfirming(true);
      }}
    >
      <TextArea
        label="Add a note"
        help="For staff only. A note cannot be edited or removed after it is added."
        value={text}
        onChange={(value) => {
          setText(value);
          action.clear();
        }}
        maxLength={NOTE_MAX}
        error={action.problem?.fields.body}
      />
      <div>
        <AdminButton
          type="submit"
          tone="navy"
          disabled={Boolean(hint.describedBy)}
          aria-describedby={hint.describedBy}
          busy={action.busy}
        >
          Add note
        </AdminButton>
      </div>
      {hint.node}
      <ProblemBox problem={action.problem} act={act} />
      <ConfirmDialog
        open={confirming}
        title="Add this note?"
        confirmLabel="Add note"
        busy={action.busy}
        onCancel={() => setConfirming(false)}
        onConfirm={async () => {
          const ok = await action.run(() => addNote(detail.reference, text), "Note added.");
          setConfirming(false);
          if (ok) setText("");
        }}
      >
        Notes are kept permanently. Once added, this note cannot be edited or removed.
      </ConfirmDialog>
    </form>
  );
}

/* --- Duplicate link ------------------------------------------------------------------------- */

export function DuplicateActions({ detail, act }: { detail: EnquiryDetail; act: Act }) {
  const marked = detail.duplicates.duplicateOf?.reference ?? "";
  const [target, setTarget] = useState(marked);
  const [clearing, setClearing] = useState(false);
  const action = useAction(act);
  const value = target.trim().toUpperCase();
  const hasChildren = detail.duplicates.markedDuplicates.length > 0;
  const candidates = detail.duplicates.possible.filter((p) => p.reference !== marked);
  const formatError =
    value && !REFERENCE_PATTERN.test(value) ? "Give an enquiry reference, for example CLS-7K3QX9PA." : undefined;
  const hint = useHint(
    !value
      ? "Enter the original enquiry's reference, or choose one of the possible originals."
      : formatError
        ? "Correct the reference first (see the message under the field)."
        : value === marked
          ? "This enquiry is already marked as a duplicate of that reference."
          : "",
  );
  return (
    <div className="flex flex-col gap-3 border-t border-line pt-4">
      <h3 className="text-sm font-semibold text-navy">{marked ? "Change or clear the duplicate mark" : "Mark as a duplicate"}</h3>
      {hasChildren ? (
        <p className="text-sm text-slate-text">
          Other enquiries are marked as duplicates of this one, so it cannot itself be marked as a duplicate. Clear or
          move those marks first.
        </p>
      ) : (
        <form
          className="flex flex-col gap-3"
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            if (!value || formatError) return;
            void action.run(
              () => changeDuplicate(detail.reference, value, detail.lockVersion),
              marked ? `The original enquiry is now ${value}.` : `Marked as a duplicate of ${value}.`,
            );
          }}
        >
          <TextField
            label="Original enquiry reference"
            help="The enquiry this one repeats. Enquiries are never merged or removed; both stay in the list."
            value={target}
            onChange={(next) => {
              setTarget(next);
              action.clear();
            }}
            autoComplete="off"
            spellCheck={false}
            maxLength={16}
            error={formatError ?? action.problem?.fields.duplicateOf}
          />
          {candidates.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <span className="text-slate-text">Possible originals:</span>
              {candidates.map((p) => (
                <AdminButton key={p.reference} tone="ghost" onClick={() => setTarget(p.reference)}>
                  <span className="font-mono">{p.reference}</span>
                  <span className="sr-only"> (use as the original)</span>
                </AdminButton>
              ))}
            </div>
          )}
          <div className="flex flex-wrap gap-2">
            <AdminButton
              type="submit"
              tone="navy"
              busy={action.busy}
              disabled={Boolean(hint.describedBy)}
              aria-describedby={hint.describedBy}
            >
              {marked ? "Change original" : "Mark as duplicate"}
            </AdminButton>
            {marked && (
              <AdminButton tone="outline" disabled={action.busy} onClick={() => setClearing(true)}>
                Clear duplicate mark
              </AdminButton>
            )}
          </div>
          {hint.node}
        </form>
      )}
      <ProblemBox problem={action.problem} act={act} />
      <ConfirmDialog
        open={clearing}
        title="Clear the duplicate mark?"
        confirmLabel="Clear mark"
        busy={action.busy}
        onCancel={() => setClearing(false)}
        onConfirm={async () => {
          await action.run(() => changeDuplicate(detail.reference, null, detail.lockVersion), "Duplicate mark cleared.");
          setClearing(false);
        }}
      >
        This enquiry will no longer be marked as a duplicate of {marked}. Both enquiries stay as they are.
      </ConfirmDialog>
    </div>
  );
}

/* --- Privacy requests ----------------------------------------------------------------------- */

function RecordRequestForm({ detail, act }: { detail: EnquiryDetail; act: Act }) {
  const { choices } = detail.privacy;
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ requester: "", channel: "", sourceReference: "", reason: "", note: "" });
  const action = useAction(act);
  const set = (name: keyof typeof form) => (value: string) => {
    setForm((old) => ({ ...old, [name]: value }));
    action.clear();
  };
  const fromContact = form.channel === "general_contact";
  const needed = [
    !form.requester && "Request from",
    !form.channel && "Received through",
    fromContact && !form.sourceReference.trim() && "General Contact enquiry reference",
    !form.reason && "Reason",
  ].filter(Boolean);
  const missing = needed.length > 0;
  const hint = useHint(missing ? `Still needed: ${needed.join(", ")}.` : "");
  if (!open)
    return (
      <div>
        <AdminButton tone="navy" onClick={() => setOpen(true)}>
          Record a correction request
        </AdminButton>
      </div>
    );
  const errors = action.problem?.fields ?? {};
  return (
    <form
      className="flex flex-col gap-3"
      aria-label="Record a correction request"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (missing) return;
        void action.run(
          () =>
            recordPrivacyRequest(detail.reference, {
              requester: form.requester,
              channel: form.channel,
              reason: form.reason,
              note: form.note,
              ...(fromContact ? { sourceReference: form.sourceReference.trim().toUpperCase() } : {}),
            }),
          "Correction request recorded. It must be verified before any detail is corrected.",
        );
      }}
    >
      <h3 className="text-sm font-semibold text-navy">Record a correction request</h3>
      <SelectField label="Request from" value={form.requester} onChange={set("requester")} options={choose(choices.requester, "Choose…")} error={errors.requester} />
      <SelectField label="Received through" value={form.channel} onChange={set("channel")} options={choose(choices.channel, "Choose…")} error={errors.channel} />
      {fromContact && (
        <TextField
          label="General Contact enquiry reference"
          help="The General Contact enquiry in which the request was made."
          value={form.sourceReference}
          onChange={set("sourceReference")}
          autoComplete="off"
          spellCheck={false}
          maxLength={16}
          error={errors.sourceReference}
        />
      )}
      <SelectField label="Reason" value={form.reason} onChange={set("reason")} options={choose(choices.reason, "Choose…")} error={errors.reason} />
      <TextArea
        label="Staff note (optional)"
        help="What was asked for. The requester's own name or contact details are not recorded here."
        value={form.note}
        onChange={set("note")}
        maxLength={PRIVACY_NOTE_MAX}
        rows={3}
        error={errors.note}
      />
      <div className="flex flex-wrap gap-2">
        <AdminButton type="submit" tone="navy" busy={action.busy} disabled={missing} aria-describedby={hint.describedBy}>
          Record request
        </AdminButton>
        <AdminButton tone="outline" disabled={action.busy} onClick={() => setOpen(false)}>
          Cancel
        </AdminButton>
      </div>
      {hint.node}
      <ProblemBox problem={action.problem} act={act} />
    </form>
  );
}

function VerifyForm({ detail, request, act }: { detail: EnquiryDetail; request: PrivacyRequestRecord; act: Act }) {
  const methods = detail.privacy.verificationMethods;
  const [method, setMethod] = useState(methods.length === 1 ? methods[0].value : "");
  const [confirming, setConfirming] = useState(false);
  const action = useAction(act);
  const hint = useHint(method ? "" : "Choose how the request was verified.");
  if (!methods.length)
    return (
      <p className="text-sm text-slate-text">
        This enquiry has no email address or mobile number on record, so the request cannot be verified. It can only be
        declined.
      </p>
    );
  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (method) setConfirming(true);
      }}
    >
      <SelectField
        label="How was the request verified?"
        help="Only a contact detail already on the enquiry can be used. A newly supplied address or number is not proof."
        value={method}
        onChange={(value) => {
          setMethod(value);
          action.clear();
        }}
        options={choose(methods, "Choose…")}
        error={action.problem?.fields.method}
      />
      <div>
        <AdminButton type="submit" tone="navy" disabled={!method} aria-describedby={hint.describedBy} busy={action.busy}>
          Mark as verified
        </AdminButton>
      </div>
      {hint.node}
      <ProblemBox problem={action.problem} act={act} />
      <ConfirmDialog
        open={confirming}
        title="Mark the request as verified?"
        confirmLabel="Mark as verified"
        busy={action.busy}
        onCancel={() => setConfirming(false)}
        onConfirm={async () => {
          await action.run(
            () => verifyPrivacyRequest(detail.reference, request.id, method),
            "Request verified. A different staff member must now apply the correction.",
          );
          setConfirming(false);
        }}
      >
        {methods.find((m) => m.value === method)?.label}. This does not prove legal identity or parental authority.
        Because you verified it, a different staff member will have to apply the correction.
      </ConfirmDialog>
    </form>
  );
}

function ApplyForm({ detail, request, act }: { detail: EnquiryDetail; request: PrivacyRequestRecord; act: Act }) {
  const fields = detail.privacy.correctable.filter((f) => !f.emptyOnly);
  /** Optional additional answers (Form Field Manager): they may only be emptied. */
  const answers = detail.privacy.correctable.filter((f) => f.emptyOnly);
  const original = Object.fromEntries(fields.map((f) => [f.field, fieldValue(detail, f.field)]));
  const [values, setValues] = useState<Record<string, string>>(original);
  const [toEmpty, setToEmpty] = useState<string[]>([]);
  const [confirming, setConfirming] = useState(false);
  const action = useAction(act);
  const changed = [
    ...fields.filter((f) => values[f.field] !== original[f.field]),
    ...answers.filter((f) => toEmpty.includes(f.field)),
  ];
  const names = Object.fromEntries(answers.map((f) => [f.field, f.label]));
  const emptied = changed.filter((f) => f.required && !values[f.field].trim());
  const hint = useHint(
    !changed.length
      ? "Change at least one detail above to apply a correction."
      : emptied.length
        ? `Fill in the required ${emptied.length === 1 ? "detail" : "details"}: ${emptied.map((f) => f.label).join(", ")}.`
        : "",
  );
  const errors = action.problem?.fields ?? {};
  return (
    <form
      className="flex flex-col gap-3"
      aria-label="Apply the correction"
      // The server checks each value with the public form's own rules and explains on the field.
      noValidate
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (changed.length && !emptied.length) setConfirming(true);
      }}
    >
      <p className="text-sm text-slate-text">
        Change only what the person asked to correct. Each value is checked with the public form&rsquo;s own rules.
      </p>
      {fields.map((f) => (
        <TextField
          key={f.field}
          label={f.label}
          type={f.field === "email" ? "email" : "text"}
          help={f.required ? "Required: it can be corrected but not left empty." : "Optional: it may be left empty."}
          value={values[f.field]}
          onChange={(value) => {
            setValues((old) => ({ ...old, [f.field]: value }));
            action.clear();
          }}
          autoComplete="off"
          maxLength={300}
          error={errors[f.field] ?? (emptied.includes(f) ? "This detail is required and cannot be left empty." : undefined)}
        />
      ))}
      {answers.length > 0 && (
        <fieldset className="flex flex-col gap-2 rounded-xl border border-line p-3.5">
          <legend className="px-1 text-sm font-semibold text-navy">Optional additional answers</legend>
          <p className="text-sm text-slate-text">
            These can only be emptied, never rewritten. The label stays; the answer is removed.
          </p>
          {answers.map((f) => (
            <div key={f.field}>
              <label className="inline-flex min-h-10 cursor-pointer items-center gap-2.5 text-sm text-navy">
                <input
                  type="checkbox"
                  checked={toEmpty.includes(f.field)}
                  onChange={(event) => {
                    const on = event.target.checked;
                    setToEmpty((old) => (on ? [...old, f.field] : old.filter((key) => key !== f.field)));
                    action.clear();
                  }}
                  className="size-5 shrink-0 accent-navy"
                />
                <span>Empty the answer to: {f.label}</span>
              </label>
              {errors[f.field] && <p className="mt-1 text-sm text-red-800">{errors[f.field]}</p>}
            </div>
          ))}
        </fieldset>
      )}
      <div className="flex flex-wrap gap-2">
        <AdminButton
          type="submit"
          tone="navy"
          busy={action.busy}
          disabled={!changed.length || emptied.length > 0}
          aria-describedby={hint.describedBy}
        >
          Apply correction
        </AdminButton>
        {changed.length > 0 && (
          <AdminButton
            tone="outline"
            disabled={action.busy}
            onClick={() => {
              setValues(original);
              setToEmpty([]);
            }}
          >
            Undo my changes
          </AdminButton>
        )}
      </div>
      {hint.node}
      <ProblemBox problem={action.problem} act={act} />
      <ConfirmDialog
        open={confirming}
        title="Apply the correction?"
        confirmLabel="Apply correction"
        busy={action.busy}
        onCancel={() => setConfirming(false)}
        onConfirm={async () => {
          await action.run(
            () =>
              applyCorrection(
                detail.reference,
                request.id,
                Object.fromEntries(changed.map((f) => [f.field, f.emptyOnly ? "" : values[f.field]])),
                detail.lockVersion,
              ),
            `Correction applied: ${changed.map((f) => FIELD_NAMES[f.field] ?? names[f.field] ?? f.field).join(", ")}. The request is completed.`,
          );
          // On success the request is completed and this form is removed, with what was typed.
          setConfirming(false);
        }}
      >
        Changing: {changed.map((f) => (f.emptyOnly ? `${f.label} (emptied)` : f.label)).join(", ")}. The current values
        will be overwritten. The old values are not kept anywhere in the Admin Console: not in the history, the audit
        log or the request.
      </ConfirmDialog>
    </form>
  );
}

function DeclineForm({ detail, request, act }: { detail: EnquiryDetail; request: PrivacyRequestRecord; act: Act }) {
  const [reason, setReason] = useState("");
  const [confirming, setConfirming] = useState(false);
  const action = useAction(act);
  const choices = detail.privacy.choices.declineReason;
  const hint = useHint(reason ? "" : "Choose a reason for declining.");
  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (reason) setConfirming(true);
      }}
    >
      <SelectField
        label="Reason for declining"
        value={reason}
        onChange={(value) => {
          setReason(value);
          action.clear();
        }}
        options={choose(choices, "Choose…")}
        error={action.problem?.fields.reason}
      />
      <div>
        <AdminButton type="submit" tone="danger" disabled={!reason} aria-describedby={hint.describedBy} busy={action.busy}>
          Decline request
        </AdminButton>
      </div>
      {hint.node}
      <ProblemBox problem={action.problem} act={act} />
      <ConfirmDialog
        open={confirming}
        title="Decline the request?"
        confirmLabel="Decline request"
        tone="danger"
        busy={action.busy}
        onCancel={() => setConfirming(false)}
        onConfirm={async () => {
          await action.run(
            () => declinePrivacyRequest(detail.reference, request.id, reason),
            `Request declined: ${choices.find((c) => c.value === reason)?.label ?? reason}. No detail was changed.`,
          );
          setConfirming(false);
        }}
      >
        Reason: {choices.find((c) => c.value === reason)?.label}. No detail of the enquiry is changed. A new request can be
        recorded later if needed.
      </ConfirmDialog>
    </form>
  );
}

export function PrivacyActions({ detail, me, act }: { detail: EnquiryDetail; me: { email: string }; act: Act }) {
  const open = detail.privacy.requests.find((r) => r.status === "unverified" || r.status === "verified");
  if (!open)
    return (
      <div className="flex flex-col gap-3 border-t border-line pt-4">
        <RecordRequestForm detail={detail} act={act} />
      </div>
    );
  const verifiedByMe = open.status === "verified" && open.verifiedBy === me.email;
  return (
    <div className="flex flex-col gap-4 border-t border-line pt-4">
      {open.status === "unverified" ? (
        <ActionBlock title="Step 1: verify the request">
          <VerifyForm detail={detail} request={open} act={act} />
        </ActionBlock>
      ) : verifiedByMe ? (
        <ActionBlock title="Step 2: apply the correction">
          <Alert tone="info">
            You verified this request, so a different staff member must apply the correction (two-person rule).
          </Alert>
        </ActionBlock>
      ) : (
        <ActionBlock title="Step 2: apply the correction">
          <ApplyForm detail={detail} request={open} act={act} />
        </ActionBlock>
      )}
      <ActionBlock title="Or decline the request">
        <DeclineForm detail={detail} request={open} act={act} />
      </ActionBlock>
    </div>
  );
}
