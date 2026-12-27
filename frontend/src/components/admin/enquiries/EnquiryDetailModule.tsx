"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type ReactNode } from "react";

import { linkButton } from "@/components/admin/cms";
import { describeError, EnquiryStatusBadge, RetentionNote } from "@/components/admin/enquiries/parts";
import {
  DuplicateActions,
  HandlingActions,
  NoteForm,
  PrivacyActions,
  type Act,
} from "@/components/admin/enquiries/EnquiryActions";
import { Alert, Badge, EmptyState, PageTitle, Panel, Spinner, useToast } from "@/components/admin/ui";
import { AdminApiError, formatDateTime } from "@/lib/admin/api";
import { useAdminSession } from "@/lib/admin/session";
import {
  FIELD_NAMES,
  loadEnquiry,
  loadOverview,
  METHOD_LABELS,
  PRIVACY_TONE,
  REFERENCE_PATTERN,
  STATUS_LABELS,
  type Brief,
  type Choice,
  type EnquiryDetail,
  type PrivacyRequestRecord,
  type Staff,
} from "@/lib/admin/enquiries";

/* --- Small pieces -------------------------------------------------------------------------- */

function Facts({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-[minmax(10rem,auto)_1fr]">
      {items.map(([term, value]) => (
        <div key={term} className="contents">
          <dt className="text-sm font-semibold text-slate-text">{term}</dt>
          <dd className="min-w-0 text-sm break-words text-navy">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function NotGiven() {
  return <span className="text-slate-text">Not given</span>;
}

function EnquiryLink({ brief }: { brief: Brief }) {
  return (
    <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <Link
        href={`/admin/enquiries/${brief.reference}`}
        className="rounded font-mono font-semibold text-blue-bright hover:underline focus-visible:ring-2 focus-visible:ring-blue-bright focus-visible:outline-none"
      >
        {brief.reference}
      </Link>
      <span className="text-slate-text">{brief.formLabel}</span>
      <span className="text-slate-text">{formatDateTime(brief.receivedAt)}</span>
      <EnquiryStatusBadge status={brief.status} label={brief.statusLabel} />
    </span>
  );
}

/** The submitted value, in the wording the form showed when it was sent. */
function submittedValue(field: EnquiryDetail["fields"][number]) {
  if (field.display) return field.display;
  if (field.value === "" || field.value === null || field.value === undefined) return <NotGiven />;
  if (typeof field.value === "boolean") return field.value ? "Yes" : "No";
  if (field.key === "student_class") return `Class ${field.value}`;
  return String(field.value);
}

/** An additional answer: the wording of the chosen option, the value, or why it is empty. */
function additionalValue(answer: EnquiryDetail["additionalAnswers"][number]) {
  if (answer.emptied) return <span className="text-slate-text">Emptied at the person&rsquo;s request</span>;
  if (answer.value === "" || answer.value === null) return <NotGiven />;
  if (answer.type === "select" && answer.choiceLabel) return answer.choiceLabel;
  return String(answer.value);
}

/* --- History ------------------------------------------------------------------------------- */

function choiceLabel(choices: Choice[], value: string) {
  return choices.find((c) => c.value === value)?.label ?? value;
}

function historyChange(event: EnquiryDetail["history"][number], detail: EnquiryDetail): string {
  const { choices } = detail.privacy;
  switch (event.kind) {
    case "status_changed":
      return `${STATUS_LABELS[event.from] ?? event.from} → ${STATUS_LABELS[event.to] ?? event.to}`;
    case "assigned":
      return event.from ? `${event.from} → ${event.to}` : `To ${event.to}`;
    case "unassigned":
      return event.from ? `Was ${event.from}` : "";
    case "marked_duplicate":
      return event.from ? `Duplicate of ${event.to} (was ${event.from})` : `Duplicate of ${event.to}`;
    case "duplicate_cleared":
      return event.from ? `Was a duplicate of ${event.from}` : "";
    case "corrected": {
      const extra = Object.fromEntries(detail.additionalAnswers.map((a) => [a.field, a.label]));
      return event.fields.length ? `Changed: ${event.fields.map((f) => FIELD_NAMES[f] ?? extra[f] ?? f).join(", ")}` : "";
    }
    case "privacy_recorded":
      return event.to ? `Reason: ${choiceLabel(choices.reason, event.to)}` : "";
    case "privacy_verified":
      return event.to ? (METHOD_LABELS[event.to] ?? event.to) : "";
    case "privacy_declined":
      return event.to ? `Reason: ${choiceLabel(choices.declineReason, event.to)}` : "";
    default:
      return "";
  }
}

function HistoryList({ detail }: { detail: EnquiryDetail }) {
  if (!detail.history.length)
    return <p className="text-sm text-slate-text">No changes yet. Received {formatDateTime(detail.receivedAt)}.</p>;
  return (
    <ol className="flex flex-col gap-3">
      {detail.history.map((event, index) => {
        const change = historyChange(event, detail);
        return (
          <li key={index} className="rounded-xl border border-line px-4 py-3 text-sm">
            <p className="font-semibold text-navy">{event.label}</p>
            {change && <p className="mt-0.5 break-words text-navy">{change}</p>}
            <p className="mt-1 text-xs text-slate-text">
              {formatDateTime(event.occurredAt)} · {event.actor ?? "Account removed"}
            </p>
          </li>
        );
      })}
    </ol>
  );
}

/* --- Privacy requests (read-only here; the actions come in Stage 4B-6) --------------------- */

function PrivacyRequestCard({ request }: { request: PrivacyRequestRecord }) {
  const steps: [string, ReactNode][] = [
    ["Request from", request.requesterLabel],
    ["Received through", request.channelLabel],
  ];
  if (request.sourceReference) steps.push(["General Contact reference", request.sourceReference]);
  steps.push(["Reason", request.reasonLabel]);
  if (request.note) steps.push(["Staff note", <span key="note" className="whitespace-pre-line">{request.note}</span>]);
  steps.push(["Recorded", `${formatDateTime(request.recordedAt)} · ${request.recordedBy ?? "Account removed"}`]);
  if (request.verifiedAt)
    steps.push([
      "Verified",
      `${formatDateTime(request.verifiedAt)} · ${request.verifiedBy ?? "Account removed"} · ${request.verificationMethodLabel ?? ""}`,
    ]);
  if (request.completedAt)
    steps.push([
      "Correction applied",
      `${formatDateTime(request.completedAt)} · ${request.completedBy ?? "Account removed"}`,
    ]);
  if (request.correctedFields.length)
    steps.push(["Fields corrected", request.correctedFields.map((f) => FIELD_NAMES[f] ?? f).join(", ")]);
  if (request.declinedAt)
    steps.push([
      "Declined",
      `${formatDateTime(request.declinedAt)} · ${request.declinedBy ?? "Account removed"} · ${request.declineReasonLabel ?? ""}`,
    ]);
  return (
    <li className="rounded-xl border border-line p-4">
      <p className="mb-3 flex flex-wrap items-center gap-2">
        <span className="font-semibold text-navy">Correction request</span>
        <Badge tone={PRIVACY_TONE[request.status] ?? "slate"}>{request.statusLabel}</Badge>
      </p>
      <Facts items={steps} />
    </li>
  );
}

function PrivacyPanel({ detail, actions }: { detail: EnquiryDetail; actions: Actions | null }) {
  const { privacy } = detail;
  return (
    <Panel
      title="Privacy requests"
      description="Correction requests about this enquiry. A request must be verified, and a correction applied by a different staff member."
    >
      <div className="flex flex-col gap-4">
        {privacy.requests.length ? (
          <ul className="flex flex-col gap-3">
            {privacy.requests.map((request) => (
              <PrivacyRequestCard key={request.id} request={request} />
            ))}
          </ul>
        ) : (
          <p className="text-sm text-slate-text">No privacy requests have been recorded for this enquiry.</p>
        )}
        {privacy.hasOpenRequest && (
          <Alert tone="info">This enquiry has an open request. Only one may be open at a time.</Alert>
        )}
        {actions && (
          <PrivacyActions
            key={`${detail.lockVersion}:${privacy.requests.map((r) => r.status).join(",")}`}
            detail={detail}
            me={actions.me}
            act={actions.act}
          />
        )}
        <p className="text-sm text-slate-text">
          Details that can be corrected on this form:{" "}
          {privacy.correctable.map((f) => f.label).join(", ") || "none"}.
        </p>
        <RetentionNote message={privacy.retention} />
      </div>
    </Panel>
  );
}

/* --- The screen ---------------------------------------------------------------------------- */

/** Present when the signed-in role may change enquiries (Super Admin, Enquiry Manager). */
type Actions = { staff: Staff[] | null; me: { id: number; email: string }; act: Act; notice: string };

function Content({ detail, actions }: { detail: EnquiryDetail; actions: Actions | null }) {
  const guardian = detail.record.guardianConfirmed;
  const { duplicates } = detail;
  return (
    <>
      <PageTitle
        title={`Enquiry ${detail.reference}`}
        description={`${detail.formLabel}, received ${formatDateTime(detail.receivedAt)}. Opening this enquiry is recorded in the audit log.`}
        actions={
          <Link href="/admin/enquiries" className={linkButton}>
            All enquiries
          </Link>
        }
      />
      {/* Announced by the toast; this copy stays visible (not a second live region). */}
      {actions?.notice && (
        <p className="rounded-xl border border-emerald-700/25 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          <span className="font-semibold">Last change: </span>
          {actions.notice}
        </p>
      )}
      <div className="grid gap-6 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div className="flex min-w-0 flex-col gap-6">
          <Panel title="Submitted details" description="Exactly as sent, in the order the form asks for them.">
            <Facts items={detail.fields.map((field) => [field.label, submittedValue(field)])} />
          </Panel>
          {detail.additionalAnswers.length > 0 && (
            <Panel
              title="Additional answers"
              description="Answers to the form's additional fields, with the labels the form showed when it was sent."
            >
              <Facts
                items={detail.additionalAnswers.map((answer) => [
                  answer.label,
                  <span key={answer.field}>
                    {additionalValue(answer)}
                    {answer.required && <span className="mt-0.5 block text-xs text-slate-text">Required on the form</span>}
                  </span>,
                ])}
              />
            </Panel>
          )}
          <Panel title="Form record">
            <Facts
              items={[
                ["Reference", <span key="ref" className="font-mono">{detail.reference}</span>],
                ["Form", detail.formLabel],
                ["Received", formatDateTime(detail.receivedAt)],
                ["Form version", detail.record.formVersion || "—"],
                ["Privacy notice version", detail.record.privacyNoticeVersion || "—"],
                ["Privacy notice acknowledged", formatDateTime(detail.record.privacyAcknowledgedAt)],
                ...(detail.record.fieldSet
                  ? ([["Field list", `Published version ${detail.record.fieldSet}`]] as [string, ReactNode][])
                  : []),
                ...(guardian === null
                  ? []
                  : ([
                      [
                        "Parent or guardian tick-box",
                        <span key="guardian">
                          {guardian ? "Ticked" : "Not ticked"}
                          <span className="mt-1 block text-xs text-slate-text">
                            The student ticked this box on the form. It is not verified consent: nobody has checked it
                            with a parent or guardian.
                          </span>
                        </span>,
                      ],
                    ] as [string, ReactNode][])),
              ]}
            />
          </Panel>
          <Panel title="Notes" description="Staff notes are added, never edited or removed.">
            {detail.notes.length ? (
              <ol className="flex flex-col gap-3">
                {detail.notes.map((note) => (
                  <li key={note.id} className="rounded-xl border border-line px-4 py-3">
                    <p className="text-sm break-words whitespace-pre-line text-navy">{note.body}</p>
                    <p className="mt-1 text-xs text-slate-text">
                      {formatDateTime(note.createdAt)} · {note.author ?? "Account removed"}
                    </p>
                  </li>
                ))}
              </ol>
            ) : (
              <p className="text-sm text-slate-text">No notes yet.</p>
            )}
            {actions && <NoteForm detail={detail} act={actions.act} />}
          </Panel>
          <PrivacyPanel detail={detail} actions={actions} />
        </div>
        <div className="flex min-w-0 flex-col gap-6">
          <Panel title="Handling">
            <Facts
              items={[
                ["Status", <EnquiryStatusBadge key="status" status={detail.status} label={detail.statusLabel} />],
                [
                  "Assigned to",
                  detail.assignedTo ? (
                    <span key="assignee">
                      {detail.assignedTo.name}
                      {detail.assignedTo.email && detail.assignedTo.email !== detail.assignedTo.name && (
                        <span className="block text-xs text-slate-text">{detail.assignedTo.email}</span>
                      )}
                    </span>
                  ) : (
                    <span key="assignee" className="text-slate-text">No one</span>
                  ),
                ],
              ]}
            />
            {actions && (
              <div className="mt-5 border-t border-line pt-5">
                <HandlingActions
                  key={detail.lockVersion}
                  detail={detail}
                  staff={actions.staff}
                  me={actions.me}
                  act={actions.act}
                />
              </div>
            )}
          </Panel>
          <Panel title="Duplicates" description="Possible duplicates share the exact mobile number or email address. Enquiries are never merged.">
            <div className="flex flex-col gap-4 text-sm">
              <div>
                <h3 className="mb-1 font-semibold text-slate-text">Marked as a duplicate of</h3>
                {duplicates.duplicateOf ? <EnquiryLink brief={duplicates.duplicateOf} /> : <p className="text-slate-text">Not marked.</p>}
              </div>
              {duplicates.markedDuplicates.length > 0 && (
                <div>
                  <h3 className="mb-1 font-semibold text-slate-text">Marked as duplicates of this enquiry</h3>
                  <ul className="flex flex-col gap-2">
                    {duplicates.markedDuplicates.map((brief) => (
                      <li key={brief.reference}>
                        <EnquiryLink brief={brief} />
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              <div>
                <h3 className="mb-1 font-semibold text-slate-text">
                  Possible duplicates{duplicates.possibleTotal ? ` (${duplicates.possibleTotal})` : ""}
                </h3>
                {duplicates.possible.length ? (
                  <ul className="flex flex-col gap-2">
                    {duplicates.possible.map((brief) => (
                      <li key={brief.reference} className="flex flex-col gap-0.5">
                        <EnquiryLink brief={brief} />
                        <span className="text-xs text-slate-text">
                          Same {brief.matchedOn.map((m) => (m === "mobile" ? "mobile number" : "email address")).join(" and ")}
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-slate-text">None found.</p>
                )}
                {duplicates.possibleTotal > duplicates.possible.length && (
                  <p className="mt-2 text-xs text-slate-text">
                    Showing the newest {duplicates.possible.length}. Filter the list by &ldquo;Possible duplicates&rdquo; to see more.
                  </p>
                )}
              </div>
              {actions && <DuplicateActions key={detail.lockVersion} detail={detail} act={actions.act} />}
            </div>
          </Panel>
          <Panel title="Activity history" description="Every change, oldest first. Viewing is recorded in the audit log.">
            <HistoryList detail={detail} />
          </Panel>
        </div>
      </div>
    </>
  );
}

export function EnquiryDetailModule({ reference }: { reference: string }) {
  const valid = REFERENCE_PATTERN.test(reference);
  const [detail, setDetail] = useState<EnquiryDetail | null>(null);
  const [error, setError] = useState<{ message: string; status: number } | null>(
    valid ? null : { message: "", status: 404 },
  );

  const { session } = useAdminSession();
  const user = session.state === "authenticated" ? session.user : null;
  const canChange = Boolean(user?.permissions.changeEnquiries);
  const toast = useToast();
  const [staff, setStaff] = useState<Staff[] | null>(null);
  const [notice, setNotice] = useState("");

  // The accounts that may be given enquiries come with the overview.
  useEffect(() => {
    if (!canChange) return;
    let alive = true;
    loadOverview()
      .then((value) => alive && setStaff(value.staff))
      .catch(() => alive && setStaff([]));
    return () => {
      alive = false;
    };
  }, [canChange]);

  const done = useCallback(
    (next: EnquiryDetail, message: string) => {
      setDetail(next);
      setNotice(message);
      toast(message);
    },
    [toast],
  );
  const reload = useCallback(() => {
    loadEnquiry(reference)
      .then((next) => done(next, "Reloaded: this is the latest version of the enquiry. Check it before trying again."))
      .catch((err) => toast(describeError(err, "this enquiry"), "error"));
  }, [reference, done, toast]);

  useEffect(() => {
    if (!valid) return;
    let alive = true;
    loadEnquiry(reference)
      .then((value) => alive && setDetail(value))
      .catch(
        (err) =>
          alive &&
          setError({
            message: describeError(err, "this enquiry"),
            status: err instanceof AdminApiError ? err.status : 0,
          }),
      );
    return () => {
      alive = false;
    };
  }, [reference, valid]);

  if (error?.status === 404)
    return (
      <>
        <PageTitle title="Enquiry not found" />
        <EmptyState title="There is no enquiry with this reference">
          <Link href="/admin/enquiries" className={linkButton}>
            Back to all enquiries
          </Link>
        </EmptyState>
      </>
    );
  if (error)
    return (
      <>
        <PageTitle title="Enquiry" />
        <Alert tone="error">{error.message}</Alert>
        <div>
          <Link href="/admin/enquiries" className={linkButton}>
            Back to all enquiries
          </Link>
        </div>
      </>
    );
  if (!detail)
    return (
      <p role="status" className="flex items-center gap-2 text-sm text-slate-text">
        <Spinner /> Loading the enquiry…
      </p>
    );
  const actions =
    canChange && user ? { staff, me: { id: user.id, email: user.email }, act: { done, reload }, notice } : null;
  return <Content detail={detail} actions={actions} />;
}
