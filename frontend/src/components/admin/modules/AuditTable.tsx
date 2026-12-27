import { Badge, EmptyState } from "@/components/admin/ui";
import { formatDateTime, type AuditEvent } from "@/lib/admin/api";

const outcomeTone = { success: "green", failure: "red", denied: "gold" } as const;
const outcomeLabel = { success: "Success", failure: "Failed", denied: "Denied" } as const;

/** A report export (Stage R-5): the filter names used and the number of rows; never their values. */
function exportDetails(event: AuditEvent) {
  const filters = event.changedFields.filter((f) => f.startsWith("filter:")).map((f) => f.slice(7));
  const rows = event.changedFields.find((f) => f.startsWith("rows:"))?.slice(5);
  const parts = [filters.length ? `Filters: ${filters.join(", ")}` : "No filters"];
  if (rows !== undefined) parts.push(`${rows} ${rows === "1" ? "row" : "rows"}`);
  if (event.reason === "too_many_rows") parts.push("refused: too many rows");
  if (event.reason === "export_not_allowed") parts.push("refused: role cannot export");
  return parts.join(" · ");
}

/** Audit events as a table (wide screens) / stacked cards (phones). */
export function AuditTable({
  events,
  emptyTitle,
  emptyText,
}: {
  events: AuditEvent[];
  emptyTitle: string;
  emptyText?: string;
}) {
  if (!events.length) return <EmptyState title={emptyTitle}>{emptyText}</EmptyState>;
  return (
    <div className="-mx-5 overflow-x-auto sm:-mx-6">
      <table className="admin-table w-full min-w-[40rem] text-left text-sm">
        <caption className="sr-only">Audit events</caption>
        <thead>
          <tr className="border-b border-line text-xs font-semibold tracking-wide text-slate-text uppercase">
            <th scope="col" className="px-5 py-2.5 sm:px-6">
              When
            </th>
            <th scope="col" className="px-3 py-2.5">
              Event
            </th>
            <th scope="col" className="px-3 py-2.5">
              By
            </th>
            <th scope="col" className="px-3 py-2.5">
              Record
            </th>
            <th scope="col" className="px-5 py-2.5 sm:px-6">
              Result
            </th>
          </tr>
        </thead>
        <tbody>
          {events.map((event) => (
            <tr key={event.id} className="border-b border-line/70 last:border-0">
              <td className="px-5 py-3 whitespace-nowrap text-slate-text sm:px-6">
                {formatDateTime(event.occurredAt)}
              </td>
              <td className="px-3 py-3">
                <span className="font-semibold text-navy">{event.actionLabel}</span>
                {event.action.startsWith("reports.") ? (
                  <span className="block text-xs text-slate-text">{exportDetails(event)}</span>
                ) : (
                  event.changedFields.length > 0 && (
                    <span className="block text-xs text-slate-text">
                      Changed: {event.changedFields.join(", ").replaceAll("_", " ")}
                    </span>
                  )
                )}
              </td>
              <td className="max-w-[14rem] truncate px-3 py-3 text-navy">
                {event.actor?.email || <span className="text-slate-text">System / unknown</span>}
              </td>
              <td className="max-w-[14rem] truncate px-3 py-3 text-slate-text">{event.target?.label || "—"}</td>
              <td className="px-5 py-3 sm:px-6">
                <Badge tone={outcomeTone[event.outcome]}>{outcomeLabel[event.outcome]}</Badge>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
