"use client";

import { useEffect, useRef, useState } from "react";

import { AdminButton, Alert, SelectField, Spinner, TextField } from "@/components/admin/ui";
import { AdminApiError } from "@/lib/admin/api";
import {
  count,
  dimensions,
  fileSize,
  isConfirmed,
  KIND_OPTIONS,
  MAX_FILES,
  messageOf,
  NO_SOURCE,
  NOT_CONFIRMED,
  prepare,
  sourceFields,
  sourceProblems,
  uploadImage,
  type Candidate,
  type Limits,
  type MediaDetail,
  type MediaFolder,
  type MediaKind,
} from "@/lib/admin/media";
import { cn } from "@/lib/cn";

import { ConfirmationFields, FilePicker, Sheet, SourceFields, Thumb } from "./parts";

const KIND_HELP: Record<MediaKind, string | undefined> = {
  image: undefined,
  logo: "Best as PNG or WebP with a see-through background. Colours are kept exactly.",
  banner: "A wide picture for the top of a page.",
  illustration: "A drawing or diagram. Colours and sharp lines are kept where the file is small enough.",
};

type Row = Candidate & {
  altText: string;
  caption: string;
  state: "ready" | "sending" | "done" | "failed";
  message: string | null;
  /** The same picture is already in the library; the person may upload it anyway. */
  duplicate: boolean;
};

/** Look at the pictures first, describe them, then upload them one after the other. */
export function UploadDialog({
  folders,
  folder: startFolder = "",
  kind: startKind = "image",
  limits,
  onUploaded,
  onClose,
}: {
  folders: MediaFolder[];
  folder?: string;
  kind?: MediaKind;
  limits: Limits;
  onUploaded: (images: MediaDetail[]) => void;
  onClose: () => void;
}) {
  const [rows, setRows] = useState<Row[]>([]);
  const [reading, setReading] = useState(0);
  const [kind, setKind] = useState<MediaKind>(startKind);
  const [folder, setFolder] = useState(startFolder);
  const [confirmed, setConfirmed] = useState(NOT_CONFIRMED);
  const [source, setSource] = useState(NO_SOURCE);
  const [tried, setTried] = useState(false);
  const [sending, setSending] = useState(false);
  const alive = useRef(true);
  const list = useRef<HTMLUListElement>(null);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  const change = (key: string, values: Partial<Row>) =>
    setRows((list) => list.map((row) => (row.key === key ? { ...row, ...values } : row)));

  const add = async (files: File[]) => {
    const some = files.slice(0, MAX_FILES - rows.length);
    setReading(some.length);
    for (const file of some) {
      const candidate = await prepare(file, limits); // one at a time: light on memory
      if (!alive.current) return;
      setRows((list) => [...list, { ...candidate, altText: "", caption: "", state: "ready", message: null, duplicate: false }]);
      setReading((n) => n - 1);
    }
  };

  const waiting = rows.filter((row) => !row.problem && row.state !== "done");
  const done = rows.filter((row) => row.state === "done").length;
  const failed = rows.filter((row) => row.state === "failed").length;
  const unnamed = waiting.some((row) => !row.name.trim());
  const sourceMissing = sourceProblems(source);
  const sourceOk = Object.keys(sourceMissing).length === 0;

  const send = async () => {
    setTried(true);
    if (!sourceOk) return;
    setSending(true);
    const uploaded: MediaDetail[] = [];
    for (const row of waiting) {
      change(row.key, { state: "sending", message: null });
      try {
        const image = await uploadImage(row.file, confirmed, {
          name: row.name.trim(),
          altText: row.altText.trim(),
          ...(row.caption.trim() && { defaultCaption: row.caption.trim() }),
          ...sourceFields(source),
          kind,
          folder,
          ...(row.duplicate && { allowCopy: "true" }),
        });
        uploaded.push(image);
        change(row.key, { state: "done", duplicate: false });
      } catch (problem) {
        const known = problem instanceof AdminApiError;
        change(row.key, {
          state: "failed",
          message: known ? messageOf(problem) : "This image could not be uploaded.",
          duplicate: known && problem.code === "duplicate",
        });
        if (known && (problem.status === 401 || problem.status === 0)) break; // signed out or no connection
      }
      if (!alive.current) return;
    }
    setSending(false);
    if (uploaded.length) onUploaded(uploaded);
    // The results may be scrolled out of view: go to the first problem.
    requestAnimationFrame(() => {
      const target = list.current?.querySelector("[data-failed]") ?? list.current;
      target?.scrollIntoView({ block: "center" });
    });
  };

  return (
    <Sheet
      title="Upload images"
      busy={sending}
      onClose={onClose}
      footer={
        <>
          <p role="status" className="mr-auto text-sm text-slate-text">
            {sending
              ? `Uploading ${Math.min(done + 1, rows.length)} of ${done + waiting.length}…`
              : reading > 0
                ? "Opening the pictures…"
                : done + failed > 0
                  ? [done > 0 && `${count(done, "image")} uploaded.`, failed > 0 && `${count(failed, "image")} not uploaded, see above.`].filter(Boolean).join(" ")
                  : waiting.length > 0 && tried && !sourceOk
                    ? "Please say where the images come from."
                    : waiting.length > 0 && !isConfirmed(confirmed)
                      ? "Please confirm the points above first."
                      : ""}
          </p>
          <AdminButton tone="outline" onClick={onClose} disabled={sending}>
            {waiting.length ? "Cancel" : "Done"}
          </AdminButton>
          {waiting.length > 0 && (
            <AdminButton tone="primary" onClick={send} busy={sending} disabled={!isConfirmed(confirmed) || unnamed || reading > 0}>
              Upload {count(waiting.length, "image")}
            </AdminButton>
          )}
        </>
      }
    >
      <div className="flex flex-col gap-5">
        {rows.length < MAX_FILES && <FilePicker many disabled={sending || reading > 0} onFiles={add} />}
        {rows.length > 0 && (
          <ul ref={list} className="flex flex-col gap-3">
            {rows.map((row) => (
              <UploadRow key={row.key} row={row} locked={sending} onChange={(values) => change(row.key, values)} onRemove={() => setRows(rows.filter((other) => other !== row))} />
            ))}
          </ul>
        )}
        {waiting.length > 0 && (
          <>
            <div className="grid gap-4 sm:grid-cols-2">
              <SelectField
                label="Type"
                value={kind}
                onChange={(value) => setKind(value as MediaKind)}
                help={KIND_HELP[kind]}
                options={KIND_OPTIONS}
              />
              <SelectField
                label="Folder"
                value={folder}
                onChange={setFolder}
                options={[{ value: "", label: "Not in a folder" }, ...folders.map((item) => ({ value: String(item.id), label: item.name }))]}
              />
            </div>
            <SourceFields value={source} onChange={setSource} errors={tried ? sourceMissing : {}} many={waiting.length > 1} disabled={sending} />
            <ConfirmationFields value={confirmed} onChange={setConfirmed} many={waiting.length > 1} disabled={sending} />
            <p className="text-xs leading-relaxed text-slate-text">
              Hidden information such as the place where a photo was taken is removed. Very large pictures are made smaller (2,560 pixels at
              most), so keep your own originals. Uploading does not change the website.
            </p>
          </>
        )}
      </div>
    </Sheet>
  );
}

