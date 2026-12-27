"use client";

import { useEffect, useId, useRef, useState, type ReactNode } from "react";

import { AdminButton, Badge, SelectField, TextField } from "@/components/admin/ui";
import { useAdminData } from "@/lib/admin/cms";
import {
  ACCEPT,
  count,
  currentUrl,
  dimensions,
  KIND_LABELS,
  listPath,
  MAX_FILES,
  LICENCE_REMINDER_DAYS,
  SOURCE_OPTIONS,
  type Confirmations,
  type Filters,
  type MediaFolder,
  type MediaImage,
  type MediaList,
  type PageUse,
  type SourceDetails,
} from "@/lib/admin/media";
import { cn } from "@/lib/cn";

/* Pieces shared by the Media Library, the image chooser and the logo panel. */

/** A wide window over the screen. The page behind it stays as it was. */
export function Sheet({
  title,
  busy,
  onClose,
  footer,
  children,
}: {
  title: string;
  /** Closing has to wait, for example during an upload. */
  busy?: boolean;
  onClose: () => void;
  footer?: ReactNode;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) dialog.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(event) => {
        // Closing the computer's file window also sends "cancel", from the file button.
        if (event.target !== event.currentTarget) return;
        event.preventDefault();
        if (!busy) onClose();
      }}
      className="admin-dialog m-auto max-h-[calc(100dvh-1.5rem)] w-[min(64rem,calc(100vw-1.5rem))] overflow-hidden rounded-[var(--radius-card)] border border-line bg-white p-0 text-navy shadow-floating backdrop:bg-navy-950/55"
    >
      <div className="flex max-h-[calc(100dvh-1.5rem)] flex-col">
        <header className="flex items-center justify-between gap-4 border-b border-line px-5 py-3 sm:px-6">
          <h2 id={titleId} className="min-w-0 truncate text-lg font-bold">
            {title}
          </h2>
          <AdminButton tone="ghost" onClick={onClose} disabled={busy}>
            Close
          </AdminButton>
        </header>
        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-5 sm:px-6">{children}</div>
        {footer && (
          <footer className="flex flex-wrap items-center justify-end gap-2 border-t border-line bg-mist/50 px-5 py-3 sm:px-6">{footer}</footer>
        )}
      </div>
    </dialog>
  );
}

/** A quiet pattern behind see-through pictures. */
const CHECKS =
  "bg-[repeating-conic-gradient(rgb(16_38_77/0.06)_0_25%,transparent_0_50%)] bg-[length:16px_16px] bg-white";

export function Thumb({ src, alt = "", whole, className }: { src: string; alt?: string; whole?: boolean; className?: string }) {
  const [failed, setFailed] = useState<string | null>(null);
  if (failed === src) {
    return (
      <span className={cn("grid place-items-center bg-mist p-2 text-center text-xs text-slate-text", className)}>
        The picture could not be loaded
      </span>
    );
  }
  return (
    // Private pictures, already made in small sizes by the server.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={src}
      alt={alt}
      loading="lazy"
      decoding="async"
      draggable={false}
      onError={() => setFailed(src)}
      className={cn(whole ? "object-contain" : "object-cover", CHECKS, className)}
    />
  );
}

/* --- finding images --- */

/** One page of the library. The last result stays on screen while the next one loads. */
export function useMediaList(filters: Partial<Filters>, page: number, bin = false) {
  const { data, error, reload } = useAdminData<MediaList>(listPath(filters, page, bin));
  const [last, setLast] = useState<MediaList | null>(null);
  if (data && data !== last) setLast(data);
  return { list: data ?? last, loading: !data && !error, error, reload };
}

