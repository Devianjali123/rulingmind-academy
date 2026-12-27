"use client";

/**
 * Stage 5-4: one testimonial: preview, details, consent, the review and
 * publishing steps, consent withdrawal and the add-only history.
 *
 * Owner decisions T1-T9 and the Stage 5-2 T8 correction: a different
 * Publisher or Super Admin publishes, always confirming there is no marks,
 * ranks or achievement claim (with a reason if anything was flagged);
 * unpublishing is one person; withdrawal unpublishes and archives at once and
 * can never be reversed. Django checks every step again.
 */

import Link from "next/link";
import { useCallback, useEffect, useState, type ReactNode } from "react";

import { linkButton } from "@/components/admin/cms";
import {
  Checkbox,
  ClaimsWarning,
  describeError,
  Facts,
  NotGiven,
  PreviewCard,
  ProblemBox,
  StatusBadge,
  TextArea,
  useAction,
  useHint,
} from "@/components/admin/testimonials/parts";
import { AdminButton, Alert, Badge, ConfirmDialog, EmptyState, PageTitle, Panel, Spinner, TextField, useToast } from "@/components/admin/ui";
import { AdminApiError, formatDateTime } from "@/lib/admin/api";
import { useAdminSession } from "@/lib/admin/session";
import {
  archiveTestimonial,
  editTestimonial,
  FIELD_LABELS,
  loadHistory,
  loadTestimonial,
  NOTE_MAX,
  publishTestimonial,
  REFERENCE_PATTERN,
  restoreRevision,
  restoreTestimonial,
  returnToDraft,
  submitForReview,
  unpublishTestimonial,
  WITHDRAWAL_NOTE_MAX,
  withdrawConsent,
  type HistoryEntry,
  type Snapshot,
  type TestimonialDetail,
  type TestimonialHistory,
} from "@/lib/admin/testimonials";

const ROLE_LABELS: Record<string, string> = { student: "Student", parent_guardian: "Parent or guardian", other: "Other" };
const NAME_LABELS: Record<string, string> = {
  full_name: "Full name",
  first_name_initial: "First name and last initial",
  initials: "Initials",
  anonymous: "Anonymous descriptive label",
};
const GIVEN_BY: Record<string, string> = { self: "The person themselves", parent_guardian: "Parent or guardian" };
const METHODS: Record<string, string> = {
  written_form: "Signed written form",
  email: "Email",
  recorded_call: "Recorded call",
  other: "Other (described in the proof reference)",
};

type Done = (detail: TestimonialDetail, message: string) => void;

/* --- Workflow ------------------------------------------------------------------------------ */

function Step({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-3 border-t border-line pt-4 first:border-t-0 first:pt-0">
      <h3 className="text-sm font-semibold text-navy">{title}</h3>
      {children}
    </section>
  );
}

