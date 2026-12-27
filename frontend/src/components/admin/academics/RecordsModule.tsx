"use client";

import { useState } from "react";

import { Pending } from "@/components/admin/cms";
import { ActionButton } from "@/components/admin/editor/EntryActions";
import { AdminButton, Alert, Badge, ConfirmDialog, EmptyState, PageTitle, Panel, SelectField, TextField, useToast } from "@/components/admin/ui";
import {
  describeRecord,
  inWords,
  recordSpec,
  useAcademics,
  type AcademicData,
  type AcademicRow,
  type DeletedRecord,
  type RecordSpec,
  type ResourceKey,
  type Use,
} from "@/lib/admin/academics";
import { adminApi, AdminApiError, formatDateTime } from "@/lib/admin/api";
import { useAdminData } from "@/lib/admin/cms";
import { moved } from "@/lib/admin/editor";

import { HistoryNotReady, HistoryPanel } from "./History";
import { Back, RecordForm, useMay, UseList } from "./parts";

type Action = "hide" | "show" | "approve" | "private" | "delete";
type Asking = { action: Action; row: AcademicRow; uses: Use[] };

/** The reason to show in a toast: the field's own reason when there is one (for
 *  example why an approval was refused), as there is no form to highlight. */
const message = (problem: unknown) =>
  problem instanceof AdminApiError
    ? (Object.values(problem.fields).flat()[0] ?? problem.message)
    : "That did not work. Please try again.";