export function MediaFilters({
  filters,
  folders,
  onChange,
  short,
  anyKind = true,
}: {
  filters: Filters;
  folders: MediaFolder[];
  onChange: (filters: Filters) => void;
  /** Search, folder and type only. */
  short?: boolean;
  /** Off when only logos can be chosen. */
  anyKind?: boolean;
}) {
  const [text, setText] = useState(filters.q);
  const [shown, setShown] = useState(filters.q);
  if (shown !== filters.q) {
    // Cleared from outside.
    setShown(filters.q);
    setText(filters.q);
  }
  // Wait for a pause in typing before asking the server.
  const latest = useRef({ filters, onChange });
  useEffect(() => {
    latest.current = { filters, onChange };
  });
  useEffect(() => {
    const timer = window.setTimeout(() => {
      const now = latest.current;
      if (text.trim() !== now.filters.q) now.onChange({ ...now.filters, q: text.trim() });
    }, 350);
    return () => window.clearTimeout(timer);
  }, [text]);
  const select = (key: keyof Filters, label: string, options: [string, string][]) => (
    <SelectField
      label={label}
      value={filters[key]}
      onChange={(value) => onChange({ ...filters, q: text.trim(), [key]: value })}
      options={options.map(([value, name]) => ({ value, label: name }))}
    />
  );
  return (
    <div role="search" aria-label="Images" className={cn("grid gap-4 sm:grid-cols-2", !short && "lg:grid-cols-3")}>
      <TextField
        label="Search"
        value={text}
        onChange={setText}
        placeholder="Name or description"
        autoComplete="off"
        maxLength={100}
        className={short ? "sm:col-span-2" : undefined}
      />
      {select("folder", "Folder", [["", "All folders"], ["none", "Not in a folder"], ...folders.map((f) => [String(f.id), f.name] as [string, string])])}
      {anyKind &&
        select("kind", "Type", [
          ["", "Any type"],
          ["image", "Images"],
          ["logo", "Logos"],
          ["banner", "Banners"],
          ["illustration", "Illustrations"],
        ])}
      {!short && (
        <>
          {select("use", "Use", [
            ["", "Used and unused"],
            ["used", "Used anywhere"],
            ["unused", "Not used"],
            ["testimonial", "Used by a testimonial"],
          ])}
          {select("source", "Source", [
            ["", "Any source"],
            ...SOURCE_OPTIONS.map((option) => [option.value, option.label] as [string, string]),
            ["none", "Source not recorded"],
          ])}
          {select("licence", "Licence", [
            ["", "Any"],
            ["expiring", `Licence ending within ${LICENCE_REMINDER_DAYS} days or ended`],
          ])}
          {select("period", "Added", [["", "At any time"], ["week", "In the last 7 days"], ["month", "In the last month"], ["year", "In the last year"]])}
          {select("sort", "Order", [["newest", "Newest first"], ["oldest", "Oldest first"], ["name", "By name"], ["changed", "Last changed first"]])}
        </>
      )}
    </div>
  );
}

export function MediaGrid({
  images,
  action,
  onOpen,
  chosen,
  ineligible,
}: {
  images: MediaImage[];
  /** What the button does, for screen readers: "Open" or "Choose". */
  action: string;
  onOpen: (image: MediaImage) => void;
  chosen?: string;
  /** Why an image cannot be chosen, or null. It stays focusable so the reason can be read. */
  ineligible?: (image: MediaImage) => string | null;
}) {
  return (
    <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4">
      {images.map((image) => {
        const reason = ineligible?.(image) ?? null;
        const reasonId = `why-${image.id}`;
        return (
        <li key={image.id}>
          <button
            type="button"
            onClick={() => !reason && onOpen(image)}
            aria-disabled={reason ? true : undefined}
            aria-describedby={reason ? reasonId : undefined}
            aria-pressed={chosen === undefined ? undefined : chosen === image.id}
            className={cn(
              reason && "opacity-70 grayscale-[40%]",
              "group flex h-full w-full flex-col overflow-hidden rounded-2xl border bg-white text-left shadow-soft",
              "transition-[border-color,box-shadow,transform] duration-[var(--motion-base)] ease-[var(--ease-premium)]",
              "hover:-translate-y-0.5 hover:border-gold hover:shadow-raised focus-visible:ring-4 focus-visible:ring-blue-bright/30 focus-visible:outline-none",
              chosen === image.id ? "border-gold ring-2 ring-gold" : "border-line",
            )}
          >
            <span className="relative block">
              <Thumb src={currentUrl(image, "thumb")} whole={image.kind === "logo" || image.current.transparent} className="aspect-[4/3] w-full" />
              {image.kind !== "image" && (
                <span className="absolute top-2 left-2">
                  <Badge tone="gold">{KIND_LABELS[image.kind] ?? image.kind}</Badge>
                </span>
              )}
            </span>
            <span className="flex flex-1 flex-col gap-1 p-3">
              <span className="sr-only">{action} </span>
              <span className="line-clamp-2 text-sm font-semibold break-words text-navy">{image.name}</span>
              <span className="mt-auto flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-text">
                {dimensions(image.current)}
                {!image.binnedAt && (
                  <span className={image.useCount ? "font-semibold text-emerald-800" : undefined}>
                    {image.useCount ? `Used in ${count(image.useCount, "place")}` : "Not used"}
                  </span>
                )}
              </span>
              {(image.testimonialUses > 0 || !image.sourceRecorded || image.licenceExpiring) && (
                <span className="flex flex-wrap gap-1">
                  {image.testimonialUses > 0 && <Badge tone="navy">Testimonial photo</Badge>}
                  {!image.sourceRecorded && <Badge tone="slate">Source not recorded</Badge>}
                  {image.licenceExpiring && <Badge tone="red">Licence ending</Badge>}
                </span>
              )}
              {reason && (
                <span id={reasonId} className="text-xs font-semibold text-red-800">
                  Cannot be chosen: {reason}
                </span>
              )}
            </span>
          </button>
        </li>
        );
      })}
    </ul>
  );
}

