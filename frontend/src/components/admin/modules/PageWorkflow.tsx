"use client";

import Link from "next/link";
import { useState } from "react";

import { AdminButton, Alert, Badge, ConfirmDialog, EmptyState, Field, Panel, useToast } from "@/components/admin/ui";
import { Pending } from "@/components/admin/cms";
import { adminApi, AdminApiError, formatDateTime } from "@/lib/admin/api";
import { useAdminData, type PageRecord, type RevisionRow } from "@/lib/admin/cms";
import { VERSION_KIND } from "@/lib/admin/release";

/** A page or a site-wide area. */
type Subject = Pick<PageRecord, "title" | "lockVersion" | "isPublished" | "hasUnpublishedChanges" | "review">;

/** Submit a saved draft for review, or send it back with a comment. Publishing has its own screen. */
export function ReviewPanel({
  page,
  api,
  mayEdit,
  mayPublish,
  onChanged,
}: {
  page: Subject;
  /** Its address in the API, for example "cms/pages/4". */
  api: string;
  mayEdit: boolean;
  mayPublish: boolean;
  onChanged: () => void;
}) {
  const toast = useToast();
  const [dialog, setDialog] = useState<"submit" | "reject" | null>(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const inReview = page.review.state === "in_review";
  const maySubmit = mayEdit && !inReview && (!page.isPublished || page.hasUnpublishedChanges);
  const mayReturn = mayPublish && inReview;
  const open = (next: "submit" | "reject") => {
    setText("");
    setError(null);
    setDialog(next);
  };
  const send = async () => {
    if (dialog === "reject" && !text.trim()) return setError("Say what should be changed.");
    setBusy(true);
    setError(null);
    try {
      await adminApi(`${api}/${dialog}`, {
        method: "POST",
        body: { lockVersion: page.lockVersion, [dialog === "submit" ? "note" : "comment"]: text },
      });
      toast(dialog === "submit" ? "Sent for review. Nothing was published." : "Sent back with your comment.");
      setDialog(null);
      onChanged();
    } catch (problem) {
      setError(problem instanceof AdminApiError ? problem.message : "Something went wrong. Please try again.");
    }
    setBusy(false);
  };

  return (
    <Panel title="Review">
      <div className="flex flex-wrap items-center justify-between gap-4 text-sm text-slate-text">
        <p className="min-w-0 flex-1 basis-64">
          {inReview
            ? `Sent for review${page.review.submittedBy ? ` by ${page.review.submittedBy}` : ""} on ${formatDateTime(page.review.submittedAt)}.`
            : "When the draft is ready, send it for review. This does not publish anything."}
        </p>
        <div className="flex flex-wrap gap-2">
          {maySubmit && (
            <AdminButton tone="navy" onClick={() => open("submit")}>
              Submit for review
            </AdminButton>
          )}
          {mayReturn && (
            <AdminButton tone="outline" onClick={() => open("reject")}>
              Request changes
            </AdminButton>
          )}
        </div>
      </div>
      <ConfirmDialog
        open={dialog !== null}
        title={dialog === "reject" ? `Request changes to ${page.title}` : `Submit ${page.title} for review`}
        confirmLabel={dialog === "reject" ? "Send back" : "Submit for review"}
        busy={busy}
        onConfirm={() => void send()}
        onCancel={() => setDialog(null)}
      >
        <div className="flex flex-col gap-4">
          <Field
            id="review-text"
            label={dialog === "reject" ? "What should be changed?" : "Note for the reviewer (optional)"}
            help={dialog === "reject" ? "The editor sees this comment." : "Submitting does not approve or publish anything."}
          >
            <textarea
              id="review-text"
              value={text}
              onChange={(event) => setText(event.target.value)}
              maxLength={dialog === "reject" ? 1000 : 300}
              rows={3}
              aria-describedby="review-text-help"
              className="block w-full rounded-xl border border-line bg-white px-4 py-3 text-base text-navy focus-visible:border-blue-bright focus-visible:ring-4 focus-visible:ring-blue-bright/20 focus-visible:outline-none"
            />
          </Field>
          {error && <Alert tone="error">{error}</Alert>}
        </div>
      </ConfirmDialog>
    </Panel>
  );
}

const smallLink =
  "inline-flex min-h-11 items-center rounded-xl border border-line bg-white px-3 text-sm font-semibold text-navy hover:border-navy/40 " +
  "hover:bg-mist focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none";

/** Every kept version of the page, newest first. Restoring makes a new draft from an earlier one. */
export function HistoryPanel({
  page,
  api,
  noun = "page",
  previewUrl,
  compareUrl,
  mayRestore,
  onChanged,
}: {
  page: Subject;
  api: string;
  noun?: "page" | "area";
  /** Screens for one version; null where there is nothing to see on a page. */
  previewUrl: (version: number) => string | null;
  compareUrl: (version: number) => string;
  mayRestore: boolean;
  onChanged: () => void;
}) {
  const toast = useToast();
  const [chosen, setChosen] = useState<RevisionRow | null>(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const restore = async () => {
    if (!chosen) return;
    setBusy(true);
    setFailure(null);
    try {
      await adminApi(`${api}/revisions/${chosen.number}/restore`, {
        method: "POST",
        body: { lockVersion: page.lockVersion },
      });
      toast(`Version ${chosen.number} is the draft again. Nothing was published.`);
      setChosen(null);
      onChanged();
    } catch (problem) {
      setFailure(problem instanceof AdminApiError ? problem.message : "Something went wrong. Please try again.");
    }
    setBusy(false);
  };
  const { data, error } = useAdminData<{ results: RevisionRow[] }>(`${api}/revisions`);
  const [all, setAll] = useState(false);
  const rows = data?.results ?? [];
  // The imported original is always in view.
  const shown = all ? rows : rows.filter((row, n) => n < 5 || row.kind === "import");
  return (
    <Panel
      title="Version history"
      description={`${noun === "page" ? "The original website content and every published version are" : "Every published version is"} always kept, with the newest 100 other versions.`}
    >
      {!data ? (
        <Pending error={error} label="Loading history…" />
      ) : rows.length === 0 ? (
        <EmptyState title="No version has been saved yet" />
      ) : (
        <>
          <ol className="divide-y divide-line">
            {shown.map((row) => (
              <li key={row.number} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-3 text-sm first:pt-0 last:pb-0">
                <div className="min-w-0">
                  <p className="font-semibold text-navy">
                    Version {row.number}: {VERSION_KIND[row.kind]}
                  </p>
                  {row.note && <p className="break-words text-slate-text">{row.note}</p>}
                </div>
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-slate-text">
                  {row.isLive && <Badge tone="green">Live</Badge>}
                  <span>
                    {row.author && `${row.author}, `}
                    {formatDateTime(row.createdAt)}
                  </span>
                  {previewUrl(row.number) && (
                    <Link
                      href={previewUrl(row.number)!}
                      target={`rm-preview-${api.replaceAll("/", "-")}-version`}
                      prefetch={false}
                      className={smallLink}
                    >
                      <span>
                        Preview<span className="sr-only"> version {row.number} (opens in a new tab)</span>
                      </span>
                    </Link>
                  )}
                  <Link href={compareUrl(row.number)} prefetch={false} className={smallLink}>
                    <span>
                      Compare<span className="sr-only"> the draft with version {row.number}</span>
                    </span>
                  </Link>
                  {mayRestore && row.number !== rows[0].number && (
                    <AdminButton
                      tone="outline"
                      className="min-h-10 px-3 py-1.5"
                      onClick={() => {
                        setFailure(null);
                        setChosen(row);
                      }}
                    >
                      Restore<span className="sr-only"> version {row.number}</span>
                    </AdminButton>
                  )}
                </div>
              </li>
            ))}
          </ol>
          {!all && shown.length < rows.length && (
            <AdminButton tone="ghost" className="mt-3" onClick={() => setAll(true)}>
              Show all {rows.length} versions
            </AdminButton>
          )}
          <ConfirmDialog
            open={chosen !== null}
            title={`Restore version ${chosen?.number ?? ""} of ${page.title}?`}
            confirmLabel="Restore as draft"
            busy={busy}
            onConfirm={() => void restore()}
            onCancel={() => setChosen(null)}
          >
            <p>
              The whole {noun} goes back to this version ({chosen && `${VERSION_KIND[chosen.kind]}, ${formatDateTime(chosen.createdAt)}`}). The
              current draft stays in this history, so you can return to it. The public website does not change.
            </p>
            {failure && (
              <div className="mt-3">
                <Alert tone="error">{failure}</Alert>
              </div>
            )}
          </ConfirmDialog>
        </>
      )}
    </Panel>
  );
}
