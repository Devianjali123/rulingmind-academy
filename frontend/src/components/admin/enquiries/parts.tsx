"use client";

import { Badge } from "@/components/admin/ui";
import { AdminApiError } from "@/lib/admin/api";
import { STATUS_TONE, type EnquiryStatus } from "@/lib/admin/enquiries";

const FILTER_LABELS: Record<string, string> = {
  form: "Form",
  status: "Status",
  assigned: "Assigned to",
  duplicates: "Duplicates",
  from: "Received from",
  to: "Received to",
  sort: "Order",
  page: "Page",
  q: "Search",
  unknown: "Address",
};

/** A plain sentence for a failed request, including which filter was refused. */
export function describeError(error: unknown, what: string): string {
  if (error instanceof AdminApiError) {
    if (error.status === 403) return `Your role cannot open ${what}. Ask a Super Admin if you need access.`;
    if (error.status === 404) return "This enquiry was not found. Check the reference and try again.";
    if (error.status === 400) {
      const problems = Object.entries(error.fields).map(
        ([name, messages]) => `${FILTER_LABELS[name] ?? name}: ${messages.join(" ")}`,
      );
      return problems.length ? `${error.message} ${problems.join(" ")}` : error.message;
    }
    if (error.status === 429) return error.message;
  }
  return `Could not load ${what}. Check your connection and try again.`;
}

export function EnquiryStatusBadge({ status, label }: { status: EnquiryStatus; label: string }) {
  return <Badge tone={STATUS_TONE[status] ?? "slate"}>{label}</Badge>;
}

/** Owner decision E7: no retention period yet, so nothing is ever deleted automatically. */
export function RetentionNote({ message }: { message: string }) {
  return <p className="rounded-xl border border-line bg-mist px-4 py-3 text-sm text-slate-text">{message}</p>;
}
