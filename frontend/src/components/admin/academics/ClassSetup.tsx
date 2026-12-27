"use client";

import Link from "next/link";
import { useState } from "react";

import { ActionButton } from "@/components/admin/editor/EntryActions";
import { useUnsavedGuard } from "@/components/admin/editor/useUnsavedGuard";
import { AdminButton, Alert, ConfirmDialog, EmptyState, Panel, useToast } from "@/components/admin/ui";
import { cellKey, countsAs, OFFER_STATUS, statusLabel, type AcademicRow, type Offer, type Use } from "@/lib/admin/academics";
import { adminApi, AdminApiError } from "@/lib/admin/api";
import { moved } from "@/lib/admin/editor";
import { cn } from "@/lib/cn";

import { focusLink, LeaveDialog } from "./parts";

/** Ids in the order shown, and the status of each. No status means "not entered yet". */
type Chosen = { order: number[]; status: Record<number, string> };
type State = { boards: Chosen; subjects: Chosen; cells: Record<string, string> };

const entered = ({ order, status }: Chosen) => order.filter((id) => status[id]).map((id) => ({ id, status: status[id] }));
const nameOf = (row: AcademicRow) => String(row.shortName || row.label);

function startState(offer: Offer, boards: AcademicRow[], subjects: AcademicRow[]): State {
  const chosen = (own: { id: number; status: string }[], all: AcademicRow[]): Chosen => ({
    order: [...own.map((item) => item.id), ...all.filter((row) => !own.some((item) => item.id === row.id)).map((row) => row.id)],
    status: Object.fromEntries(own.map((item) => [item.id, item.status])),
  });
  return {
    boards: chosen(
      offer.boards.map((item) => ({ id: item.boardId, status: item.status })),
      boards,
    ),
    subjects: chosen(
      offer.subjects.map((item) => ({ id: item.subjectId, status: item.status })),
      subjects,
    ),
    cells: Object.fromEntries(offer.cells.map((cell) => [cellKey(cell.boardId, cell.subjectId), cell.status])),
  };
}

const selectClass =
  "block min-h-11 w-full rounded-lg border bg-white px-3 text-sm text-navy focus-visible:border-blue-bright " +
  "focus-visible:ring-4 focus-visible:ring-blue-bright/20 focus-visible:outline-none disabled:bg-mist/70";

function StatusSelect({
  label,
  value,
  changed,
  disabled,
  onChange,
}: {
  label: string;
  value: string;
  changed: boolean;
  disabled: boolean;
  onChange: (value: string) => void;
}) {
  return (
    <select
      aria-label={label}
      value={value}
      disabled={disabled}
      onChange={(event) => onChange(event.target.value)}
      className={cn(selectClass, changed ? "border-gold" : "border-line")}
    >
      <option value="">Not entered yet</option>
      {OFFER_STATUS.map((option) => (
        <option key={option.value} value={option.value}>
          {option.label}
        </option>
      ))}
    </select>
  );
}

/** The boards, or the subjects, of this class only: a status each, in its own order. */
function ChosenList({
  title,
  description,
  kind,
  rows,
  chosen,
  start,
  disabled,
  mayEdit,
  onChange,
}: {
  title: string;
  description: string;
  kind: "boards" | "subjects";
  rows: AcademicRow[];
  chosen: Chosen;
  start: Chosen;
  disabled: boolean;
  mayEdit: boolean;
  onChange: (next: Chosen) => void;
}) {
  // A hidden record stays visible where it is already used.
  const shown = chosen.order.flatMap((id) => rows.find((row) => row.id === id && (row.isActive || start.status[id])) ?? []);
  const move = (row: AcademicRow, index: number, to: number) => {
    const order = moved(shown, index, to).map((item) => item.id);
    onChange({ ...chosen, order: [...order, ...chosen.order.filter((id) => !order.includes(id))] });
    window.requestAnimationFrame(() => {
      const [same, other] = to < index ? ["up", "down"] : ["down", "up"];
      const button = document.getElementById(`${kind}-${row.id}-${same}`) as HTMLButtonElement | null;
      (button?.disabled ? document.getElementById(`${kind}-${row.id}-${other}`) : button)?.focus();
    });
  };
  return (
    <Panel title={title} description={description}>
      {!shown.length ? (
        <EmptyState title="Not entered yet">
          First enter your{" "}
          <Link href={`/admin/academics/${kind}`} className={focusLink}>
            {kind}
          </Link>
          . Then choose them here for this class.
        </EmptyState>
      ) : (
        <div className="flex flex-col gap-4">
          <ol className="-my-3 divide-y divide-line">
            {shown.map((row, index) => {
              const value = chosen.status[row.id] ?? "";
              const changed = (start.status[row.id] ?? "") !== value;
              const still = disabled || !value;
              return (
                <li key={row.id} className="flex flex-wrap items-center gap-3 py-3">
                  <p className="min-w-0 flex-1 basis-40 font-semibold break-words text-navy">
                    {nameOf(row)}
                    {!row.isActive && <span className="font-medium text-slate-text"> (hidden)</span>}
                    {changed && <span className="text-sm font-medium text-gold-dark"> · changed</span>}
                  </p>
                  <div className="w-full sm:w-52">
                    <StatusSelect
                      label={`${nameOf(row)}: availability`}
                      value={value}
                      changed={changed}
                      disabled={disabled}
                      onChange={(status) => onChange({ ...chosen, status: { ...chosen.status, [row.id]: status } })}
                    />
                  </div>
                  {mayEdit && (
                    <div className="flex gap-2">
                      <ActionButton
                        id={`${kind}-${row.id}-up`}
                        of={nameOf(row)}
                        compact
                        icon="up"
                        label="Move up"
                        disabled={still || index === 0}
                        onClick={() => move(row, index, index - 1)}
                      />
                      <ActionButton
                        id={`${kind}-${row.id}-down`}
                        of={nameOf(row)}
                        compact
                        icon="down"
                        label="Move down"
                        disabled={still || index === shown.length - 1}
                        onClick={() => move(row, index, index + 1)}
                      />
                    </div>
                  )}
                </li>
              );
            })}
          </ol>
          {mayEdit && (
            <p className="text-sm text-slate-text">
              Not in this list? Add it under{" "}
              <Link href={`/admin/academics/${kind}`} className={focusLink}>
                {kind === "boards" ? "Boards" : "Subjects"}
              </Link>
              . It is not added to any class by itself.
            </p>
          )}
        </div>
      )}
    </Panel>
  );
}