/** A button that opens a confirmation with an optional note. */
function NoteStep({
  label,
  title,
  explain,
  confirmLabel,
  tone = "navy",
  noteLabel = "Note (optional)",
  call,
  message,
  done,
  onReload,
}: {
  label: string;
  title: string;
  explain: ReactNode;
  confirmLabel: string;
  tone?: "navy" | "danger" | "primary";
  noteLabel?: string;
  call: (note: string) => Promise<TestimonialDetail>;
  message: string;
  done: Done;
  onReload: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState("");
  const action = useAction<TestimonialDetail>((value, text) => {
    setOpen(false);
    setNote("");
    done(value, text);
  });
  return (
    <>
      <div>
        <AdminButton tone={tone === "danger" ? "danger" : tone === "primary" ? "primary" : "outline"} onClick={() => setOpen(true)}>
          {label}
        </AdminButton>
      </div>
      {!open && <ProblemBox problem={action.problem} onReload={onReload} />}
      <ConfirmDialog
        open={open}
        title={title}
        confirmLabel={confirmLabel}
        tone={tone}
        busy={action.busy}
        onCancel={() => {
          setOpen(false);
          action.clear();
        }}
        onConfirm={() => action.run(() => call(note), message)}
      >
        <div className="flex flex-col gap-3">
          <div>{explain}</div>
          <TextArea label={noteLabel} value={note} onChange={setNote} maxLength={NOTE_MAX} rows={2} help="Kept in the history." />
          <ProblemBox problem={action.problem} onReload={onReload} />
        </div>
      </ConfirmDialog>
    </>
  );
}

function PublishStep({ detail, done, onReload }: { detail: TestimonialDetail; done: Done; onReload: () => void }) {
  const [open, setOpen] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [reason, setReason] = useState("");
  const flagged = detail.publishNeeds.claimReviewReason;
  const action = useAction<TestimonialDetail>((value, text) => {
    setOpen(false);
    setConfirmed(false);
    setReason("");
    done(value, text);
  });
  const w = detail.workflow;
  const blocked = w.ownChanges
    ? "You prepared or changed this testimonial, so another Publisher or Super Admin must approve and publish it."
    : !detail.consent.complete
      ? "All consent details are needed before publication."
      : "";
  const hint = useHint(blocked);
  const missing = [
    !confirmed && "the confirmation",
    flagged && !reason.trim() && "the reason the flagged words are not a claim",
  ].filter(Boolean);
  const dialogHint = useHint(missing.length ? `Still needed: ${missing.join(" and ")}.` : "");
  return (
    <>
      <div className="flex flex-col gap-2">
        <div>
          <AdminButton tone="primary" disabled={!w.canPublish} aria-describedby={hint.describedBy} onClick={() => setOpen(true)}>
            Approve and publish
          </AdminButton>
        </div>
        {hint.node}
      </div>
      {!open && <ProblemBox problem={action.problem} onReload={onReload} />}
      <ConfirmDialog
        open={open}
        title="Approve and publish this testimonial?"
        confirmLabel="Approve and publish"
        tone="primary"
        busy={action.busy}
        confirmDisabled={missing.length > 0}
        onCancel={() => {
          setOpen(false);
          action.clear();
        }}
        onConfirm={() => action.run(() => publishTestimonial(detail.reference, detail.lockVersion, reason), "Published.")}
      >
        <div className="flex flex-col gap-3">
          <p>
            You are the second person: check the wording, the name shown and the consent before approving. It will not
            appear on the website yet, because testimonials are not connected to the website in this stage.
          </p>
          <blockquote className="rounded-xl border border-line bg-mist px-4 py-3 whitespace-pre-line text-navy">“{detail.text}”</blockquote>
          <ClaimsWarning claims={detail.claims} />
          <Checkbox
            label="I reviewed the wording and it contains no marks, ranks or achievement claims."
            checked={confirmed}
            onChange={setConfirmed}
            help="Required every time, even when nothing was flagged."
          />
          {flagged && (
            <TextArea
              label="Why the flagged words are not a marks, ranks or achievement claim"
              value={reason}
              onChange={setReason}
              maxLength={NOTE_MAX}
              rows={3}
              help="Required because words were flagged. Kept in the testimonial's history."
            />
          )}
          {dialogHint.node && <div aria-live="polite">{dialogHint.node}</div>}
          <ProblemBox problem={action.problem} onReload={onReload} />
        </div>
      </ConfirmDialog>
    </>
  );
}

function WithdrawStep({ detail, done, onReload }: { detail: TestimonialDetail; done: Done; onReload: () => void }) {
  const [open, setOpen] = useState(false);
  const [understood, setUnderstood] = useState(false);
  const [note, setNote] = useState("");
  const action = useAction<TestimonialDetail>((value, text) => {
    setOpen(false);
    setUnderstood(false);
    setNote("");
    done(value, text);
  });
  return (
    <>
      <div>
        <AdminButton tone="danger" onClick={() => setOpen(true)}>
          Record consent withdrawal
        </AdminButton>
      </div>
      {!open && <ProblemBox problem={action.problem} onReload={onReload} />}
      <ConfirmDialog
        open={open}
        title="Record that consent was withdrawn?"
        confirmLabel="Record withdrawal"
        tone="danger"
        busy={action.busy}
        confirmDisabled={!understood}
        onCancel={() => {
          setOpen(false);
          action.clear();
        }}
        onConfirm={() => action.run(() => withdrawConsent(detail.reference, note), "Consent withdrawal recorded. It was unpublished and archived.")}
      >
        <div className="flex flex-col gap-3">
          <p>
            It is unpublished and archived at once. <strong>This cannot be reversed by anyone</strong>, and this
            testimonial can never be published again. Nothing is deleted. Fresh consent needs a new testimonial.
          </p>
          <TextArea
            label="Note (optional)"
            help="For example how the withdrawal was received. Shown only to people who can edit or publish."
            value={note}
            onChange={setNote}
            maxLength={WITHDRAWAL_NOTE_MAX}
            rows={2}
          />
          <Checkbox label="I understand this cannot be reversed." checked={understood} onChange={setUnderstood} />
          <ProblemBox problem={action.problem} onReload={onReload} />
        </div>
      </ConfirmDialog>
    </>
  );
}

function ReviewDateStep({ detail, done, onReload }: { detail: TestimonialDetail; done: Done; onReload: () => void }) {
  const [value, setValue] = useState(detail.consent.reviewDate ?? "");
  const action = useAction<TestimonialDetail>(done);
  return (
    <form
      className="flex flex-col gap-2"
      onSubmit={(event) => {
        event.preventDefault();
        action.run(
          () => editTestimonial(detail.reference, { consentReviewDate: value || null, lockVersion: detail.lockVersion }),
          "Review date saved (a reminder only).",
        );
      }}
    >
      <TextField
        label="Consent review date"
        type="date"
        help="A reminder only. Nothing expires or is unpublished automatically."
        value={value}
        onChange={setValue}
        error={action.problem?.fields.consentReviewDate}
      />
      <div>
        <AdminButton type="submit" tone="outline" busy={action.busy}>
          Save the review date
        </AdminButton>
      </div>
      <ProblemBox problem={action.problem} onReload={onReload} />
    </form>
  );
}

function Workflow({ detail, done, onReload }: { detail: TestimonialDetail; done: Done; onReload: () => void }) {
  const w = detail.workflow;
  const ref = detail.reference;
  const v = detail.lockVersion;
  const submit = useAction<TestimonialDetail>(done);
  const restore = useAction<TestimonialDetail>(done);
  const { session } = useAdminSession();
  const mayPublish = session.state === "authenticated" && session.user.permissions.publishTestimonials;
  const steps: ReactNode[] = [];
  if (w.canEdit)
    steps.push(
      <Step key="edit" title="Change">
        <div>
          <Link href={`/admin/testimonials/${ref}/edit`} className={linkButton}>
            Change the testimonial
          </Link>
        </div>
      </Step>,
    );
  if (w.canSubmit)
    steps.push(
      <Step key="submit" title="Send for review">
        <p className="text-sm text-slate-text">A different Publisher or Super Admin then approves and publishes it.</p>
        <div>
          <AdminButton busy={submit.busy} onClick={() => submit.run(() => submitForReview(ref, v), "Sent for review.")}>
            Send for review
          </AdminButton>
        </div>
        <ProblemBox problem={submit.problem} onReload={onReload} />
      </Step>,
    );
  if (detail.status === "in_review" && mayPublish)
    steps.push(
      <Step key="publish" title="Approve and publish">
        <PublishStep detail={detail} done={done} onReload={onReload} />
      </Step>,
    );
  if (w.canReturn)
    steps.push(
      <Step key="return" title="Return to draft">
        <NoteStep
          label="Return to draft"
          title="Return this testimonial to draft?"
          explain="It can then be changed and sent for review again."
          confirmLabel="Return to draft"
          call={(note) => returnToDraft(ref, v, note)}
          message="Returned to draft."
          done={done}
          onReload={onReload}
        />
      </Step>,
    );
  if (w.canUnpublish)
    steps.push(
      <Step key="unpublish" title="Unpublish">
        <NoteStep
          label="Unpublish"
          title="Unpublish this testimonial?"
          explain="One person can do this. It can be changed and sent for review again afterwards."
          confirmLabel="Unpublish"
          call={(note) => unpublishTestimonial(ref, v, note)}
          message="Unpublished."
          done={done}
          onReload={onReload}
        />
      </Step>,
    );
  if (w.canArchive)
    steps.push(
      <Step key="archive" title="Archive">
        <NoteStep
          label="Archive"
          title="Archive this testimonial?"
          explain="It is kept, not deleted, and can be restored from the archive later."
          confirmLabel="Archive"
          call={(note) => archiveTestimonial(ref, v, note)}
          message="Archived."
          done={done}
          onReload={onReload}
        />
      </Step>,
    );
  if (w.canRestore)
    steps.push(
      <Step key="restore" title="Restore from the archive">
        <div>
          <AdminButton tone="outline" busy={restore.busy} onClick={() => restore.run(() => restoreTestimonial(ref, v), "Restored as a draft.")}>
            Restore as a draft
          </AdminButton>
        </div>
        <ProblemBox problem={restore.problem} onReload={onReload} />
      </Step>,
    );
  if (w.canEditReviewDate && !w.canEdit)
    steps.push(
      <Step key="review" title="Consent review reminder">
        <ReviewDateStep detail={detail} done={done} onReload={onReload} />
      </Step>,
    );
  if (w.canWithdrawConsent)
    steps.push(
      <Step key="withdraw" title="Consent withdrawn">
        <p className="text-sm text-slate-text">If the person (or their parent or guardian) withdraws consent, record it here at once.</p>
        <WithdrawStep detail={detail} done={done} onReload={onReload} />
      </Step>,
    );
  return (
    <Panel title="What you can do">
      {steps.length ? (
        <div className="flex flex-col gap-4">{steps}</div>
      ) : (
        <p className="text-sm text-slate-text">
          {detail.consent.withdrawn
            ? "Consent was withdrawn. This testimonial is archived for good and can never be published again."
            : "Your role can view this testimonial but not change it."}
        </p>
      )}
    </Panel>
  );
}

/* --- History ------------------------------------------------------------------------------- */

const show = (value: unknown): string => {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "object") return "id" in (value as object) ? `Photo, version ${(value as { version: number }).version}` : JSON.stringify(value);
  return String(value);
};

