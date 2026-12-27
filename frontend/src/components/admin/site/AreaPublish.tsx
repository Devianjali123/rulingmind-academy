"use client";

import { useState } from "react";

import { SecondPerson, secondPersonReason } from "@/components/admin/release/SecondPerson";
import { Understood } from "@/components/admin/release/Understood";
import { AdminButton, Alert, ConfirmDialog, Field, Panel, useToast } from "@/components/admin/ui";
import { adminApi, AdminApiError } from "@/lib/admin/api";
import type { Report } from "@/lib/admin/release";
import { areaApi, type Area } from "@/lib/admin/site";

const MOST = 15;

/** What must be right before an area is published, and the publish button itself. */
export function AreaPublish({
  area,
  report,
  onChanged,
}: {
  area: Area;
  /** Null while the draft is compared with something other than the published version. */
  report: Report | null;
  onChanged: () => void;
}) {
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState("");
  const [accepted, setAccepted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const name = area.title.toLowerCase();
  const { problems, notices, unpublishedLinks } = area.checks;
  const current = area.isPublished && !area.hasUnpublishedChanges;
  const blocked = secondPersonReason(area.approval) !== null;
  const ready = !current && !blocked && !problems.length;
  const label = (key: string) => area.parts.find((part) => part.key === key)?.label ?? "";
  const changes = (report?.sections ?? []).flatMap(({ section, state, differences }) =>
    state === "new" ? [`${label(section.id)} (new)`] : differences.map((item) => `${label(section.id)} › ${item.label}`),
  );
  const addresses = (
    <ul className="mt-1 list-disc pl-5 break-words">
      {unpublishedLinks.map((link) => (
        <li key={link.path}>{link.title ? `${link.title} (${link.path})` : `${link.path} (there is no page with this address)`}</li>
      ))}
    </ul>
  );

  const publish = async () => {
    setBusy(true);
    setError(null);
    try {
      await adminApi(`${areaApi(area.key)}/publish`, {
        method: "POST",
        body: { lockVersion: area.lockVersion, note, confirmedLinks: unpublishedLinks.map((link) => link.path) },
      });
      toast(`${area.title} is published in this console. The public website did not change yet.`);
      setOpen(false);
      onChanged();
    } catch (problem) {
      setError(problem instanceof AdminApiError ? problem.message : "Something went wrong. Please try again.");
      setAccepted(false);
      if (problem instanceof AdminApiError && problem.status === 409) onChanged();
    }
    setBusy(false);
  };

  return (
    <Panel title="Ready to publish?">
      <div className="flex flex-col gap-4 text-sm text-navy">
        {current && <Alert tone="success">The published version is already the same as the draft.</Alert>}
        {problems.length > 0 && (
          <Alert tone="error" title="These problems must be fixed first">
            <ul className="list-disc pl-5">
              {problems.map((problem) => (
                <li key={`${problem.path} ${problem.message}`}>{problem.message}</li>
              ))}
            </ul>
          </Alert>
        )}
        {notices.length > 0 && (
          <Alert tone="info" title="Please check">
            <ul className="list-disc pl-5">
              {notices.map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
          </Alert>
        )}
        {unpublishedLinks.length > 0 && (
          <Alert tone="info" title="Links to pages that are not published">
            <p>
              These links will not work for visitors until the pages are published.
              {!current && " You will be asked to confirm this before publishing."}
            </p>
            {addresses}
          </Alert>
        )}
        {area.mayPublish && !current && <SecondPerson approval={area.approval} />}
        {ready && !notices.length && !unpublishedLinks.length && <Alert tone="success">All checks passed.</Alert>}
        {!area.mayPublish && <p className="text-slate-text">Only a Publisher or Super Admin can publish.</p>}
        {area.mayPublish && !current && (
          <div className="flex flex-wrap items-center gap-3">
            <AdminButton
              tone="primary"
              disabled={!ready}
              onClick={() => {
                setError(null);
                setNote("");
                setAccepted(false);
                setOpen(true);
              }}
            >
              Publish {name}
            </AdminButton>
            {!ready && <p className="text-slate-text">This button works when the points above are settled.</p>}
          </div>
        )}
      </div>
      <ConfirmDialog
        open={open}
        title={`Publish ${name}?`}
        confirmLabel={`Publish ${name}`}
        tone="primary"
        busy={busy}
        confirmDisabled={!ready || (unpublishedLinks.length > 0 && !accepted)}
        onConfirm={() => void publish()}
        onCancel={() => setOpen(false)}
      >
        <div className="flex flex-col gap-4">
          <p>
            Only this area is published: {area.title}. The public website does not change yet: it still uses its original files until it is
            connected to this console.
          </p>
          {changes.length > 0 ? (
            <div>
              <p className="font-semibold text-navy">What changes</p>
              <ul className="mt-1 max-h-48 list-disc overflow-y-auto pl-5 break-words">
                {changes.slice(0, MOST).map((text, n) => (
                  <li key={n}>{text}</li>
                ))}
                {changes.length > MOST && <li>and {changes.length - MOST} more, listed below on this screen</li>}
              </ul>
            </div>
          ) : (
            !report && <p>Choose the published version under “Compare the draft with” to see every change.</p>
          )}
          {unpublishedLinks.length > 0 && (
            <>
              <div>
                <p className="font-semibold text-navy">These linked pages are not published</p>
                {addresses}
              </div>
              <Understood checked={accepted} onChange={setAccepted}>
                I understand that these links will not work for visitors until the pages are published.
              </Understood>
            </>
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
          {error && <Alert tone="error">{error}</Alert>}
        </div>
      </ConfirmDialog>
    </Panel>
  );
}
