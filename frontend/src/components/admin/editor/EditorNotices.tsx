"use client";

import { useState } from "react";

import { AdminButton, Alert, Panel } from "@/components/admin/ui";
import { formatDateTime } from "@/lib/admin/api";
import {
  applyEdit,
  changesBetween,
  describeChange,
  describePath,
  valueText,
  type Library,
  type Merge,
  type PageDocument,
  type Recovery,
} from "@/lib/admin/editor";

/* What must be settled before editing can go on. Nothing is saved from here. */

/** Changes kept by this browser after a refresh, a crash or an ended session. */
export function RecoveryPanel({
  library,
  copy,
  noun,
  newer,
  onRestore,
  onDiscard,
}: {
  library: Library;
  copy: Recovery;
  /** "page" or "area". */
  noun: string;
  newer: boolean;
  onRestore: () => void;
  onDiscard: () => void;
}) {
  const changes = changesBetween(copy.base, copy.document);
  return (
    <Panel
      title="Unsaved changes were found"
      description={`This browser kept a temporary copy from ${formatDateTime(new Date(copy.savedAt).toISOString())}. It was never saved as a draft.`}
    >
      <div className="flex flex-col gap-4 text-sm text-navy">
        <ul className="list-disc pl-5">
          {changes.slice(0, 12).map((change, n) => (
            <li key={n}>{describeChange(library, copy.document, change)}</li>
          ))}
          {changes.length > 12 && <li>and {changes.length - 12} more</li>}
        </ul>
        {newer && (
          <Alert tone="info">
            The {noun} was changed after this copy was made. Restoring never overwrites the newer version without asking you.
          </Alert>
        )}
        <div className="flex flex-wrap gap-2">
          <AdminButton tone="primary" onClick={onRestore}>
            Restore my changes
          </AdminButton>
          <AdminButton tone="outline" onClick={onDiscard}>
            Discard them
          </AdminButton>
        </div>
      </div>
    </Panel>
  );
}

/**
 * Someone saved the page while these changes were being made. Changes to
 * other fields are kept together; where both sides changed the same field,
 * a person chooses.
 */
export function MergePanel({
  library,
  merge,
  noun,
  mine,
  latest,
  onContinue,
  onDiscard,
}: {
  library: Library;
  merge: Merge;
  noun: string;
  mine: PageDocument;
  latest: { updatedBy: string | null; updatedAt: string | null };
  onContinue: (document: PageDocument) => void;
  onDiscard: () => void;
}) {
  const [keepMine, setKeepMine] = useState<Record<string, boolean>>({});
  const { applied, overlaps, lost } = merge;
  const finish = () =>
    onContinue(
      overlaps.reduce(
        (document, item) => (keepMine[item.path] ? applyEdit(document, item.path, item.mine) : document),
        merge.document,
      ),
    );
  const when = `The newer version is from ${formatDateTime(latest.updatedAt)}${latest.updatedBy ? `, last edited by ${latest.updatedBy}` : ""}.`;
  return (
    <Panel
      title={`This ${noun} was changed while you were editing`}
      description={`${when} Your changes are safe, but they have not been saved yet.`}
    >
      <div className="flex flex-col gap-5 text-sm text-navy">
        {applied.length > 0 && (
          <Alert tone="info" title={`${applied.length} of your changes fit${applied.length === 1 ? "s" : ""} the newer version`}>
            <ul className="list-disc pl-5">
              {applied.map((change, n) => (
                <li key={n}>{describeChange(library, mine, change)}</li>
              ))}
            </ul>
          </Alert>
        )}
        {overlaps.map((item, n) => (
          <fieldset key={item.path} className="rounded-xl border border-line p-4">
            <legend className="px-1.5 font-semibold">{describePath(library, merge.document, item.path)}</legend>
            <p className="mb-3 text-slate-text">Both versions changed this. Which one do you want to keep?</p>
            <div className="grid gap-3 sm:grid-cols-2">
              {[
                { label: "The newer version", mine: false, value: item.theirs },
                { label: "My version", mine: true, value: item.mine },
              ].map((option) => (
                <label
                  key={option.label}
                  className="flex cursor-pointer gap-3 rounded-xl border border-line p-3 has-checked:border-gold has-checked:bg-gold/[0.07]"
                >
                  <input
                    type="radio"
                    name={`overlap-${n}`}
                    checked={Boolean(keepMine[item.path]) === option.mine}
                    onChange={() => setKeepMine({ ...keepMine, [item.path]: option.mine })}
                    className="mt-0.5 size-4 shrink-0 accent-navy"
                  />
                  <span className="min-w-0">
                    <span className="block font-semibold">{option.label}</span>
                    <span className="mt-1 block break-words whitespace-pre-line text-slate-text">{valueText(option.value)}</span>
                  </span>
                </label>
              ))}
            </div>
          </fieldset>
        ))}
        {lost.length > 0 && (
          <Alert tone="error" title="These changes could not be carried over">
            <p>The newer version changed or removed the same part. Copy anything you still need before you continue.</p>
            <ul className="mt-1 list-disc pl-5">
              {lost.map((change, n) => (
                <li key={n} className="break-words">
                  {describeChange(library, mine, change)}
                  {change.kind === "value" && `: ${valueText(change.after)}`}
                </li>
              ))}
            </ul>
          </Alert>
        )}
        <div className="flex flex-wrap gap-2">
          <AdminButton tone="primary" onClick={finish}>
            Continue with the combined version
          </AdminButton>
          <AdminButton tone="outline" onClick={onDiscard}>
            Discard my changes
          </AdminButton>
        </div>
      </div>
    </Panel>
  );
}