/** Everything that ONE class offers. Saved together, with one entry in the history. */
export function ClassSetup({
  level,
  offer,
  boards,
  subjects,
  mayEdit,
  onHistory,
  onSaved,
  onLatest,
}: {
  level: AcademicRow;
  offer: Offer;
  boards: AcademicRow[];
  subjects: AcademicRow[];
  mayEdit: boolean;
  /** null while it is open. */
  onHistory: (() => void) | null;
  onSaved: (offer: Offer) => void;
  onLatest: () => void;
}) {
  const toast = useToast();
  const [start] = useState(() => startState(offer, boards, subjects));
  const [state, setState] = useState(start);
  const [busy, setBusy] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [error, setError] = useState<(AdminApiError & { usedBy?: Use[] }) | null>(null);

  const lists = (["boards", "subjects"] as const).map((kind) => {
    const ids = [...new Set([...start[kind].order, ...state[kind].order])];
    const was = start[kind].status;
    const is = state[kind].status;
    const inOrder = (chosen: Chosen) =>
      entered(chosen)
        .filter(({ id }) => was[id] && is[id])
        .map(({ id }) => id)
        .join();
    return {
      changed: ids.filter((id) => (was[id] ?? "") !== (is[id] ?? "")).length + (inOrder(start[kind]) !== inOrder(state[kind]) ? 1 : 0),
      removed: ids.filter((id) => was[id] && !is[id]).length,
    };
  });
  const keys = [...new Set([...Object.keys(start.cells), ...Object.keys(state.cells)])];
  const changes = keys.filter((key) => (start.cells[key] ?? "") !== (state.cells[key] ?? "")).length + lists[0].changed + lists[1].changed;
  const removed = keys.filter((key) => start.cells[key] && !state.cells[key]).length + lists[0].removed + lists[1].removed;
  const guard = useUnsavedGuard(changes > 0, `/admin/academics/classes/${level.number}`);

  /** Without its board or subject, a combination is not entered either. */
  const change = (kind: "boards" | "subjects", next: Chosen) =>
    setState((current) => {
      const gone = next.order.filter((id) => current[kind].status[id] && !next.status[id]).map(String);
      const place = kind === "boards" ? 0 : 1;
      const cells = Object.fromEntries(Object.entries(current.cells).filter(([key]) => !gone.includes(key.split(":")[place])));
      return { ...current, [kind]: next, cells };
    });

  /** Chosen and not ruled out, or with a combination that is already entered. */
  const inTable = (kind: "boards" | "subjects", rows: AcademicRow[], place: number) =>
    state[kind].order.flatMap((id) => {
      const row = rows.find((item) => item.id === id);
      const used = Object.entries(state.cells).some(([key, status]) => status && key.split(":")[place] === String(id));
      const status = state[kind].status[id];
      return row && (used || (status && status !== "not_offered")) ? [row] : [];
    });
  const across = inTable("boards", boards, 0);
  const down = inTable("subjects", subjects, 1);

  const save = async () => {
    setRemoving(false);
    setBusy(true);
    setError(null);
    const cells = Object.entries(state.cells)
      .filter(([, status]) => status)
      .map(([key, status]) => {
        const [boardId, subjectId] = key.split(":").map(Number);
        return { boardId, subjectId, status };
      });
    try {
      const next = await adminApi<Offer>(`academics/class-levels/${level.id}/offer`, {
        method: "PUT",
        body: {
          version: offer.version,
          boards: entered(state.boards).map(({ id, status }) => ({ boardId: id, status })),
          subjects: entered(state.subjects).map(({ id, status }) => ({ subjectId: id, status })),
          cells,
        },
      });
      toast(`What ${level.label} offers was saved.`);
      onSaved(next);
    } catch (problem) {
      setError(problem instanceof AdminApiError ? problem : new AdminApiError(0, null));
    }
    setBusy(false);
  };

  const locked = !mayEdit || busy;
  return (
    <>
      <ChosenList
        title={`Boards of ${level.label}`}
        description="Only for this class. “Not offered” is a decision; “Not entered yet” means that nothing has been decided."
        kind="boards"
        rows={boards}
        chosen={state.boards}
        start={start.boards}
        disabled={locked}
        mayEdit={mayEdit}
        onChange={(next) => change("boards", next)}
      />
      <ChosenList
        title={`Subjects of ${level.label}`}
        description="Only for this class, in the order of this class."
        kind="subjects"
        rows={subjects}
        chosen={state.subjects}
        start={start.subjects}
        disabled={locked}
        mayEdit={mayEdit}
        onChange={(next) => change("subjects", next)}
      />
      <Panel
        title={`What ${level.label} offers`}
        description="Which subject is offered for which board. Choose only what you have decided."
        actions={
          onHistory && (
            <AdminButton tone="outline" disabled={changes > 0} onClick={onHistory}>
              History<span className="sr-only"> of what {level.label} offers</span>
            </AdminButton>
          )
        }
      >
        <div className="flex flex-col gap-4">
          {!across.length || !down.length ? (
            <EmptyState title="Not entered yet">Choose at least one board and one subject for this class above.</EmptyState>
          ) : (
            <ul className="flex flex-col gap-4">
              {down.map((subject) => (
                <li key={subject.id} className="rounded-xl border border-line p-4">
                  <h3 className="font-semibold break-words text-navy">{subject.label}</h3>
                  <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                    {across.map((board) => {
                      const key = cellKey(board.id, subject.id);
                      const value = state.cells[key] ?? "";
                      const changed = (start.cells[key] ?? "") !== value;
                      const closed = !start.cells[key] && (!board.isActive || !subject.isActive);
                      const real = countsAs(value, state.boards.status[board.id], state.subjects.status[subject.id]);
                      return (
                        <div key={board.id} className="flex min-w-0 flex-col gap-1 text-sm">
                          <p className="font-medium break-words text-navy">
                            {nameOf(board)}
                            {changed && <span className="text-gold-dark"> · changed</span>}
                          </p>
                          <StatusSelect
                            label={`${subject.label}, ${nameOf(board)}`}
                            value={value}
                            changed={changed}
                            disabled={locked || closed}
                            onChange={(status) => setState((current) => ({ ...current, cells: { ...current.cells, [key]: status } }))}
                          />
                          {real !== value && (
                            <p className="text-slate-text">Counts as “{statusLabel(real)}”, because of its board or subject in this class.</p>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </li>
              ))}
            </ul>
          )}
          {error && (
            <Alert tone="error">
              {error.message}
              {error.code === "in_use" && <p>A course still uses something that you removed. Change that course first.</p>}
              {error.code === "edit_conflict" && (
                <button type="button" className="mt-1 block font-semibold underline" onClick={onLatest}>
                  Discard my changes and load the latest version
                </button>
              )}
            </Alert>
          )}
          {mayEdit && (
            <div className="flex flex-wrap items-center gap-2">
              <AdminButton tone="primary" busy={busy} disabled={!changes} onClick={() => (removed ? setRemoving(true) : void save())}>
                Save changes
              </AdminButton>
              <AdminButton tone="outline" disabled={busy || !changes} onClick={() => setState(start)}>
                Undo changes
              </AdminButton>
              <p role="status" className="text-sm text-slate-text">
                {changes ? `${changes} not saved yet` : "Everything is saved"}
              </p>
            </div>
          )}
        </div>
        <ConfirmDialog
          open={removing}
          title={`Remove ${removed} from ${level.label}?`}
          confirmLabel="Remove and save"
          tone="danger"
          onConfirm={() => void save()}
          onCancel={() => setRemoving(false)}
        >
          You set {removed === 1 ? "one entry" : `${removed} entries`} back to “Not entered yet”. If you have decided not to offer something,
          choose “Not offered” instead. The history keeps what it was. Other classes do not change.
        </ConfirmDialog>
        <LeaveDialog guard={guard} />
      </Panel>
    </>
  );
}
