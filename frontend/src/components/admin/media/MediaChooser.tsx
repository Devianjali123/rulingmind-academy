"use client";

import { useState } from "react";

import { Pending } from "@/components/admin/cms";
import { AdminButton, Alert, EmptyState } from "@/components/admin/ui";
import { NO_FILTERS, type Filters, type MediaImage, type MediaKind } from "@/lib/admin/media";
import { cn } from "@/lib/cn";

import { MediaFilters, MediaGrid, Pager, Sheet, useMediaList } from "./parts";
import { UploadDialog } from "./UploadDialog";

/** Pick one image of the library, or upload a new one on the way. */
export function MediaChooser({
  title,
  kind = "",
  chosen = "",
  mayUpload,
  ineligible,
  note,
  onChoose,
  onClose,
}: {
  title: string;
  /** Why an image cannot be chosen here, or null when it can (shown on the image; checked again on choosing). */
  ineligible?: (image: MediaImage) => string | null;
  /** A short explanation above the images. */
  note?: string;
  /** Show only this type. */
  kind?: MediaKind | "";
  chosen?: string;
  mayUpload: boolean;
  onChoose: (image: MediaImage) => void;
  onClose: () => void;
}) {
  const [filters, setFilters] = useState<Filters>({ ...NO_FILTERS, kind });
  const [page, setPage] = useState(1);
  const [uploading, setUploading] = useState(false);
  const { list, loading, error, reload } = useMediaList(filters, page);
  return (
    <Sheet
      title={title}
      onClose={onClose}
      footer={
        mayUpload &&
        list && (
          <AdminButton tone="navy" onClick={() => setUploading(true)}>
            Upload a new {kind === "logo" ? "logo" : "image"}
          </AdminButton>
        )
      }
    >
      {!list ? (
        <Pending error={error} label="Loading images…" />
      ) : (
        <div className="flex flex-col gap-5">
          {error && <Alert tone="error">{error}</Alert>}
          <MediaFilters
            short
            anyKind={!kind}
            filters={filters}
            folders={list.folders}
            onChange={(next) => {
              setFilters(next);
              setPage(1);
            }}
          />
          {note && <p className="rounded-xl border border-line bg-mist px-4 py-3 text-sm text-slate-text">{note}</p>}
          {list.results.length ? (
            <div className={cn("transition-opacity", loading && "opacity-60")}>
              <MediaGrid images={list.results} action="Choose" chosen={chosen} onOpen={onChoose} ineligible={ineligible} />
              <Pager page={list.page} pages={list.pages} onPage={setPage} />
            </div>
          ) : (
            <EmptyState title={kind === "logo" ? "No logo matches" : list.total ? "No image matches" : "The library is empty"}>
              {mayUpload && `You can upload one with the button below.${kind === "logo" ? " An image of the library can also be marked as a logo in its details." : ""}`}
            </EmptyState>
          )}
        </div>
      )}
      {uploading && list && (
        <UploadDialog
          folders={list.folders}
          kind={kind || "image"}
          limits={list.limits}
          onUploaded={(images) => {
            if (images.length === 1) onChoose(images[0]);
            else {
              setFilters({ ...NO_FILTERS, kind });
              setPage(1);
              reload();
            }
          }}
          onClose={() => setUploading(false)}
        />
      )}
    </Sheet>
  );
}
