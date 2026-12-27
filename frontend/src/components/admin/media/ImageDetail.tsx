"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { Pending } from "@/components/admin/cms";
import { AdminButton, Alert, Badge, ConfirmDialog, SelectField, TextField, useToast } from "@/components/admin/ui";
import { adminApi, AdminApiError, formatDateTime } from "@/lib/admin/api";
import { useAdminData } from "@/lib/admin/cms";
import {
  chooseVersion,
  count,
  currentUrl,
  dimensions,
  fileSize,
  FORMAT_LABEL,
  imageAction,
  isConfirmed,
  KIND_LABELS,
  KIND_OPTIONS,
  messageOf,
  NOT_CONFIRMED,
  prepare,
  replaceImage,
  SOURCE_OPTIONS,
  sourceLabel,
  type Candidate,
  type Changed,
  type Limits,
  type MediaDetail,
  type MediaFolder,
  type MediaVersion,
  type PageUse,
  type SiteUse,
  type TestimonialUse,
} from "@/lib/admin/media";
import { useAdminSession } from "@/lib/admin/session";
import { areaUrl } from "@/lib/admin/site";
import { STATUS_LABELS } from "@/lib/admin/testimonials";
import { mediaUrl } from "@/lib/cms/document";

import { ConfirmationFields, FilePicker, PageChecklist, Sheet, Thumb } from "./parts";

const draftPages = (image: MediaDetail) => image.uses.filter((use): use is PageUse => use.type === "page" && use.draft.length > 0);