/** List and form for one kind of academic record. */
export function RecordsModule({ resource }: { resource: ResourceKey }) {
  const spec = recordSpec(resource)!;
  const rights = useMay();
  const toast = useToast();
  const sources = spec.fields.flatMap((field): ResourceKey[] => [
    ...(field.source ? [field.source] : []),
    ...(field.kind === "subjects" ? (["class-levels"] as const) : []),
  ]);
  const { data, error, historyReady, reload } = useAcademics([resource, ...sources]);
  // Without the history nothing may be changed.
  const may = historyReady ? rights : { ...rights, manage: false, approve: false };
  const deleted = useAdminData<{ results: DeletedRecord[] }>(`academics/${resource}/deleted`);
  const [past, setPast] = useState<{ id: number; label: string } | null>(null);
  const [editing, setEditing] = useState<AcademicRow | "new" | null>(null);
  const [asking, setAsking] = useState<Asking | null>(null);
  const [busy, setBusy] = useState(false);
  const [search, setSearch] = useState("");
  const [show, setShow] = useState("");

  const rows = data?.[resource] ?? [];
  const url = `academics/${resource}`;
  const address = `/admin/academics/${resource}`;
  const wanted = search.trim().toLowerCase();
  const gate = spec.gate;
  const shown = rows.filter(
    (row) =>
      (!wanted || [row.label, ...spec.fields.map((field) => inWords(field, row, data!))].join(" ").toLowerCase().includes(wanted)) &&
      (!show ||
        (show === "shown" && row.isActive) ||
        (show === "hidden" && !row.isActive) ||
        (show === "approved" && gate && row[gate.key]) ||
        (show === "private" && gate && !row[gate.key])),
  );
  const filtered = Boolean(wanted || show);

  const refresh = () => {
    reload();
    deleted.reload();
    setPast(null); // it would show an older state
  };
  const openPast = (record: { id: number; label: string }) => {
    setPast({ id: record.id, label: record.label });
    window.scrollTo({ top: 0, behavior: "smooth" });
  };
  const ask = async (action: Action, row: AcademicRow) => {
    setBusy(true);
    try {
      const uses = action === "delete" || action === "hide" ? (await adminApi<{ results: Use[] }>(`${url}/${row.id}/uses`)).results : [];
      setAsking({ action, row, uses });
    } catch (problem) {
      toast(message(problem), "error");
    }
    setBusy(false);
  };
  const confirm = async () => {
    if (!asking) return;
    const { action, row } = asking;
    const { updatedAt } = row;
    setBusy(true);
    try {
      if (action === "delete") await adminApi(`${url}/${row.id}`, { method: "DELETE", body: { updatedAt } });
      else {
        const change = action === "hide" || action === "show" ? { isActive: action === "show" } : { [gate!.key]: action === "approve" };
        await adminApi(`${url}/${row.id}`, { method: "PATCH", body: { updatedAt, ...change } });
      }
      toast(`${row.label}: ${{ hide: "hidden", show: "shown again", approve: "approved", private: "private again", delete: "deleted" }[action]}.`);
    } catch (problem) {
      toast(message(problem), "error");
    }
    setAsking(null);
    setBusy(false);
    refresh();
  };
  const move = async (row: AcademicRow, to: number) => {
    setBusy(true);
    try {
      await adminApi(`${url}/order`, { method: "POST", body: { ids: moved(rows, rows.indexOf(row), to).map((item) => item.id) } });
      toast(`${row.label} is now number ${to + 1} of ${rows.length}.`);
    } catch (problem) {
      toast(message(problem), "error");
    }
    setBusy(false);
    refresh();
  };

  if (!may.view) return <Alert tone="error">You do not have access to academic records.</Alert>;
  const current = editing === "new" ? null : editing;
  return (
    <>
      <Back href="/admin/academics">Academic records</Back>
      <PageTitle
        title={spec.title}
        description={spec.description}
        actions={
          may.manage && data && !editing ? (
            <AdminButton
              tone="primary"
              onClick={() => {
                setPast(null);
                setEditing("new");
              }}
            >
              Add {spec.one}
            </AdminButton>
          ) : undefined
        }
      />

      {editing && data && (
        <Panel title={current ? `Edit ${current.label}` : `Add ${spec.one}`}>
          <RecordForm
            key={current ? `${current.id}-${current.updatedAt}` : "new"}
            fields={spec.fields}
            row={current}
            data={data}
            address={address}
            saveLabel={current ? "Save changes" : `Add ${spec.one}`}
            note={
              gate &&
              (current?.[gate.key]
                ? `This ${spec.one} is approved. If you change it, it becomes private again until it is approved once more.`
                : `This ${spec.one} stays private. Approving it is a separate step.`)
            }
            onSave={async (body) => {
              const saved = current
                ? await adminApi<AcademicRow>(`${url}/${current.id}`, { method: "PATCH", body })
                : await adminApi<AcademicRow>(url, { method: "POST", body });
              toast(current ? `${saved.label} was saved.` : `${saved.label} was added.`);
              setEditing(null);
              refresh();
            }}
            onCancel={() => setEditing(null)}
            onLatest={() => {
              setEditing(null);
              reload();
            }}
          />
        </Panel>
      )}

      {data && !historyReady && rights.manage && <HistoryNotReady />}
      {past && (
        <HistoryPanel
          key={past.id}
          title={`History of ${past.label}`}
          url={`${url}/${past.id}`}
          describe={describeRecord(spec.fields, gate)}
          mayRestore={may.manage}
          onRestored={() => {
            reload();
            deleted.reload();
          }}
          onClose={() => setPast(null)}
        />
      )}

      {!data ? (
        <Pending error={error} label={`Loading ${spec.title.toLowerCase()}…`} />
      ) : rows.length === 0 ? (
        <EmptyState title="Not entered yet">
          {may.manage
            ? `Add a ${spec.one} when you have the approved facts. Nothing is filled in for you.`
            : "Nothing has been entered here so far."}
        </EmptyState>
      ) : (
        <>
          <Panel>
            <div role="search" aria-label={spec.title} className="grid gap-4 sm:grid-cols-[2fr_1fr]">
              <TextField label="Search" value={search} onChange={setSearch} autoComplete="off" />
              <SelectField
                label="Show"
                value={show}
                onChange={setShow}
                options={[
                  { value: "", label: "All" },
                  { value: "shown", label: "In use" },
                  { value: "hidden", label: "Hidden" },
                  ...(gate
                    ? [
                        { value: "private", label: gate.off },
                        { value: "approved", label: gate.on },
                      ]
                    : []),
                ]}
              />
            </div>
          </Panel>
          <Panel
            title={filtered ? `${shown.length} of ${rows.length}` : `${rows.length} in total`}
            description={spec.ordered && may.manage && filtered ? "Clear the search to change the order." : undefined}
            actions={
              filtered ? (
                <AdminButton
                  tone="ghost"
                  onClick={() => {
                    setSearch("");
                    setShow("");
                  }}
                >
                  Clear search
                </AdminButton>
              ) : undefined
            }
          >
            {shown.length === 0 && <EmptyState title="Nothing matches this search" />}
            <ul className="-my-5 divide-y divide-line">
              {shown.map((row) => (
                <RecordItem
                  key={row.id}
                  row={row}
                  spec={spec}
                  data={data}
                  place={rows.indexOf(row)}
                  total={rows.length}
                  busy={busy || editing !== null}
                  may={may}
                  mayMove={spec.ordered && !filtered}
                  onEdit={() => {
                    setPast(null);
                    setEditing(row);
                    window.scrollTo({ top: 0, behavior: "smooth" });
                  }}
                  onHistory={() => openPast(row)}
                  onAsk={(action) => void ask(action, row)}
                  onMove={(to) => void move(row, to)}
                />
              ))}
            </ul>
          </Panel>
        </>
      )}
      {deleted.data && deleted.data.results.length > 0 && (
        <Panel title="Deleted records" description="They are not used anywhere. Their history is kept, so they can be restored.">
          <ul className="-my-5 divide-y divide-line">
            {deleted.data.results.map((record) => (
              <li key={record.id} className="flex flex-wrap items-center justify-between gap-3 py-4">
                <div className="min-w-0">
                  <p className="font-semibold break-words text-navy">{record.label}</p>
                  <p className="text-sm break-words text-slate-text">
                    Deleted {formatDateTime(record.deletedAt)}, {record.deletedBy ?? "unknown"}
                  </p>
                </div>
                <AdminButton tone="outline" className="min-h-10 py-1.5" disabled={busy || editing !== null} onClick={() => openPast(record)}>
                  {may.manage ? "History and restore" : "History"}
                  <span className="sr-only"> of {record.label}</span>
                </AdminButton>
              </li>
            ))}
          </ul>
        </Panel>
      )}
      <AskDialog asking={asking} one={spec.one} busy={busy} onConfirm={() => void confirm()} onCancel={() => setAsking(null)} />
    </>
  );
}

