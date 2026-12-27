import Link from "next/link";

import { Alert, Badge, Spinner } from "@/components/admin/ui";
import { formatDateTime } from "@/lib/admin/api";
import { STATUS_LABEL, statusesOf, type PageRow, type PageStatus } from "@/lib/admin/cms";

/* Small pieces shared by the website screens. */

const statusTone: Record<PageStatus, "navy" | "gold" | "green" | "red" | "slate"> = {
  draft: "slate",
  published: "green",
  changes: "navy",
  in_review: "gold",
  changes_requested: "red",
};

export function StatusBadges({ page }: { page: Parameters<typeof statusesOf>[0] }) {
  return (
    <span className="inline-flex flex-wrap gap-1.5">
      {statusesOf(page).map((status) => (
        <Badge key={status} tone={statusTone[status]}>
          {STATUS_LABEL[status]}
        </Badge>
      ))}
    </span>
  );
}

/** When and by whom a page was last changed. An imported page has no editor yet. */
export function LastChange({ page }: { page: PageRow }) {
  if (!page.updatedBy) return <>Imported {formatDateTime(page.updatedAt)}</>;
  return (
    <>
      {formatDateTime(page.updatedAt)}
      <span className="block truncate text-xs">{page.updatedBy}</span>
    </>
  );
}

/** Loading or error message, until the data is there. */
export function Pending({ error, label }: { error: string | null; label: string }) {
  if (error) return <Alert tone="error">{error}</Alert>;
  return (
    <p role="status" className="flex items-center gap-2 text-sm text-slate-text">
      <Spinner /> {label}
    </p>
  );
}

/** Opens the saved draft in its own tab (one tab per page), so unsaved work in the editor stays open. */
export function PreviewLink({ page }: { page: { id: number; title: string } }) {
  return (
    <Link href={`/admin/preview/${page.id}`} target={`rm-preview-${page.id}`} prefetch={false} className={linkButton}>
      <span>
        Preview<span className="sr-only"> {page.title} (opens in a new tab)</span>
      </span>
    </Link>
  );
}

/** The main action of a screen, as a link. */
export const primaryLink =
  "inline-flex min-h-11 items-center justify-center rounded-xl bg-gold px-4 text-sm font-semibold text-navy shadow-soft " +
  "hover:bg-gold-light focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none";

export const linkButton =
  "inline-flex min-h-11 items-center justify-center rounded-xl border border-line bg-white px-4 text-sm font-semibold " +
  "text-navy hover:border-navy/40 hover:bg-mist focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none";
