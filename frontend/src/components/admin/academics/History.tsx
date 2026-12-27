"use client";

import { useState } from "react";

import { Pending } from "@/components/admin/cms";
import { AdminButton, Alert, Badge, ConfirmDialog, EmptyState, Panel, useToast } from "@/components/admin/ui";
import { differences, type History, type Line, type Version } from "@/lib/admin/academics";
import { adminApi, AdminApiError, formatDateTime } from "@/lib/admin/api";
import { useAdminData } from "@/lib/admin/cms";

const KIND: Record<Version["kind"], { label: string; tone: "navy" | "gold" | "green" | "red" | "slate" }> = {
  start: { label: "Before the first recorded change", tone: "slate" },
  created: { label: "Added", tone: "green" },
  changed: { label: "Changed", tone: "navy" },
  deleted: { label: "Deleted", tone: "red" },
  restored: { label: "Restored", tone: "gold" },
};

function Differences({ lines }: { lines: ReturnType<typeof differences> }) {
  return (
    <ul className="flex flex-col gap-1">
      {lines.map((line) => (
        <li key={line.label} className="break-words">
          <span className="font-semibold text-navy">{line.label}:</span> {line.before || "empty"} <span aria-hidden="true">→</span>
          <span className="sr-only"> is now </span> {line.after || "empty"}
        </li>
      ))}
    </ul>
  );
}

/** Every version of one record: what changed, who did it, when, and the way back. */
export function HistoryPanel({
  title,
  url,
  describe,
  mayRestore,
  onRestored,
  onClose,
}: {
  title: string;
  /** Address of the record in the Admin API. */
  url: string;
  /** `now`: the present version, when a restore is described. */
  describe: (version: Version, now?: Version) => Line[];
  mayRestore: boolean;
  onRestored: () => void;
  onClose?: () => void;
}) {
  const { data, error, reload } = useAdminData<History>(`${url}/history`);
  const toast = useToast();
  const [chosen, setChosen] = useState<Version | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const versions = data?.results ?? [];
  const latest = versions[0];
  const now = latest && latest.kind !== "deleted" ? describe(latest) : [];
  /** Decisions about showing a record are never restored. */
  const back = (version: Version) => differences(now, describe(version, latest)).filter((line) => !line.decision || !data?.exists);

  const restore = async () => {
    if (!chosen || !data) return;
    setBusy(true);
    setProblem(null);
    try {
      await adminApi(`${url}/history/${chosen.number}/restore`, { method: "POST", body: { updatedAt: data.updatedAt } });
      toast(`Version ${chosen.number} was restored. The history has a new entry.`);
      setChosen(null);
      onRestored();
    } catch (failure) {
      const known = failure instanceof AdminApiError ? failure : new AdminApiError(0, null);
      const fields = Object.values(known.fields).flat().join(" ");
      setProblem(fields ? `This version does not fit any more: ${fields}` : known.message);
    }
    reload();
    setBusy(false);
  };

  return (
    <Panel
      title={title}
      description="Every change is kept, with who made it and when. Nothing is ever removed from the history."
      actions={
        onClose && (
          <AdminButton tone="outline" onClick={onClose}>
            Close history
          </AdminButton>
        )
      }
    >
      {!data ? (
        <Pending error={error} label="Loading the history…" />
      ) : !versions.length ? (
        <EmptyState title="No changes recorded yet">The history starts with the first change.</EmptyState>
      ) : (
        <ol className="-my-5 divide-y divide-line">
          {versions.map((version, index) => {
            const before = versions[index + 1];
            const isNow = index === 0 && data.exists;
            const lines = version.kind === "deleted" || !before || before.kind === "deleted" ? [] : differences(describe(before), describe(version));
            return (
              <li key={version.number} className="flex flex-col gap-2 py-4 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="font-semibold text-navy">Version {version.number}</h3>
                  <Badge tone={KIND[version.kind].tone}>
                    {KIND[version.kind].label}
                    {version.restoredFrom !== null && ` from version ${version.restoredFrom}`}
                  </Badge>
                  {isNow && <Badge tone="green">Now</Badge>}
                </div>
                <p className="break-words text-slate-text">
                  {version.kind === "start"
                    ? "What the record said before its first recorded change."
                    : `${formatDateTime(version.createdAt)}, ${version.author ?? "unknown"}`}
                </p>
                {lines.length > 0 && <Differences lines={lines} />}
                <details>
                  <summary className="w-fit cursor-pointer rounded font-semibold text-blue-bright focus-visible:ring-2 focus-visible:ring-blue-bright focus-visible:outline-none">
                    Show the whole version<span className="sr-only"> {version.number}</span>
                  </summary>
                  <dl className="mt-2 grid gap-x-6 gap-y-1 sm:grid-cols-2">
                    {describe(version)
                      .filter((line) => line.value)
                      .map((line) => (
                        <div key={line.label} className="flex min-w-0 gap-2">
                          <dt className="shrink-0 text-slate-text">{line.label}:</dt>
                          <dd className="min-w-0 break-words text-navy">{line.value}</dd>
                        </div>
                      ))}
                    {!describe(version).some((line) => line.value) && <p className="text-slate-text">Nothing was entered.</p>}
                  </dl>
                </details>
                {mayRestore && !isNow && (!data.exists || back(version).length > 0) && (
                  <AdminButton
                    tone="outline"
                    className="min-h-10 self-start py-1.5"
                    onClick={() => {
                      setProblem(null);
                      setChosen(version);
                    }}
                  >
                    Restore version {version.number}
                  </AdminButton>
                )}
              </li>
            );
          })}
        </ol>
      )}
      <ConfirmDialog
        open={chosen !== null}
        title={`Restore version ${chosen?.number ?? ""}?`}
        confirmLabel="Restore"
        tone="primary"
        busy={busy}
        onConfirm={() => void restore()}
        onCancel={() => setChosen(null)}
      >
        {chosen && data && (
          <div className="flex flex-col gap-3">
            {data.exists ? (
              <>
                <p>These details change back:</p>
                <Differences lines={back(chosen)} />
              </>
            ) : (
              <p>The deleted record comes back as it was in this version, at the end of its list.</p>
            )}
            <p>
              Approvals are not restored: a fee or batch is private until it is approved again. The present state stays in the history, so you
              can return to it.
            </p>
            {problem && <Alert tone="error">{problem}</Alert>}
          </div>
        )}
      </ConfirmDialog>
    </Panel>
  );
}

/** Shown until the database has every table; nothing can be changed before. */
export function HistoryNotReady() {
  return (
    <Alert tone="info" title="Changes are not switched on yet">
      You can look at everything. Adding and changing academic records starts once the latest database update is applied, so that nothing is
      lost and every change is in the history.
    </Alert>
  );
}
