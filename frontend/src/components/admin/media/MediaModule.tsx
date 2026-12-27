"use client";

import { useState } from "react";

import { Pending } from "@/components/admin/cms";
import { AdminButton, Alert, ConfirmDialog, EmptyState, PageTitle, Panel, TextField } from "@/components/admin/ui";
import { adminApi, AdminApiError } from "@/lib/admin/api";
import { count, DEFAULT_LIMITS, messageOf, NO_FILTERS, type MediaFolder } from "@/lib/admin/media";
import { useAdminSession } from "@/lib/admin/session";
import { cn } from "@/lib/cn";

import { ImageDetail } from "./ImageDetail";
import { LogoPanel } from "./LogoPanel";
import { MediaFilters, MediaGrid, Pager, Sheet, useMediaList } from "./parts";
import { UploadDialog } from "./UploadDialog";

type Tab = "library" | "logo" | "bin";

/** The Media Library: every image and logo, the website logo and the recycle bin. */
export function MediaModule() {
  const { session } = useAdminSession();
  const may = session.state === "authenticated" ? session.user.permissions : null;
  const [tab, setTab] = useState<Tab>("library");
  const [filters, setFilters] = useState(NO_FILTERS);
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<string | null>(null);
  const [dialog, setDialog] = useState<"upload" | "folders" | null>(null);
  const bin = tab === "bin";
  const { list, loading, error, reload } = useMediaList(bin ? { q: filters.q } : filters, page, bin);
  const folders = list?.folders ?? [];
  const limits = list?.limits ?? DEFAULT_LIMITS;
  const filtered = JSON.stringify(filters) !== JSON.stringify(NO_FILTERS);

  const show = (next: Tab) => {
    setTab(next);
    setPage(1);
    setFilters(NO_FILTERS);
  };
  if (error && !list) {
    return (
      <>
        <PageTitle title="Media" description="Images and logos for the website." />
        <Alert tone="info" title="The Media Library cannot be opened now">
          {error}
        </Alert>
      </>
    );
  }
  return (
    <>
      <PageTitle
        title="Media"
        description="Images and logos for the website. Uploading or changing an image here never changes a live page by itself."
        actions={
          may?.manageMedia && (
            <>
              <AdminButton tone="outline" onClick={() => setDialog("folders")}>
                Folders
              </AdminButton>
              <AdminButton tone="primary" onClick={() => setDialog("upload")}>
                Upload images
              </AdminButton>
            </>
          )
        }
      />
      <div role="group" aria-label="Parts of the Media Library" className="flex flex-wrap gap-2">
        {(
          [
            ["library", "Library"],
            ["logo", "Website logo"],
            ["bin", list?.binCount ? `Recycle bin (${list.binCount})` : "Recycle bin"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            aria-pressed={tab === key}
            onClick={() => show(key)}
            className={cn(
              "min-h-11 rounded-full border px-4 text-sm font-semibold transition-colors focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none",
              tab === key ? "border-navy bg-navy text-white" : "border-line bg-white text-navy hover:bg-mist",
            )}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "logo" ? (
        <LogoPanel />
      ) : (
        <>
          {!bin && (
            <Panel>
              <MediaFilters
                filters={filters}
                folders={folders}
                onChange={(next) => {
                  setFilters(next);
                  setPage(1);
                }}
              />
            </Panel>
          )}
          <Panel
            title={!list ? undefined : filtered ? `${list.found} of ${count(list.total, "image")}` : count(list.total, "image")}
            description={bin ? "Deleted images stay here until a Super Admin deletes them permanently." : undefined}
            actions={
              filtered && (
                <AdminButton tone="ghost" onClick={() => show(tab)}>
                  Clear filters
                </AdminButton>
              )
            }
          >
            <p role="status" className="sr-only">
              {loading ? "Loading images" : `${list?.results.length ?? 0} images shown`}
            </p>
            {error && <Alert tone="error">{error}</Alert>}
            {!list ? (
              <Pending error={null} label="Loading images…" />
            ) : list.results.length ? (
              <div className={cn("transition-opacity", loading && "opacity-60")}>
                <MediaGrid images={list.results} action="Open" onOpen={(image) => setOpen(image.id)} />
                <Pager page={list.page} pages={list.pages} onPage={setPage} />
              </div>
            ) : (
              <EmptyState title={filtered ? "No image matches these filters" : bin ? "The recycle bin is empty" : "No images have been uploaded"}>
                {filtered
                  ? "Try another word, or clear the filters."
                  : !bin && "The website uses its own built-in artwork. Uploaded images can be chosen in the page editor."}
              </EmptyState>
            )}
          </Panel>
        </>
      )}

      {open && <ImageDetail key={open} id={open} folders={folders} limits={limits} onChanged={reload} onClose={() => setOpen(null)} />}
      {dialog === "upload" && (
        <UploadDialog
          folders={folders}
          folder={/^\d+$/.test(filters.folder) ? filters.folder : ""}
          limits={limits}
          onUploaded={() => {
            if (tab !== "library") show("library");
            setPage(1);
            reload();
          }}
          onClose={() => setDialog(null)}
        />
      )}
      {dialog === "folders" && <FolderDialog folders={folders} mayDelete={may?.binMedia ?? false} onChanged={reload} onClose={() => setDialog(null)} />}
    </>
  );
}

function FolderDialog({
  folders: first,
  mayDelete,
  onChanged,
  onClose,
}: {
  folders: MediaFolder[];
  mayDelete: boolean;
  onChanged: () => void;
  onClose: () => void;
}) {
  const [folders, setFolders] = useState(first);
  const [name, setName] = useState("");
  const [editing, setEditing] = useState<{ id: number; name: string } | null>(null);
  const [deleting, setDeleting] = useState<MediaFolder | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<string | null>(null);
  const send = async (path: string, method: "POST" | "PATCH" | "DELETE", body: object, message: string) => {
    setBusy(true);
    setProblem(null);
    setDone(null);
    try {
      const { results } = await adminApi<{ results: MediaFolder[] }>(path, { method, body });
      setFolders(results);
      setName("");
      setEditing(null);
      setDone(message);
      onChanged();
    } catch (failure) {
      setProblem(failure instanceof AdminApiError ? messageOf(failure) : "This could not be done. Please try again.");
    } finally {
      setDeleting(null);
      setBusy(false);
    }
  };
  return (
    <Sheet title="Folders" busy={busy} onClose={onClose}>
      <div className="flex flex-col gap-5">
        {problem && <Alert tone="error">{problem}</Alert>}
        {done && <Alert tone="success">{done}</Alert>}
        <form
          className="flex flex-wrap items-end gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            if (name.trim()) send("media/folders", "POST", { name }, "The folder was added.");
          }}
        >
          <TextField label="New folder" value={name} onChange={setName} maxLength={60} autoComplete="off" className="min-w-52 flex-1" />
          <AdminButton type="submit" tone="primary" busy={busy} disabled={!name.trim()}>
            Add folder
          </AdminButton>
        </form>
        {folders.length === 0 && <EmptyState title="There are no folders yet">Folders are only for finding images here. Visitors never see them.</EmptyState>}
        <ul className="divide-y divide-line">
          {folders.map((folder) =>
            editing?.id === folder.id ? (
              <li key={folder.id} className="py-3">
                <form
                  className="flex flex-wrap items-end gap-3"
                  onSubmit={(event) => {
                    event.preventDefault();
                    if (editing.name.trim()) send(`media/folders/${folder.id}`, "PATCH", { name: editing.name }, "The folder was renamed.");
                  }}
                >
                  <TextField
                    label={`New name for ${folder.name}`}
                    value={editing.name}
                    onChange={(value) => setEditing({ ...editing, name: value })}
                    maxLength={60}
                    autoFocus
                    className="min-w-52 flex-1"
                  />
                  <AdminButton type="submit" busy={busy} disabled={!editing.name.trim()}>
                    Save
                  </AdminButton>
                  <AdminButton tone="ghost" onClick={() => setEditing(null)}>
                    Cancel
                  </AdminButton>
                </form>
              </li>
            ) : (
              <li key={folder.id} className="flex flex-wrap items-center gap-3 py-3 text-sm">
                <span className="min-w-0 flex-1 font-semibold break-words">{folder.name}</span>
                <span className="text-slate-text">{count(folder.imageCount, "image")}</span>
                <AdminButton tone="outline" onClick={() => setEditing(folder)} aria-label={`Rename ${folder.name}`}>
                  Rename
                </AdminButton>
                {mayDelete && (
                  <AdminButton
                    tone="danger"
                    onClick={() => setDeleting(folder)}
                    disabled={!folder.isEmpty}
                    aria-label={`Delete ${folder.name}`}
                    title={folder.isEmpty ? undefined : "Move its images to another folder first"}
                  >
                    Delete
                  </AdminButton>
                )}
              </li>
            ),
          )}
        </ul>
        {folders.some((folder) => !folder.isEmpty) && mayDelete && (
          <p className="text-xs text-slate-text">A folder can be deleted when it is empty. Images in the recycle bin count too.</p>
        )}
      </div>
      <ConfirmDialog
        open={deleting !== null}
        title={`Delete the folder “${deleting?.name ?? ""}”?`}
        confirmLabel="Delete folder"
        tone="danger"
        busy={busy}
        onCancel={() => setDeleting(null)}
        onConfirm={() => deleting && send(`media/folders/${deleting.id}`, "DELETE", {}, "The folder was deleted.")}
      >
        The folder is empty, so no image is deleted.
      </ConfirmDialog>
    </Sheet>
  );
}