function RecordItem({
  row,
  spec,
  data,
  place,
  total,
  busy,
  may,
  mayMove,
  onEdit,
  onHistory,
  onAsk,
  onMove,
}: {
  row: AcademicRow;
  spec: RecordSpec;
  data: AcademicData;
  place: number;
  total: number;
  busy: boolean;
  may: ReturnType<typeof useMay>;
  mayMove: boolean;
  onEdit: () => void;
  onHistory: () => void;
  onAsk: (action: Action) => void;
  onMove: (to: number) => void;
}) {
  const { gate } = spec;
  const open = gate ? row[gate.key] === true : false;
  const details = spec.fields
    .filter((field) => field.key !== "name" && field.key !== "label")
    .map((field) => ({ label: field.label, value: inWords(field, row, data) }))
    .filter((item) => item.value);
  const shared = { of: row.label, disabled: busy };
  return (
    <li className="flex flex-col gap-3 py-4">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="min-w-0 font-semibold break-words text-navy">{row.label}</h2>
        {!row.isActive && <Badge tone="slate">Hidden</Badge>}
        {gate && <Badge tone={open ? "green" : "gold"}>{open ? gate.on : gate.off}</Badge>}
      </div>
      {details.length > 0 && (
        <dl className="grid gap-x-6 gap-y-1 text-sm sm:grid-cols-2">
          {details.map((item) => (
            <div key={item.label} className="flex min-w-0 gap-2">
              <dt className="shrink-0 text-slate-text">{item.label}:</dt>
              <dd className="min-w-0 break-words text-navy">{item.value}</dd>
            </div>
          ))}
        </dl>
      )}
      <div className="flex flex-wrap gap-2">
        {may.manage && (
          <AdminButton tone="outline" className="min-h-10 py-1.5" disabled={busy} onClick={onEdit}>
            Edit<span className="sr-only"> {row.label}</span>
          </AdminButton>
        )}
        <AdminButton tone="outline" className="min-h-10 py-1.5" disabled={busy} onClick={onHistory}>
          History<span className="sr-only"> of {row.label}</span>
        </AdminButton>
        {may.manage && (
          <>
            {gate && may.approve && (
              <AdminButton tone="outline" className="min-h-10 py-1.5" disabled={busy} onClick={() => onAsk(open ? "private" : "approve")}>
                {open ? "Make private" : gate.action}
                <span className="sr-only"> {row.label}</span>
              </AdminButton>
            )}
            {mayMove && (
              <>
                <ActionButton {...shared} compact icon="up" label="Move up" disabled={busy || place === 0} onClick={() => onMove(place - 1)} />
                <ActionButton
                  {...shared}
                  compact
                  icon="down"
                  label="Move down"
                  disabled={busy || place === total - 1}
                  onClick={() => onMove(place + 1)}
                />
              </>
            )}
            <ActionButton
              {...shared}
              icon={row.isActive ? "hide" : "show"}
              label={row.isActive ? "Hide" : "Show"}
              onClick={() => onAsk(row.isActive ? "hide" : "show")}
            />
            <ActionButton {...shared} icon="delete" label="Delete" danger onClick={() => onAsk("delete")} />
          </>
        )}
      </div>
    </li>
  );
}