/** One image: its details, where it is used, its versions, replacing and deleting. */
export function ImageDetail({
  id,
  folders,
  limits,
  onChanged,
  onClose,
}: {
  id: string;
  folders: MediaFolder[];
  limits: Limits;
  /** The list behind this window is out of date. */
  onChanged: () => void;
  onClose: () => void;
}) {
  const { session } = useAdminSession();
  const may = session.state === "authenticated" ? session.user.permissions : null;
  const { data, error, reload } = useAdminData<MediaDetail>(`media/${id}`);
  const [newer, setNewer] = useState<{ from: MediaDetail; image: MediaDetail } | null>(null);
  const image = newer && newer.from === data ? newer.image : data;
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const top = useRef<HTMLDivElement>(null);
  const [asking, setAsking] = useState<"bin" | "purge" | MediaVersion | null>(null);
  const [replacing, setReplacing] = useState(false);
  const toast = useToast();

  /** Runs one change, shows what happened and keeps this window up to date. */
  const run = async (work: () => Promise<MediaDetail | Changed | null>, message: string) => {
    setBusy(true);
    setProblem(null);
    setDone(null);
    try {
      const result = await work();
      onChanged();
      setAsking(null);
      setReplacing(false);
      if (result && data) {
        // A pop-up message would be hidden behind this window.
        const changed = "image" in result ? result : null;
        setNewer({ from: data, image: changed ? changed.image : (result as MediaDetail) });
        setDone(message + (changed?.updatedPages ? ` ${count(changed.updatedPages, "page draft")} updated.` : ""));
      } else {
        toast(message);
        onClose();
      }
    } catch (failure) {
      setAsking(null);
      setProblem(failure instanceof AdminApiError ? messageOf(failure) : "This could not be done. Please try again.");
      if (failure instanceof AdminApiError && failure.status === 409) {
        reload();
        onChanged();
      }
    } finally {
      setBusy(false);
      top.current?.scrollIntoView({ block: "start" });
    }
  };

  if (!image || !may) {
    return (
      <Sheet title="Image" onClose={onClose}>
        <Pending error={error} label="Loading image…" />
      </Sheet>
    );
  }
  const binned = image.binnedAt !== null;
  const used = image.uses.length > 0;
  return (
    <Sheet title={image.name} busy={busy} onClose={onClose}>
      <div ref={top} className="flex scroll-mt-5 flex-col gap-6">
        {problem && <Alert tone="error">{problem}</Alert>}
        {done && <Alert tone="success">{done}</Alert>}
        {!image.sourceRecorded && (
          <Alert tone="info" title="Source not recorded">
            This image was uploaded before sources were recorded. Nothing has been filled in for it.
          </Alert>
        )}
        {image.licenceExpiring && image.licenceExpires && (
          <Alert tone="info" title="Licence end date reminder">
            The licence end date recorded is {image.licenceExpires}. This is a reminder only: the image is not hidden, expired or removed.
          </Alert>
        )}
        {binned && (
          <Alert tone="info" title="In the recycle bin">
            This image cannot be chosen for pages until it is restored. It is kept here until a Super Admin deletes it permanently.
          </Alert>
        )}
        <div className="grid items-start gap-6 md:grid-cols-2">
          <div className="md:sticky md:top-0">
            <Thumb
              src={currentUrl(image, "medium")}
              alt={image.altText || image.name}
              whole
              className="max-h-[24rem] min-h-40 w-full rounded-xl border border-line"
            />
            <VersionFacts version={image.current} />
          </div>
          <DetailForm
            key={image.lockVersion}
            image={image}
            folders={folders}
            locked={!may.manageMedia || binned}
            busy={busy}
            onSave={(body) =>
              run(
                () => adminApi<MediaDetail>(`media/${id}`, { method: "PATCH", body: { ...body, lockVersion: image.lockVersion } }),
                "The details were saved.",
              )
            }
          />
        </div>

        {!binned && <Uses image={image} mayEdit={may.editContent} mayViewTestimonials={may.viewTestimonials} />}

        {replacing && !binned && (
          <ReplaceForm
            image={image}
            limits={limits}
            busy={busy}
            onCancel={() => setReplacing(false)}
            onReplace={(file, confirmed, pages) =>
              run(() => replaceImage(image, file, confirmed, pages), "The picture was replaced. The earlier one is kept under Versions.")
            }
          />
        )}

        {image.versions.length > 1 && (
          <section aria-labelledby="versions-heading">
            <h3 id="versions-heading" className="text-base font-bold">
              Versions
            </h3>
            <ul className="mt-3 grid gap-3 sm:grid-cols-2">
              {image.versions.map((version) => (
                <li key={version.number} className="flex gap-3 rounded-xl border border-line p-3">
                  <Thumb src={mediaUrl({ id, version: version.number }, "thumb")} whole className="size-20 shrink-0 rounded-lg" />
                  <div className="min-w-0 text-sm">
                    <p className="font-semibold">
                      Version {version.number} {version.number === image.current.number && <Badge tone="green">Current</Badge>}
                    </p>
                    <p className="text-xs text-slate-text">{formatDateTime(version.uploadedAt)}</p>
                    <p className="truncate text-xs text-slate-text">{version.uploadedBy}</p>
                    {version.number !== image.current.number && may.manageMedia && !binned && (
                      <button
                        type="button"
                        onClick={() => setAsking(version)}
                        className="mt-1 min-h-9 font-semibold text-blue-bright hover:underline focus-visible:ring-2 focus-visible:ring-blue-bright focus-visible:outline-none"
                      >
                        Use this version
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          </section>
        )}

        <div className="flex flex-wrap gap-2 border-t border-line pt-5">
          {may.manageMedia && !binned && !replacing && (
            <AdminButton tone="navy" onClick={() => setReplacing(true)}>
              Replace picture
            </AdminButton>
          )}
          {may.binMedia && !binned && (
            <AdminButton tone="danger" onClick={() => setAsking("bin")} disabled={used || busy} aria-describedby={used ? "why-not-deleted" : undefined}>
              Delete
            </AdminButton>
          )}
          {may.binMedia && binned && (
            <AdminButton tone="primary" busy={busy} onClick={() => run(() => imageAction(image, "restore"), `“${image.name}” was restored.`)}>
              Restore
            </AdminButton>
          )}
          {may.purgeMedia && binned && (
            <AdminButton
              tone="danger"
              onClick={() => setAsking("purge")}
              disabled={image.olderPageVersions > 0 || used || busy}
              aria-describedby={image.olderPageVersions || used ? "why-not-purged" : undefined}
            >
              Delete permanently
            </AdminButton>
          )}
          {may.binMedia && !binned && used && (
            <p id="why-not-deleted" className="w-full text-sm text-slate-text">
              This image is in use, so it cannot be deleted. Remove it from the places above first.
              {image.testimonialUses > 0 &&
                " A testimonial photo stays protected while any testimonial names it, including archived and withdrawn ones."}
            </p>
          )}
          {binned && (image.olderPageVersions > 0 || used) && (
            <p id="why-not-purged" className="w-full text-sm text-slate-text">
              {used
                ? "Something still uses this image, so it cannot be deleted permanently."
                : image.olderTestimonialVersions > 0
                  ? `${count(image.olderPageVersions, "saved version")} still ${image.olderPageVersions === 1 ? "names" : "name"} this image (${count(image.olderTestimonialVersions, "testimonial history entry", "testimonial history entries")}). It stays in the recycle bin so that history is complete.`
                  : `${count(image.olderPageVersions, "saved page version")} still ${image.olderPageVersions === 1 ? "shows" : "show"} this image. It stays in the recycle bin so that those versions can still be restored.`}
            </p>
          )}
        </div>
      </div>

      <ConfirmDialog
        open={asking === "bin"}
        title={`Delete “${image.name}”?`}
        confirmLabel="Move to the recycle bin"
        tone="danger"
        busy={busy}
        onCancel={() => setAsking(null)}
        onConfirm={() => run(async () => (await imageAction(image, "bin"), null), `“${image.name}” was moved to the recycle bin.`)}
      >
        Nothing uses this image now. It goes to the recycle bin, and you can restore it from there.
      </ConfirmDialog>
      <ConfirmDialog
        open={asking === "purge"}
        title={`Delete “${image.name}” permanently?`}
        confirmLabel="Delete permanently"
        tone="danger"
        busy={busy}
        onCancel={() => setAsking(null)}
        onConfirm={() => run(async () => (await imageAction(image, "purge"), null), `“${image.name}” was deleted permanently.`)}
      >
        The picture and all its versions are removed. This cannot be undone, except from a backup.
      </ConfirmDialog>
      {asking !== null && typeof asking === "object" && (
        <VersionDialog
          image={image}
          version={asking}
          busy={busy}
          onClose={() => setAsking(null)}
          onChoose={(pages) =>
            run(() => chooseVersion(image, asking.number, pages), `Version ${asking.number} is the current picture again.`)
          }
        />
      )}
    </Sheet>
  );
}

function VersionFacts({ version }: { version: MediaVersion }) {
  const facts: [string, string][] = [
    ["Size", `${dimensions(version)} pixels, ${fileSize(version.bytes)}`],
    ["Uploaded as", FORMAT_LABEL[version.sourceFormat] + (version.transparent ? ", see-through background" : "")],
    ["Uploaded", `${formatDateTime(version.uploadedAt)}${version.uploadedBy ? ` by ${version.uploadedBy}` : ""}`],
    ["People", version.showsPeople ? "Shows recognisable people; consent was confirmed" : "None marked"],
  ];
  return (
    <dl className="mt-3 grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1 text-xs">
      {facts.map(([name, value]) => (
        <div key={name} className="contents">
          <dt className="font-semibold">{name}</dt>
          <dd className="break-words text-slate-text">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

type Details = {
  name: string;
  description: string;
  altText: string;
  kind: string;
  folder: string;
  source: string;
  licenceDetails: string;
  licenceEvidence: string;
  creditLine: string;
  licenceExpires: string;
  defaultCaption: string;
};

function SourceSummary({ image }: { image: MediaDetail }) {
  const facts: [string, string][] = [
    ["Source", sourceLabel(image.source)],
    ...(image.source === "licensed_stock"
      ? ([
          ["Licence details", image.licenceDetails || "Not recorded"],
          ["Licence evidence kept at", image.licenceEvidence || "Not recorded"],
        ] as [string, string][])
      : []),
    ["Credit line", image.creditLine || "None"],
    ["Licence end date", image.licenceExpires ? `${image.licenceExpires} (a reminder only)` : "None"],
    ["Default caption", image.defaultCaption || "None"],
  ];
  return (
    <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1 text-xs">
      {facts.map(([name, value]) => (
        <div key={name} className="contents">
          <dt className="font-semibold">{name}</dt>
          <dd className="break-words text-slate-text">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function DetailForm({
  image,
  folders,
  locked,
  busy,
  onSave,
}: {
  image: MediaDetail;
  folders: MediaFolder[];
  locked: boolean;
  busy: boolean;
  onSave: (body: Record<string, unknown>) => void;
}) {
  const saved: Details = {
    name: image.name,
    description: image.description,
    altText: image.altText,
    kind: image.kind,
    folder: image.folder ? String(image.folder.id) : "",
    source: image.source,
    licenceDetails: image.licenceDetails,
    licenceEvidence: image.licenceEvidence,
    creditLine: image.creditLine,
    licenceExpires: image.licenceExpires ?? "",
    defaultCaption: image.defaultCaption,
  };
  const [values, setValues] = useState(saved);
  const [tried, setTried] = useState(false);
  const set = (key: keyof Details) => (value: string) => setValues({ ...values, [key]: value });
  const changedKeys = (Object.keys(saved) as (keyof Details)[]).filter((key) => saved[key] !== values[key]);
  const changed = changedKeys.length > 0;
  const licensed = values.source === "licensed_stock";
  const errors: Partial<Record<keyof Details, string>> = {};
  if (licensed && !values.licenceDetails.trim()) errors.licenceDetails = "Licensed stock needs the licence details.";
  if (licensed && !values.licenceEvidence.trim()) errors.licenceEvidence = "Licensed stock needs where the licence evidence is kept.";
  if (locked) {
    return (
      <div className="flex flex-col gap-4">
        <dl className="flex flex-col gap-3 text-sm">
          {[
            ["Type", KIND_LABELS[image.kind] ?? image.kind],
            ["Description", image.description],
            ["Alternative text", image.altText],
            ["Folder", image.folder?.name],
          ].map(([label, value]) => (
            <div key={label}>
              <dt className="font-semibold">{label}</dt>
              <dd className="whitespace-pre-line text-slate-text">{value || "Not set"}</dd>
            </div>
          ))}
        </dl>
        <SourceSummary image={image} />
      </div>
    );
  }
  return (
    <form
      noValidate
      className="flex flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        setTried(true);
        if (Object.keys(errors).length || !values.name.trim()) return;
        // Only what changed is sent, so nothing else is touched.
        const body: Record<string, unknown> = {};
        for (const key of changedKeys) body[key] = values[key];
        if ("folder" in body) body.folder = values.folder ? Number(values.folder) : null;
        if ("licenceExpires" in body) body.licenceExpires = values.licenceExpires || null;
        onSave(body);
      }}
    >
      <TextField label="Name" value={values.name} onChange={set("name")} maxLength={120} required error={tried && !values.name.trim() ? "Enter a name." : undefined} />
      <div className="flex flex-col gap-1.5">
        <label htmlFor="media-description" className="text-sm font-semibold">
          Description
        </label>
        <textarea
          id="media-description"
          rows={3}
          maxLength={500}
          value={values.description}
          onChange={(event) => set("description")(event.target.value)}
          aria-describedby="media-description-help"
          className="block w-full resize-y rounded-xl border border-line bg-white px-4 py-3 text-base hover:border-navy/30 focus-visible:border-blue-bright focus-visible:ring-4 focus-visible:ring-blue-bright/20 focus-visible:outline-none"
        />
        <p id="media-description-help" className="text-xs text-slate-text">
          Only for administrators, and used by the search.
        </p>
      </div>
      <TextField
        label="Alternative text"
        value={values.altText}
        onChange={set("altText")}
        maxLength={200}
        help="Suggested when the image is added to a page. Pages that already use it keep their own text."
      />
      <TextField
        label="Default caption"
        value={values.defaultCaption}
        onChange={set("defaultCaption")}
        maxLength={300}
        help="Shown with the image unless a page gives its own caption for that place. Captions pages already give are not changed."
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label="Folder"
          value={values.folder}
          onChange={set("folder")}
          options={[{ value: "", label: "Not in a folder" }, ...folders.map((item) => ({ value: String(item.id), label: item.name }))]}
        />
        <SelectField label="Type" value={values.kind} onChange={set("kind")} options={KIND_OPTIONS} />
      </div>
      <fieldset className="flex flex-col gap-4 rounded-xl border border-line px-4 pt-2 pb-4">
        <legend className="px-1.5 text-sm font-semibold">Source and licence</legend>
        <SelectField
          label="Source"
          value={values.source}
          onChange={set("source")}
          help={!saved.source ? "Uploaded before sources were recorded. Choose one only if you know where it came from." : undefined}
          options={[...(saved.source ? [] : [{ value: "", label: "Source not recorded" }]), ...SOURCE_OPTIONS]}
        />
        {licensed && (
          <div className="grid gap-4 sm:grid-cols-2">
            <TextField label="Licence details" value={values.licenceDetails} onChange={set("licenceDetails")} maxLength={300} error={tried ? errors.licenceDetails : undefined} />
            <TextField
              label="Where the licence evidence is kept"
              value={values.licenceEvidence}
              onChange={set("licenceEvidence")}
              maxLength={200}
              error={tried ? errors.licenceEvidence : undefined}
              help="A reference, such as an invoice folder."
            />
          </div>
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Credit line (optional)" value={values.creditLine} onChange={set("creditLine")} maxLength={200} />
          <TextField
            label="Licence end date (optional)"
            type="date"
            value={values.licenceExpires}
            onChange={set("licenceExpires")}
            help="A reminder only. Nothing expires or is removed automatically."
          />
        </div>
      </fieldset>
      <div className="flex flex-wrap gap-2">
        <AdminButton type="submit" tone="primary" busy={busy} disabled={!changed}>
          Save details
        </AdminButton>
        {changed && (
          <AdminButton
            tone="ghost"
            onClick={() => {
              setValues(saved);
              setTried(false);
            }}
            disabled={busy}
          >
            Undo
          </AdminButton>
        )}
      </div>
    </form>
  );
}

const placeOf = (use: PageUse | SiteUse, mayEdit: boolean) =>
  use.type === "site"
    ? { about: "Site setting, used on every page", href: areaUrl(use.area), action: "Open" }
    : { about: use.path, href: `/admin/pages/${use.pageId}${mayEdit ? "/edit" : ""}`, action: "Open page" };

const linkClass =
  "inline-flex min-h-10 items-center rounded-lg border border-line px-3 font-semibold hover:bg-mist focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none";

function Uses({ image, mayEdit, mayViewTestimonials }: { image: MediaDetail; mayEdit: boolean; mayViewTestimonials: boolean }) {
  const places = image.uses.filter((use): use is PageUse | SiteUse => use.type !== "testimonial");
  const testimonials = image.uses.filter((use): use is TestimonialUse => use.type === "testimonial");
  return (
    <section aria-labelledby="uses-heading" className="flex flex-col gap-4">
      <h3 id="uses-heading" className="text-base font-bold">
        Where it is used
      </h3>
      {image.uses.length === 0 && <p className="text-sm text-slate-text">Nothing uses this image now.</p>}
      {places.length > 0 && (
        <div>
          <h4 className="text-sm font-semibold text-slate-text">Pages and site areas</h4>
          <ul className="mt-1 divide-y divide-line">
            {places.map((use) => {
              const place = placeOf(use, mayEdit);
              return (
                <li key={place.href} className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2 py-3 text-sm">
                  <div className="min-w-0">
                    <p>
                      <span className="font-semibold">{use.title}</span> <span className="text-slate-text">{place.about}</span>
                    </p>
                    {(["draft", "live"] as const).flatMap((where) =>
                      use[where].map((spot, n) => (
                        <p key={where + n} className="mt-1 flex flex-wrap items-center gap-2 text-slate-text">
                          <Badge tone={where === "live" ? "green" : "slate"}>{where === "live" ? "Live" : "Draft"}</Badge>
                          {spot.section}
                          <Old version={spot.version} image={image} />
                        </p>
                      )),
                    )}
                  </div>
                  <Link href={place.href} className={linkClass}>
                    {place.action}
                    <span className="sr-only"> {use.title}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      )}
      {testimonials.length > 0 && (
        <div>
          <h4 className="text-sm font-semibold text-slate-text">Testimonials</h4>
          <p className="mt-1 text-xs text-slate-text">
            Shown by reference and status only. Testimonials are not on the website yet.
          </p>
          <ul className="mt-1 divide-y divide-line">
            {testimonials.map((use) => (
              <li key={use.reference} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-3 text-sm">
                <p className="flex flex-wrap items-center gap-2">
                  <span className="font-mono font-semibold">{use.reference}</span>
                  <Badge tone={use.live ? "green" : "slate"}>{STATUS_LABELS[use.status] ?? use.status}</Badge>
                  {use.withdrawn && <Badge tone="red">Consent withdrawn</Badge>}
                  <Old version={use.version} image={image} />
                </p>
                {mayViewTestimonials && (
                  <Link href={`/admin/testimonials/${use.reference}`} className={linkClass}>
                    Open testimonial
                    <span className="sr-only"> {use.reference}</span>
                  </Link>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
      {image.olderTestimonialVersions > 0 && (
        <p className="text-xs text-slate-text">
          Also named in {count(image.olderTestimonialVersions, "testimonial history entry", "testimonial history entries")}, so it cannot be
          deleted permanently.
        </p>
      )}
    </section>
  );
}

const Old = ({ version, image }: { version: number; image: MediaDetail }) =>
  version === image.current.number ? null : <Badge tone="navy">Shows version {version}</Badge>;

function ReplaceForm({
  image,
  limits,
  busy,
  onReplace,
  onCancel,
}: {
  image: MediaDetail;
  limits: Limits;
  busy: boolean;
  onReplace: (file: File, confirmed: typeof NOT_CONFIRMED, pages: PageUse[]) => void;
  onCancel: () => void;
}) {
  const pages = draftPages(image);
  const [chosen, setChosen] = useState(() => pages.map((page) => page.pageId));
  const [file, setFile] = useState<Candidate | null>(null);
  const [confirmed, setConfirmed] = useState(NOT_CONFIRMED);
  const ref = useRef<HTMLElement>(null);
  useEffect(() => {
    // Braces matter: newer browsers return a promise here, which React would take for a clean-up.
    ref.current?.scrollIntoView({ block: "start" });
  }, []);
  return (
    <section ref={ref} aria-labelledby="replace-heading" className="feedback-enter scroll-mt-4 rounded-2xl border border-gold/60 p-4 sm:p-5">
      <h3 id="replace-heading" className="text-base font-bold">
        Replace the picture
      </h3>
      <p className="mt-1 mb-4 text-sm text-slate-text">The old picture is kept as an earlier version, so you can go back.</p>
      <div className="flex flex-col gap-4">
        {file && !file.problem ? (
          <div className="grid grid-cols-2 gap-4">
            {[
              ["Now", currentUrl(image, "medium"), dimensions(image.current)],
              ["New", file.preview ?? "", `${dimensions(file)}, ${fileSize(file.file.size)}`],
            ].map(([label, src, text]) => (
              <figure key={label}>
                <Thumb src={src} alt={`${label}: ${image.name}`} whole className="aspect-[4/3] w-full rounded-xl border border-line" />
                <figcaption className="mt-1.5 text-xs text-slate-text">
                  <span className="font-semibold text-navy">{label}</span> {text}
                </figcaption>
              </figure>
            ))}
          </div>
        ) : (
          <FilePicker onFiles={async ([next]) => setFile(await prepare(next, limits))} />
        )}
        {file?.problem && <Alert tone="error">{file.problem}</Alert>}
        {file && !file.problem && (
          <>
            <PageChecklist pages={pages} chosen={chosen} onChange={setChosen} disabled={busy} />
            <ConfirmationFields value={confirmed} onChange={setConfirmed} disabled={busy} />
            <p className="text-xs text-slate-text">
              Captions that pages give for this image are kept. Check afterwards that the name, alternative text and captions still fit the new
              picture.
            </p>
          </>
        )}
        <div className="flex flex-wrap gap-2">
          {file && !file.problem && (
            <>
              <AdminButton
                tone="primary"
                busy={busy}
                disabled={!isConfirmed(confirmed)}
                onClick={() => onReplace(file.file, confirmed, pages.filter((page) => chosen.includes(page.pageId)))}
              >
                Replace
              </AdminButton>
              <AdminButton tone="outline" onClick={() => setFile(null)} disabled={busy}>
                Choose another file
              </AdminButton>
            </>
          )}
          <AdminButton tone="ghost" onClick={onCancel} disabled={busy}>
            Cancel
          </AdminButton>
        </div>
      </div>
    </section>
  );
}

function VersionDialog({
  image,
  version,
  busy,
  onChoose,
  onClose,
}: {
  image: MediaDetail;
  version: MediaVersion;
  busy: boolean;
  onChoose: (pages: PageUse[]) => void;
  onClose: () => void;
}) {
  const pages = draftPages(image);
  const [chosen, setChosen] = useState(() => pages.map((page) => page.pageId));
  return (
    <Sheet
      title={`Use version ${version.number} of “${image.name}”`}
      busy={busy}
      onClose={onClose}
      footer={
        <>
          <AdminButton tone="outline" onClick={onClose} disabled={busy}>
            Cancel
          </AdminButton>
          <AdminButton tone="primary" busy={busy} onClick={() => onChoose(pages.filter((page) => chosen.includes(page.pageId)))}>
            Use this version
          </AdminButton>
        </>
      }
    >
      <div className="grid gap-5 sm:grid-cols-[14rem_minmax(0,1fr)]">
        <Thumb src={mediaUrl({ id: image.id, version: version.number }, "medium")} alt={image.altText || image.name} whole className="w-full rounded-xl border border-line" />
        <PageChecklist pages={pages} chosen={chosen} onChange={setChosen} disabled={busy} />
      </div>
    </Sheet>
  );
}
