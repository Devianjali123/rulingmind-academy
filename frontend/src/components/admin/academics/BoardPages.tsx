"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { linkButton, StatusBadges } from "@/components/admin/cms";
import { AdminButton, Alert, Badge, ConfirmDialog, EmptyState, Panel, useToast } from "@/components/admin/ui";
import { statusLabel, type AcademicRow, type Offer } from "@/lib/admin/academics";
import { adminApi, AdminApiError } from "@/lib/admin/api";
import { useAdminData, type PageRow } from "@/lib/admin/cms";

import { useMay } from "./parts";

export type BoardPage = PageRow & { classLevelId: number; boardId: number; status: string | null };

const tone = (status: string) => (status === "available" ? "green" : status === "not_offered" ? "red" : status === "paused" ? "slate" : "gold");

/** Shown on a board page that the academic records no longer support. Nothing is removed by itself. */
export function BoardPageWarning({ pageId }: { pageId: number }) {
  const { data } = useAdminData<{ results: BoardPage[] }>("cms/board-pages");
  const row = data?.results.find((item) => item.id === pageId);
  if (!row || (row.status !== "paused" && row.status !== "not_offered")) return null;
  return (
    <Alert tone="info" title={`The academic records say “${statusLabel(row.status)}” for this board in this class`}>
      This page is kept as it is: nothing is deleted or unpublished by itself. Check its content, or change the academic records.
    </Alert>
  );
}

/** Every board of a class can have its own page, with its own content. The same for all seven classes. */
export function BoardPages({ level, offer, boards }: { level: AcademicRow; offer: Offer; boards: AcademicRow[] }) {
  const may = useMay();
  const router = useRouter();
  const toast = useToast();
  const { data, error } = useAdminData<{ results: BoardPage[] }>("cms/board-pages");
  const [creating, setCreating] = useState<AcademicRow | null>(null);
  const [busy, setBusy] = useState(false);
  const own = data?.results.filter((page) => page.classLevelId === level.id) ?? [];
  const status = (board: AcademicRow) => offer.boards.find((item) => item.boardId === board.id)?.status ?? "";
  const listed = boards.filter((board) => status(board) || own.some((page) => page.boardId === board.id));
  const create = async () => {
    if (!creating) return;
    setBusy(true);
    try {
      const page = await adminApi<{ id: number; title: string }>("cms/board-pages", {
        method: "POST",
        body: { classLevelId: level.id, boardId: creating.id },
      });
      setCreating(null);
      toast(`${page.title} was created as an empty draft. Nothing was published.`);
      router.push(`/admin/pages/${page.id}`);
    } catch (problem) {
      setCreating(null);
      toast(problem instanceof AdminApiError ? problem.message : "The page could not be created.", "error");
    }
    setBusy(false);
  };
  return (
    <Panel title="Board pages" description={`Each board of ${level.label} can have its own page. No content is shared with another class.`}>
      {!data ? (
        <p className="text-sm text-slate-text">{error ?? "Loading board pages…"}</p>
      ) : !listed.length ? (
        <EmptyState title="Not entered yet">Choose at least one board for this class first.</EmptyState>
      ) : (
        <ul className="-my-5 divide-y divide-line">
          {listed.map((board) => {
            const page = own.find((item) => item.boardId === board.id);
            const decided = status(board);
            const warn = page && (decided === "paused" || decided === "not_offered");
            return (
              <li key={board.id} className="flex flex-col gap-3 py-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="flex flex-wrap items-center gap-2 font-semibold break-words text-navy">
                      {String(board.shortName || board.label)}
                      <Badge tone={decided ? tone(decided) : "slate"}>{statusLabel(decided)}</Badge>
                    </p>
                    <p className="text-sm break-all text-slate-text">{page ? page.path : "No page yet"}</p>
                  </div>
                  {page ? (
                    <div className="flex flex-wrap items-center gap-3">
                      <StatusBadges page={page} />
                      <Link href={`/admin/pages/${page.id}`} className={linkButton}>
                        Open page<span className="sr-only"> {page.title}</span>
                      </Link>
                    </div>
                  ) : (
                    may.pages &&
                    board.isActive &&
                    decided !== "not_offered" && (
                      <AdminButton tone="outline" onClick={() => setCreating(board)}>
                        Create page<span className="sr-only"> for {String(board.shortName || board.label)}</span>
                      </AdminButton>
                    )
                  )}
                </div>
                {warn && (
                  <p className="text-sm font-medium text-red-800">
                    This board is “{statusLabel(decided)}” for {level.label}, but its page still exists. Nothing was removed or
                    unpublished.
                  </p>
                )}
              </li>
            );
          })}
        </ul>
      )}
      <ConfirmDialog
        open={creating !== null}
        title={`Create a page for ${level.label} ${creating?.shortName || creating?.label || ""}?`}
        confirmLabel="Create empty page"
        tone="primary"
        busy={busy}
        onConfirm={() => void create()}
        onCancel={() => setCreating(null)}
      >
        The page starts as an empty draft. Nothing is copied from another class, also not from Class 10. Nothing is published.
      </ConfirmDialog>
    </Panel>
  );
}