function AskDialog({
  asking,
  one,
  busy,
  onConfirm,
  onCancel,
}: {
  asking: Asking | null;
  one: string;
  busy: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const action = asking?.action ?? "hide";
  const label = asking?.row.label ?? "";
  const uses = asking?.uses ?? [];
  const pages = uses.filter((use) => use.kind === "page");
  const blocked = action === "delete" && uses.length > 0;
  const words = {
    hide: { title: `Hide ${label}?`, button: "Hide", text: `The ${one} is kept, but is not offered for new choices.` },
    show: { title: `Show ${label} again?`, button: "Show", text: `The ${one} can be chosen again.` },
    approve: {
      title: `Approve ${label}?`,
      button: "Approve",
      text: "Check every detail first. Approved means that the website may show it, once the website is connected to this console. Nothing is published now.",
    },
    private: { title: `Make ${label} private?`, button: "Make private", text: "It may not be shown until it is approved again." },
    delete: { title: `Delete ${label}?`, button: "Delete", text: "It leaves this list. Its history is kept, so it can be restored later under Deleted records." },
  }[action];
  return (
    <ConfirmDialog
      open={asking !== null}
      title={blocked ? `${label} cannot be deleted` : words.title}
      confirmLabel={words.button}
      tone={action === "delete" ? "danger" : "navy"}
      busy={busy}
      confirmDisabled={blocked}
      onConfirm={onConfirm}
      onCancel={onCancel}
    >
      <div className="flex flex-col gap-3">
        <p>{blocked ? "It is used in these places. Remove it there first, or hide it instead." : words.text}</p>
        {action === "hide" && pages.length > 0 && <p className="font-semibold text-red-800">These pages use it and could not be published while it is hidden:</p>}
        {(blocked || (action === "hide" && pages.length > 0)) && <UseList uses={blocked ? uses : pages} />}
      </div>
    </ConfirmDialog>
  );
}