function UploadRow({ row, locked, onChange, onRemove }: { row: Row; locked: boolean; onChange: (values: Partial<Row>) => void; onRemove: () => void }) {
  const finished = row.state === "done";
  return (
    <li data-failed={row.state === "failed" || undefined} className={cn("flex flex-col gap-4 rounded-xl border p-3 sm:flex-row", row.problem || row.state === "failed" ? "border-red-700/40" : "border-line")}>
      {row.preview ? (
        <Thumb src={row.preview} alt={`Preview of ${row.name}`} whole className="aspect-[4/3] w-full shrink-0 rounded-lg sm:w-44" />
      ) : (
        <span className="grid aspect-[4/3] w-full shrink-0 place-items-center rounded-lg bg-mist text-xs text-slate-text sm:w-44">No preview</span>
      )}
      <div className="flex min-w-0 flex-1 flex-col gap-3">
        <p className="text-xs break-all text-slate-text">
          {row.file.name} · {fileSize(row.file.size)}
          {row.width > 0 && ` · ${dimensions(row)} pixels`}
        </p>
        {row.problem ? (
          <Alert tone="error">{row.problem}</Alert>
        ) : finished ? (
          <Alert tone="success">“{row.name}” is in the library.</Alert>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            <TextField label="Name" value={row.name} maxLength={120} disabled={locked} onChange={(name) => onChange({ name })} />
            <TextField
              label="Alternative text"
              value={row.altText}
              maxLength={200}
              disabled={locked}
              onChange={(altText) => onChange({ altText })}
              help="What the picture shows, for people who cannot see it."
            />
            <TextField
              label="Default caption (optional)"
              value={row.caption}
              maxLength={300}
              disabled={locked}
              onChange={(caption) => onChange({ caption })}
              help="Shown with the image unless a page gives its own caption."
              className="sm:col-span-2"
            />
          </div>
        )}
        {row.message && (
          <Alert tone="error">
            {row.message}
            {row.duplicate && " Press Upload again to add another copy, or remove it here."}
          </Alert>
        )}
      </div>
      <div className="shrink-0 self-end sm:self-start">
        {row.state === "sending" ? (
          <Spinner />
        ) : (
          !finished && (
            <AdminButton tone="ghost" onClick={onRemove} disabled={locked} aria-label={`Remove ${row.name} from this list`}>
              Remove
            </AdminButton>
          )
        )}
      </div>
    </li>
  );
}
