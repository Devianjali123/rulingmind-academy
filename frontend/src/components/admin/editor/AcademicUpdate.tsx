"use client";

import { useState } from "react";

import { AdminButton, Alert, ConfirmDialog } from "@/components/admin/ui";
import { adminApi, AdminApiError } from "@/lib/admin/api";
import type { PageDocument } from "@/lib/admin/editor";

type Change = {
  sectionId: string;
  section: string;
  heading: string;
  list: string;
  added: string[];
  removed: string[];
  now: string[];
  reordered: boolean;
};
type Answer = { content: PageDocument; changes: Change[] };

const words = (names: string[]) => names.join(", ");

/**
 * "Update from academic records": shows every change first, then changes only
 * the unsaved draft in the editor. Saving and publishing stay separate steps.
 */
export function AcademicUpdate({ pageId, document, onApply }: { pageId: number; document: PageDocument; onApply: (next: PageDocument) => void }) {
  const [open, setOpen] = useState(false);
  const [planned, setPlanned] = useState(false);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = async (withPlanned: boolean) => {
    setBusy(true);
    setProblem(null);
    setAnswer(null);
    try {
      setAnswer(
        await adminApi<Answer>(`cms/pages/${pageId}/academic-update`, {
          method: "POST",
          body: { content: document, includePlanned: withPlanned },
        }),
      );
    } catch (failure) {
      setProblem(failure instanceof AdminApiError ? failure.message : "The academic records could not be read. Please try again.");
    }
    setBusy(false);
  };
  const changes = answer?.changes ?? [];
  return (
    <>
      <AdminButton
        tone="outline"
        className="min-h-10 py-1.5"
        onClick={() => {
          setOpen(true);
          void load(planned);
        }}
      >
        Update from academic records
      </AdminButton>
      <ConfirmDialog
        open={open}
        title="Update from academic records"
        confirmLabel={changes.length ? "Apply to this draft" : "Close"}
        tone="primary"
        busy={busy}
        confirmDisabled={busy || !answer}
        onConfirm={() => {
          if (answer && changes.length) onApply(answer.content);
          setOpen(false);
        }}
        onCancel={() => setOpen(false)}
      >
        <div className="flex flex-col gap-3">
          <p>
            The lists of subjects and boards on this page can follow what the academic records say for this class. Only
            “Available” is listed, unless you also include “Planned”. Paused, not offered and not entered are never listed.
          </p>
          <label className="flex min-h-11 items-center gap-3 font-semibold text-navy">
            <input
              type="checkbox"
              checked={planned}
              disabled={busy}
              onChange={(event) => {
                setPlanned(event.target.checked);
                void load(event.target.checked);
              }}
              className="size-5 shrink-0 accent-navy"
            />
            Also include planned
          </label>
          {problem && <Alert tone="error">{problem}</Alert>}
          {busy && <p role="status">Reading the academic records…</p>}
          {answer && !changes.length && <p className="font-semibold text-navy">The lists on this page already match. Nothing would change.</p>}
          {changes.length > 0 && (
            <>
              <p className="font-semibold text-navy">These changes would be made to the draft:</p>
              <ul className="flex max-h-72 flex-col gap-3 overflow-y-auto">
                {changes.map((change) => (
                  <li key={`${change.sectionId}-${change.list}`} className="rounded-lg border border-line p-3">
                    <p className="font-semibold text-navy">
                      {change.section}
                      {change.heading && `: ${change.heading}`} · {change.list}
                    </p>
                    <dl className="mt-1 grid gap-1 text-sm">
                      {change.added.length > 0 && (
                        <div>
                          <dt className="inline font-semibold text-emerald-900">Added, without text: </dt>
                          <dd className="inline">{words(change.added)}</dd>
                        </div>
                      )}
                      {change.removed.length > 0 && (
                        <div>
                          <dt className="inline font-semibold text-red-800">Removed, with their text: </dt>
                          <dd className="inline">{words(change.removed)}</dd>
                        </div>
                      )}
                      {change.reordered && (
                        <div>
                          <dt className="inline font-semibold text-navy">New order. </dt>
                        </div>
                      )}
                      <div>
                        <dt className="inline text-slate-text">Afterwards: </dt>
                        <dd className="inline">{change.now.length ? words(change.now) : "empty"}</dd>
                      </div>
                    </dl>
                  </li>
                ))}
              </ul>
              <p className="text-sm">
                Items that stay keep their text, links, images and tags. New items get no text, so write it yourself. Changed sections
                go back to draft wording. Facts written as text, such as “Subjects: …”, are not changed: please check them.
              </p>
              <p className="text-sm">Nothing is saved or published. You can undo it before saving, and every saved version stays in the history.</p>
            </>
          )}
        </div>
      </ConfirmDialog>
    </>
  );
}