function changes(entry: Snapshot, before: Snapshot | null) {
  if (!before) return [];
  return Object.keys(entry)
    .filter((key) => JSON.stringify(entry[key]) !== JSON.stringify(before[key]) && entry[key] !== null)
    .map((key) => ({ key, from: before[key], to: entry[key] }));
}

function RestoreVersion({
  detail,
  entry,
  done,
  onReload,
}: {
  detail: TestimonialDetail;
  entry: HistoryEntry;
  done: Done;
  onReload: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [approved, setApproved] = useState(false);
  const [note, setNote] = useState("");
  const textDiffers = entry.snapshot.text !== detail.text;
  const needsApproval = detail.wordingLocked && textDiffers;
  const action = useAction<TestimonialDetail>((value, message) => {
    setOpen(false);
    done(value, message);
  });
  return (
    <>
      <AdminButton tone="outline" onClick={() => setOpen(true)}>
        Restore version {entry.number}
      </AdminButton>
      <ConfirmDialog
        open={open}
        title={`Bring back version ${entry.number}?`}
        confirmLabel="Restore this version"
        busy={action.busy}
        confirmDisabled={needsApproval && (!approved || !note.trim())}
        onCancel={() => {
          setOpen(false);
          action.clear();
        }}
        onConfirm={() =>
          action.run(
            () =>
              restoreRevision(detail.reference, entry.number, {
                lockVersion: detail.lockVersion,
                ...(needsApproval ? { personApprovedWording: approved, wordingNote: note } : {}),
              }),
            `Version ${entry.number} restored.`,
          )
        }
      >
        <div className="flex flex-col gap-3">
          <p>
            The name, role, class, programme, wording and photo of that version come back as a new change. The consent
            record and the under-18 setting stay as they are now.
          </p>
          {needsApproval && (
            <>
              <Checkbox label="The person approved going back to that wording" checked={approved} onChange={setApproved} />
              <TextArea label="Why the wording changes back" value={note} onChange={setNote} maxLength={NOTE_MAX} rows={2} />
            </>
          )}
          <ProblemBox problem={action.problem} onReload={onReload} />
        </div>
      </ConfirmDialog>
    </>
  );
}

function History({ detail, history, done, onReload }: { detail: TestimonialDetail; history: TestimonialHistory | null; done: Done; onReload: () => void }) {
  if (!history)
    return (
      <Panel title="History">
        <p role="status" className="flex items-center gap-2 text-sm text-slate-text">
          <Spinner /> Loading the history…
        </p>
      </Panel>
    );
  const ordered = history.entries; // newest first
  return (
    <Panel title="History" description="Every change is kept. Nothing here can be changed or deleted.">
      <ol className="flex flex-col divide-y divide-line">
        {ordered.map((entry, index) => {
          const before = ordered[index + 1]?.snapshot ?? null;
          const diff = changes(entry.snapshot, before);
          return (
            <li key={entry.number} className="flex flex-col gap-2 py-4 first:pt-0">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <span className="font-semibold text-navy">
                  {entry.number}. {entry.actionLabel}
                </span>
                <span className="text-sm text-slate-text">{formatDateTime(entry.at)}</span>
                <span className="text-sm text-slate-text">{entry.by ?? "Removed account"}</span>
                {entry.claimsConfirmed && <Badge tone="green">No claims confirmed</Badge>}
                {entry.personApprovedWording && <Badge tone="navy">Person approved the wording</Badge>}
              </div>
              {entry.note && <p className="text-sm whitespace-pre-line text-navy">{entry.note}</p>}
              {entry.claimReviewReason && (
                <p className="text-sm text-navy">
                  <span className="font-semibold">Reason the flagged words are not a claim: </span>
                  {entry.claimReviewReason}
                </p>
              )}
              {diff.length > 0 && (
                <details className="rounded-xl border border-line bg-mist/60 px-4 py-2">
                  <summary className="cursor-pointer text-sm font-semibold text-blue-bright focus-visible:ring-2 focus-visible:ring-blue-bright focus-visible:outline-none">
                    Compare with version {entry.number - 1} ({diff.length} {diff.length === 1 ? "change" : "changes"})
                  </summary>
                  <table className="mt-2 w-full text-left text-sm">
                    <caption className="sr-only">Changes in version {entry.number}</caption>
                    <thead>
                      <tr className="text-xs text-slate-text uppercase">
                        <th scope="col" className="py-1 pr-3">Field</th>
                        <th scope="col" className="py-1 pr-3">Before</th>
                        <th scope="col" className="py-1">After</th>
                      </tr>
                    </thead>
                    <tbody>
                      {diff.map((row) => (
                        <tr key={row.key} className="border-t border-line align-top">
                          <th scope="row" className="py-1.5 pr-3 font-semibold text-navy">
                            {FIELD_LABELS[row.key] ?? row.key}
                          </th>
                          <td className="py-1.5 pr-3 break-words whitespace-pre-line text-slate-text">{show(row.from)}</td>
                          <td className="py-1.5 break-words whitespace-pre-line text-navy">{show(row.to)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </details>
              )}
              {entry.restorable && (
                <div>
                  <RestoreVersion detail={detail} entry={entry} done={done} onReload={onReload} />
                </div>
              )}
            </li>
          );
        })}
      </ol>
    </Panel>
  );
}

/* --- The screen ---------------------------------------------------------------------------- */

function Content({
  detail,
  history,
  notice,
  done,
  onReload,
}: {
  detail: TestimonialDetail;
  history: TestimonialHistory | null;
  notice: string;
  done: Done;
  onReload: () => void;
}) {
  const c = detail.consent;
  const w = detail.workflow;
  return (
    <>
      <PageTitle
        title={detail.reference}
        description="Testimonials are not shown on the website yet."
        actions={
          <Link href="/admin/testimonials" className={linkButton}>
            All testimonials
          </Link>
        }
      />
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge status={detail.status} />
        {c.subjectIsMinor && <Badge tone="gold">Under 18: parent or guardian consent</Badge>}
        {c.withdrawn ? <Badge tone="red">Consent withdrawn</Badge> : c.complete ? <Badge tone="green">Consent complete</Badge> : <Badge tone="gold">Consent incomplete</Badge>}
        {c.reviewDue && <Badge tone="gold">Consent review reminder</Badge>}
      </div>
      {notice && (
        <p className="rounded-xl border border-line bg-mist px-4 py-3 text-sm text-navy">
          <span className="font-semibold">Last change: </span>
          {notice}
        </p>
      )}
      {w.waitingForAnotherPerson && (
        <Alert tone="info" title="Waiting for another person">
          {w.ownChanges
            ? "You prepared or changed this testimonial, so a different Publisher or Super Admin must approve and publish it."
            : "A Publisher or Super Admin must review and approve it."}
        </Alert>
      )}
      {c.withdrawn && (
        <Alert tone="info" title="Consent withdrawn">
          Recorded {formatDateTime(c.withdrawn.at)}
          {c.withdrawn.by ? ` by ${c.withdrawn.by}` : ""}. Archived for good: it can never be restored or published again.
          {c.withdrawn.note ? ` Note: ${c.withdrawn.note}` : ""}
        </Alert>
      )}
      <ClaimsWarning claims={detail.claims} />
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="flex flex-col gap-6">
          <Panel title="Details">
            <Facts
              items={[
                ["Person's name", detail.personName],
                ["Name shown as", `${NAME_LABELS[detail.nameDisplay] ?? detail.nameDisplay}${detail.displayLabel ? `: ${detail.displayLabel}` : ""}`],
                ["Role", ROLE_LABELS[detail.personRole] ?? detail.personRole],
                ["Class", detail.classNumber ? `Class ${detail.classNumber}` : <NotGiven key="c">No class</NotGiven>],
                ["Programme", detail.programme?.name ?? <NotGiven key="p">No programme</NotGiven>],
                ["Wording", `${detail.text}\n(${detail.textLength} characters)`],
                ...(detail.originalText && detail.originalText !== detail.text
                  ? ([["Original wording", detail.originalText]] as [string, ReactNode][])
                  : []),
                [
                  "Photo",
                  detail.photo ? (
                    `${detail.photo.name ?? "Photo"} (${detail.photo.width} × ${detail.photo.height})${detail.photo.inBin ? ", in the recycle bin" : ""}`
                  ) : (
                    <NotGiven key="ph">No photo</NotGiven>
                  ),
                ],
                ["Prepared by", `${detail.createdBy ?? "Removed account"}, ${formatDateTime(detail.createdAt)}`],
                ["Last changed", formatDateTime(detail.updatedAt)],
                ...(detail.publishedAt
                  ? ([["Last published", `${formatDateTime(detail.publishedAt)}${detail.publishedBy ? ` by ${detail.publishedBy}` : ""}`]] as [string, ReactNode][])
                  : []),
              ]}
            />
          </Panel>
          <Panel
            title="Consent"
            description={c.privateDetailsHidden ? "The name of the person who gave consent and the proof reference are shown only to people who can edit or publish." : undefined}
          >
            <Facts
              items={[
                ["Under 18", c.subjectIsMinor ? "Yes: parent or guardian consent; no photograph" : "No"],
                ["Consent given by", c.givenBy ? GIVEN_BY[c.givenBy] ?? c.givenBy : <NotGiven key="g" />],
                ["Name of the person who gave consent", c.privateDetailsHidden ? <NotGiven key="n">Hidden for your role</NotGiven> : c.giverName || <NotGiven key="n2" />],
                ["Consent date", c.date ?? <NotGiven key="d" />],
                ["Method", c.method ? METHODS[c.method] ?? c.method : <NotGiven key="m" />],
                ["Where the proof is kept", c.privateDetailsHidden ? <NotGiven key="r">Hidden for your role</NotGiven> : c.proofReference || <NotGiven key="r2" />],
                ["Scope", c.scope || <NotGiven key="s" />],
                ["Review date (reminder only)", c.reviewDate ? `${c.reviewDate}${c.reviewDue ? " — due soon or past" : ""}` : <NotGiven key="rv">None</NotGiven>],
              ]}
            />
            {!c.complete && !c.withdrawn && (
              <p className="mt-4 text-sm font-semibold text-[#7a5c1e]">
                Still needed before publication: {c.missing.map((m) => FIELD_LABELS[m] ?? m).join(", ")}.
              </p>
            )}
          </Panel>
          <History detail={detail} history={history} done={done} onReload={onReload} />
        </div>
        <div className="flex flex-col gap-6 xl:sticky xl:top-6 xl:self-start">
          <section aria-labelledby="preview-heading" className="flex flex-col gap-3">
            <h2 id="preview-heading" className="text-base font-bold text-navy">
              Preview
            </h2>
            <PreviewCard
              displayName={detail.preview.displayName}
              caption={detail.preview.caption}
              text={detail.preview.text}
              photoUrl={detail.photo?.files.squareSmall}
            />
          </section>
          <Workflow detail={detail} done={done} onReload={onReload} />
        </div>
      </div>
    </>
  );
}

export function TestimonialDetailModule({ reference }: { reference: string }) {
  const { session } = useAdminSession();
  const mayView = session.state === "authenticated" && session.user.permissions.viewTestimonials;
  const valid = REFERENCE_PATTERN.test(reference);
  const [detail, setDetail] = useState<TestimonialDetail | null>(null);
  const [history, setHistory] = useState<TestimonialHistory | null>(null);
  const [error, setError] = useState<{ message: string; status: number } | null>(valid ? null : { message: "", status: 404 });
  const [notice, setNotice] = useState("");
  const toast = useToast();

  const refreshHistory = useCallback(() => {
    loadHistory(reference)
      .then(setHistory)
      .catch(() => setHistory(null));
  }, [reference]);

  const done = useCallback(
    (next: TestimonialDetail, message: string) => {
      setDetail(next);
      setNotice(message);
      toast(message);
      refreshHistory();
    },
    [toast, refreshHistory],
  );
  const reload = useCallback(() => {
    loadTestimonial(reference)
      .then((next) => done(next, "Reloaded: this is the latest version. Check it before trying again."))
      .catch((err) => toast(describeError(err, "this testimonial"), "error"));
  }, [reference, done, toast]);

  useEffect(() => {
    if (!valid || !mayView) return;
    let alive = true;
    Promise.all([loadTestimonial(reference), loadHistory(reference)])
      .then(([d, h]) => {
        if (!alive) return;
        // Next keeps a visited screen's state; an old notice must not outlive a fresh load.
        setNotice("");
        setDetail(d);
        setHistory(h);
      })
      .catch(
        (err) =>
          alive &&
          setError({ message: describeError(err, "this testimonial"), status: err instanceof AdminApiError ? err.status : 0 }),
      );
    return () => {
      alive = false;
    };
  }, [reference, valid, mayView]);

  const back = (
    <Link href="/admin/testimonials" className={linkButton}>
      Back to all testimonials
    </Link>
  );
  if (!mayView)
    return (
      <>
        <PageTitle title="Testimonial" />
        <Alert tone="error">Your role cannot open testimonials. Ask a Super Admin if you need access.</Alert>
        <div>{back}</div>
      </>
    );
  if (error?.status === 404)
    return (
      <>
        <PageTitle title="Testimonial not found" />
        <EmptyState title="There is no testimonial with this reference">{back}</EmptyState>
      </>
    );
  if (error)
    return (
      <>
        <PageTitle title="Testimonial" />
        <Alert tone="error">{error.message}</Alert>
        <div>{back}</div>
      </>
    );
  if (!detail)
    return (
      <p role="status" className="flex items-center gap-2 text-sm text-slate-text">
        <Spinner /> Loading the testimonial…
      </p>
    );
  return <Content detail={detail} history={history} notice={notice} done={done} onReload={reload} />;
}