export function Pager({ page, pages, onPage }: { page: number; pages: number; onPage: (page: number) => void }) {
  if (pages < 2) return null;
  return (
    <nav aria-label="More images" className="mt-5 flex items-center justify-center gap-3 text-sm text-slate-text">
      <AdminButton tone="outline" disabled={page <= 1} onClick={() => onPage(page - 1)}>
        Previous
      </AdminButton>
      <span>
        Page {page} of {pages}
      </span>
      <AdminButton tone="outline" disabled={page >= pages} onClick={() => onPage(page + 1)}>
        Next
      </AdminButton>
    </nav>
  );
}

/* --- choosing files --- */

export function FilePicker({ many, disabled, onFiles }: { many?: boolean; disabled?: boolean; onFiles: (files: File[]) => void }) {
  const id = useId();
  const [over, setOver] = useState(false);
  const take = (list: FileList | null) => {
    const files = [...(list ?? [])].slice(0, many ? MAX_FILES : 1);
    if (files.length && !disabled) onFiles(files);
  };
  return (
    <label
      htmlFor={id}
      onDragOver={(event) => {
        event.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(event) => {
        event.preventDefault();
        setOver(false);
        take(event.dataTransfer.files);
      }}
      className={cn(
        "flex cursor-pointer flex-col items-center gap-1.5 rounded-2xl border-2 border-dashed px-6 py-8 text-center transition-colors",
        "has-[:focus-visible]:ring-4 has-[:focus-visible]:ring-blue-bright/25",
        over ? "border-gold bg-gold/10" : "border-line bg-mist/50 hover:border-gold/70 hover:bg-gold/[0.05]",
        disabled && "pointer-events-none opacity-60",
      )}
    >
      <svg aria-hidden="true" viewBox="0 0 48 48" className="size-10 text-gold-dark" fill="none" stroke="currentColor" strokeWidth={2}>
        <path d="M24 32V15m0 0-7 7m7-7 7 7" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M9 30v4a6 6 0 0 0 6 6h18a6 6 0 0 0 6-6v-4" strokeLinecap="round" />
      </svg>
      <span className="text-sm font-semibold text-navy">{many ? "Choose images, or drop them here" : "Choose an image, or drop it here"}</span>
      <span className="text-xs text-slate-text">
        JPEG, PNG or WebP, up to 5 MB each{many ? `, ${MAX_FILES} at a time` : ""}. Nothing is sent yet.
      </span>
      <input
        id={id}
        type="file"
        accept={ACCEPT}
        multiple={many}
        disabled={disabled}
        onChange={(event) => {
          take(event.target.files);
          event.target.value = ""; // the same file can be chosen again
        }}
        className="sr-only"
      />
    </label>
  );
}

function Check({ checked, onChange, disabled, children }: { checked: boolean; onChange: (value: boolean) => void; disabled?: boolean; children: ReactNode }) {
  return (
    <label className="flex min-h-11 cursor-pointer items-start gap-3 py-2 text-sm leading-relaxed text-navy">
      <input
        type="checkbox"
        checked={checked}
        disabled={disabled}
        onChange={(event) => onChange(event.target.checked)}
        className="mt-0.5 size-5 shrink-0 accent-navy focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none"
      />
      <span>{children}</span>
    </label>
  );
}

/** Rights and consent, confirmed by a person before anything is uploaded. */
export function ConfirmationFields({
  value,
  onChange,
  many,
  disabled,
}: {
  value: Confirmations;
  onChange: (value: Confirmations) => void;
  many?: boolean;
  disabled?: boolean;
}) {
  return (
    <fieldset className="rounded-xl border border-gold/50 bg-gold/[0.05] px-4 py-2">
      <legend className="px-1.5 text-sm font-semibold">Please confirm</legend>
      <Check checked={value.rights} disabled={disabled} onChange={(rights) => onChange({ ...value, rights })}>
        The academy owns {many ? "these images" : "this image"} or has permission to use {many ? "them" : "it"}.
      </Check>
      <Check checked={value.people} disabled={disabled} onChange={(people) => onChange({ ...value, people, consent: false })}>
        {many ? "They show" : "It shows"} people who can be recognised.
      </Check>
      {value.people && (
        <Check checked={value.consent} disabled={disabled} onChange={(consent) => onChange({ ...value, consent })}>
          Everyone shown agreed to appear on the website. For a child, a parent or guardian agreed.
        </Check>
      )}
    </fieldset>
  );
}

/**
 * Where the pictures came from (decision M1). Required for every new upload;
 * licensed stock also needs the licence details and where the evidence is
 * kept. Nothing is filled in for the person.
 */
export function SourceFields({
  value,
  onChange,
  errors,
  many,
  disabled,
}: {
  value: SourceDetails;
  onChange: (value: SourceDetails) => void;
  errors: Partial<Record<keyof SourceDetails, string>>;
  many?: boolean;
  disabled?: boolean;
}) {
  const set = (key: keyof SourceDetails) => (text: string) => onChange({ ...value, [key]: text });
  return (
    <fieldset className="flex flex-col gap-4 rounded-xl border border-line px-4 pt-2 pb-4">
      <legend className="px-1.5 text-sm font-semibold">Where {many ? "these images come" : "this image comes"} from</legend>
      <SelectField
        label="Source"
        value={value.source}
        onChange={(text) => !disabled && set("source")(text)}
        error={errors.source}
        help={many ? "The same source is recorded for every image of this upload." : undefined}
        options={[{ value: "", label: "Choose…" }, ...SOURCE_OPTIONS]}
      />
      {value.source === "licensed_stock" && (
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label="Licence details"
            value={value.licenceDetails}
            onChange={set("licenceDetails")}
            maxLength={300}
            disabled={disabled}
            error={errors.licenceDetails}
            help="For example the licence name and what it allows."
          />
          <TextField
            label="Where the licence evidence is kept"
            value={value.licenceEvidence}
            onChange={set("licenceEvidence")}
            maxLength={200}
            disabled={disabled}
            error={errors.licenceEvidence}
            help="A reference, such as an invoice folder, not the document itself."
          />
        </div>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          label="Credit line (optional)"
          value={value.creditLine}
          onChange={set("creditLine")}
          maxLength={200}
          disabled={disabled}
          error={errors.creditLine}
          help="Only if a credit must be shown, in the exact words required."
        />
        <TextField
          label="Licence end date (optional)"
          type="date"
          value={value.licenceExpires}
          onChange={set("licenceExpires")}
          disabled={disabled}
          error={errors.licenceExpires}
          help={`A reminder only, shown ${LICENCE_REMINDER_DAYS} days ahead. Nothing expires or is removed automatically.`}
        />
      </div>
    </fieldset>
  );
}

/** Which page drafts get the new picture. Live pages are never changed here. */
export function PageChecklist({
  pages,
  chosen,
  onChange,
  disabled,
}: {
  pages: PageUse[];
  chosen: number[];
  onChange: (chosen: number[]) => void;
  disabled?: boolean;
}) {
  if (!pages.length) return <p className="text-sm text-slate-text">No page draft uses this image, so no page will change.</p>;
  return (
    <fieldset className="rounded-xl border border-line px-4 py-2">
      <legend className="px-1.5 text-sm font-semibold">Show the new picture in these page drafts</legend>
      {pages.map((page) => (
        <Check
          key={page.pageId}
          checked={chosen.includes(page.pageId)}
          disabled={disabled}
          onChange={(on) => onChange(on ? [...chosen, page.pageId] : chosen.filter((id) => id !== page.pageId))}
        >
          <span className="font-semibold">{page.title}</span> <span className="text-slate-text">{page.path}</span>
          {page.inReview && <span className="block text-xs text-red-800">Waiting for review: it must be submitted again afterwards.</span>}
        </Check>
      ))}
      <p className="pb-2 text-xs leading-relaxed text-slate-text">
        Pages that are not ticked keep the old picture. Live pages change only when they are published again. If an Editor makes this change,
        the wording of the changed sections needs approval again.
      </p>
    </fieldset>
  );
}
