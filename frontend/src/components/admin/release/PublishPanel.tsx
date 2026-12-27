"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { AdminButton, Alert, ConfirmDialog, Field, Panel, useToast } from "@/components/admin/ui";
import { adminApi, AdminApiError } from "@/lib/admin/api";
import type { EditablePage } from "@/lib/admin/editor";
import { isFirstForCorePage, type Checks, type Report } from "@/lib/admin/release";

import { SecondPerson, secondPersonReason } from "./SecondPerson";
import { Understood } from "./Understood";

/** What must be right before publishing, and the publish button itself. */
export function PublishPanel({
  page,
  checks,
  report,
  mayPublish,
  onChanged,
}: {
  page: EditablePage;
  checks: Checks;
  /** Null while the draft is compared with something other than the usual version. */
  report: Report | null;
  mayPublish: boolean;
  onChanged: () => void;
}) {
  const toast = useToast();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState("");
  const [understood, setUnderstood] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  /** Form Field Manager: what publishing would newly collect or require, once the server asks. */
  const [collected, setCollected] = useState<string[] | null>(null);
  const [privacyConfirmed, setPrivacyConfirmed] = useState(false);

  const current = page.isPublished && !page.hasUnpublishedChanges;
  const blocked = secondPersonReason(page.approval) !== null;
  const ready = !current && !blocked && !checks.problems.length && !checks.unapproved.length;
  const first = isFirstForCorePage(page);
  const changed = report?.sections.filter((item) => item.state !== "same").length ?? 0;
  const waiting = checks.unapproved.length;

  const publish = async () => {
    setBusy(true);
    setError(null);
    try {
      await adminApi(`cms/pages/${page.id}/publish`, {
        method: "POST",
        body: { lockVersion: page.lockVersion, note, ...(collected && privacyConfirmed && { privacyConfirmed: true }) },
      });
      toast(`${page.title} is published in this console. The public website did not change yet.`);
      setOpen(false); // Next.js keeps this screen: an open window would come back with it
      router.push(`/admin/pages/${page.id}`);
    } catch (problem) {
      if (problem instanceof AdminApiError && problem.code === "privacy_confirmation_required") {
        // Nothing was published: the publisher must confirm the privacy notice first.
        setCollected(problem.errors.map((item) => item.message));
        setPrivacyConfirmed(false);
        setBusy(false);
        return;
      }
      setError(problem instanceof AdminApiError ? problem.message : "Something went wrong. Please try again.");
      if (problem instanceof AdminApiError && problem.status === 409) onChanged();
    }
    setBusy(false);
  };

  return (
    <Panel title="Ready to publish?">
      <div className="flex flex-col gap-4 text-sm text-navy">
        {current && <Alert tone="success">The published version is already the same as the draft.</Alert>}
        {checks.problems.length > 0 && (
          <Alert tone="error" title="These problems must be fixed first">
            <ul className="list-disc pl-5">
              {checks.problems.map((problem) => (
                <li key={`${problem.path} ${problem.message}`}>{problem.message}</li>
              ))}
            </ul>
          </Alert>
        )}
        {!current && waiting > 0 && (
          <Alert tone="info" title={`The wording of ${waiting} visible section${waiting === 1 ? "" : "s"} is not approved yet`}>
            <ul className="list-disc pl-5">
              {checks.unapproved.map((section) => (
                <li key={section.id}>{section.title}</li>
              ))}
            </ul>
            <p className="mt-1">A Publisher or Super Admin approves each section below. Publishing never approves wording.</p>
          </Alert>
        )}
        {!current && checks.unpublishedLinks.length > 0 && (
          <Alert tone="info" title="Links to pages that are not published">
            <p>These links will not work for visitors until the pages are published. This does not stop you.</p>
            <p className="mt-1 break-words">
              {checks.unpublishedLinks
                .map((link) => (link.title ? `${link.title} (${link.path})` : `${link.path} (there is no page with this address)`))
                .join(", ")}
            </p>
          </Alert>
        )}
        {mayPublish && !current && <SecondPerson approval={page.approval} />}
        {ready && <Alert tone="success">All checks passed. Every visible section has approved wording.</Alert>}
        {!mayPublish && <p className="text-slate-text">Only a Publisher or Super Admin can publish.</p>}
        {mayPublish && !current && (
          <div className="flex flex-wrap items-center gap-3">
            <AdminButton
              tone="primary"
              disabled={!ready}
              onClick={() => {
                setError(null);
                setNote("");
                setUnderstood(false);
                setCollected(null);
                setPrivacyConfirmed(false);
                setOpen(true);
              }}
            >
              Publish {page.title}
            </AdminButton>
            {!ready && <p className="text-slate-text">This button works when the points above are settled.</p>}
          </div>
        )}
      </div>
      <ConfirmDialog
        open={open}
        title={`Publish ${page.title}?`}
        confirmLabel={`Publish ${page.title}`}
        tone="primary"
        busy={busy}
        confirmDisabled={!ready || (first && !understood) || (collected !== null && !privacyConfirmed)}
        onConfirm={() => void publish()}
        onCancel={() => setOpen(false)}
      >
        <div className="flex flex-col gap-4">
          <p>
            Only this page is published ({page.path}).
            {changed > 0 && ` ${changed} section${changed === 1 ? " is" : "s are"} new or changed.`} The public website does not change yet: it
            still uses its original files until it is connected to this console.
          </p>
          {first && (
            <Understood checked={understood} onChange={setUnderstood}>
              This is a core page. I understand that it cannot be unpublished later, only replaced by a newer or an earlier version.
            </Understood>
          )}
          <Field id="publish-note" label="Note for the history (optional)">
            <textarea
              id="publish-note"
              value={note}
              onChange={(event) => setNote(event.target.value)}
              maxLength={300}
              rows={2}
              className="block w-full rounded-xl border border-line bg-white px-4 py-3 text-base text-navy focus-visible:border-blue-bright focus-visible:ring-4 focus-visible:ring-blue-bright/20 focus-visible:outline-none"
            />
          </Field>
          {collected && (
            <div className="flex flex-col gap-3">
              <Alert tone="info" title="This version collects information the published form did not">
                <ul className="list-disc pl-5">
                  {collected.map((line) => (
                    <li key={line}>{line}</li>
                  ))}
                </ul>
              </Alert>
              <Understood checked={privacyConfirmed} onChange={setPrivacyConfirmed}>
                I confirm that the current privacy notice covers the information listed above. The confirmation and the
                notice version are recorded in the audit log.
              </Understood>
            </div>
          )}
          {error && <Alert tone="error">{error}</Alert>}
        </div>
      </ConfirmDialog>
    </Panel>
  );
}
