"use client";

/**
 * Stage 5-4: creating and changing a testimonial, with a live preview.
 *
 * The wording is the person's own (T5): it can be typed and fixed freely
 * until the first review request; after that a change needs the person's
 * approval and a note. Possible claims are flagged, never silently changed
 * (T8). Under 18 needs a parent's or guardian's consent and has no photo
 * (T3). Django checks all of this again; nothing is kept in browser storage.
 */

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";

import { linkButton, Pending } from "@/components/admin/cms";
import { MediaChooser } from "@/components/admin/media/MediaChooser";
import {
  Checkbox,
  ClaimsWarning,
  describeError,
  PreviewCard,
  ProblemBox,
  TextArea,
  useAction,
  useHint,
} from "@/components/admin/testimonials/parts";
import { AdminButton, Alert, EmptyState, PageTitle, Panel, SelectField, TextField, useToast } from "@/components/admin/ui";
import { AdminApiError } from "@/lib/admin/api";
import type { MediaImage } from "@/lib/admin/media";
import { useAdminSession } from "@/lib/admin/session";
import {
  createTestimonial,
  editTestimonial,
  loadOverview,
  loadTestimonial,
  NOTE_MAX,
  previewTestimonial,
  REFERENCE_PATTERN,
  type PhotoRef,
  type PreviewResult,
  type TestimonialDetail,
  type TestimonialOverview,
} from "@/lib/admin/testimonials";

const MIN_PHOTO_SIDE = 400;

type Form = {
  personName: string;
  nameDisplay: string;
  displayLabel: string;
  personRole: string;
  classNumber: string;
  programme: string;
  text: string;
  subjectIsMinor: boolean;
  consentGivenBy: string;
  consentGiverName: string;
  consentDate: string;
  consentMethod: string;
  consentProofReference: string;
  consentScope: string;
  consentReviewDate: string;
};

type ChosenPhoto = PhotoRef & { name: string; width: number; height: number; showsPeople: boolean; kind: string };

const EMPTY: Form = {
  personName: "",
  nameDisplay: "",
  displayLabel: "",
  personRole: "",
  classNumber: "",
  programme: "",
  text: "",
  subjectIsMinor: false,
  consentGivenBy: "",
  consentGiverName: "",
  consentDate: "",
  consentMethod: "",
  consentProofReference: "",
  consentScope: "",
  consentReviewDate: "",
};

function formOf(d: TestimonialDetail): Form {
  return {
    personName: d.personName,
    nameDisplay: d.nameDisplay,
    displayLabel: d.displayLabel,
    personRole: d.personRole,
    classNumber: d.classNumber ? String(d.classNumber) : "",
    programme: d.programme?.key ?? "",
    text: d.text,
    subjectIsMinor: d.consent.subjectIsMinor,
    consentGivenBy: d.consent.givenBy,
    consentGiverName: d.consent.giverName ?? "",
    consentDate: d.consent.date ?? "",
    consentMethod: d.consent.method,
    consentProofReference: d.consent.proofReference ?? "",
    consentScope: d.consent.scope,
    consentReviewDate: d.consent.reviewDate ?? "",
  };
}

/** What the server receives: numbers, nulls and booleans where it expects them. */
function wire(form: Form): Record<string, unknown> {
  return {
    ...form,
    classNumber: form.classNumber ? Number(form.classNumber) : null,
    programme: form.programme || null,
    consentDate: form.consentDate || null,
    consentReviewDate: form.consentReviewDate || null,
  };
}

const photoUrl = (photo: PhotoRef | null) => (photo ? `/api/admin/media/${photo.id}/file/${photo.version}/squaresm/` : null);
const today = () => new Date().toISOString().slice(0, 10);

function Section({ title, description, children }: { title: string; description?: ReactNode; children: ReactNode }) {
  return (
    <Panel title={title} description={description}>
      <div className="flex flex-col gap-4">{children}</div>
    </Panel>
  );
}

/** Problems the screen can see before sending (Django checks again). */
function localProblems(form: Form, photo: ChosenPhoto | PhotoRef | null): Record<string, string> {
  const found: Record<string, string> = {};
  if (!form.personName.trim()) found.personName = "Enter the person's name.";
  if (!form.nameDisplay) found.nameDisplay = "Choose how the person asked to be named.";
  if (form.nameDisplay === "anonymous" && !form.displayLabel.trim())
    found.displayLabel = "Give the anonymous label the person chose.";
  if (!form.personRole) found.personRole = "Choose a role.";
  if (!form.text.trim()) found.text = "Enter the person's words.";
  if (form.subjectIsMinor && form.consentGivenBy === "self")
    found.consentGivenBy = "Under 18: consent must come from a parent or guardian.";
  if (form.subjectIsMinor && photo) found.photo = "No photographs of anyone under 18.";
  if (form.consentDate && form.consentDate > today()) found.consentDate = "The consent date cannot be in the future.";
  return found;
}

function photoProblem(image: MediaImage): string | null {
  if (image.kind !== "image") return "Choose a photo marked as an image (not a logo, banner or illustration).";
  if (!image.current.showsPeople)
    return "This picture is not marked as showing people, so no consent was confirmed for it. Upload the photo again with that confirmation.";
  if (Math.min(image.current.width, image.current.height) < MIN_PHOTO_SIDE)
    return `Testimonial photos must be at least ${MIN_PHOTO_SIDE} × ${MIN_PHOTO_SIDE} pixels; this one is ${image.current.width} × ${image.current.height}.`;
  return null;
}

function PhotoPicker({
  photo,
  minor,
  error,
  mayUpload,
  onChange,
}: {
  photo: ChosenPhoto | PhotoRef | null;
  minor: boolean;
  error?: string;
  mayUpload: boolean;
  onChange: (photo: ChosenPhoto | null) => void;
}) {
  const [open, setOpen] = useState(false);
  const [refusal, setRefusal] = useState<string | null>(null);
  const hint = useHint(minor ? "No photographs of anyone under 18 (decision T3)." : "");
  const name = photo && "name" in photo ? photo.name : "Chosen photo";
  return (
    <div className="flex flex-col gap-3">
      {photo ? (
        <div className="flex flex-wrap items-center gap-4">
          {/* Admin-only square crop of the chosen photo. */}
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={photoUrl(photo) ?? ""} alt={`Square crop of ${name}`} width={96} height={96} className="size-24 rounded-xl object-cover ring-1 ring-line" />
          <div className="text-sm text-navy">
            <p className="font-semibold">{name}</p>
            <p className="text-slate-text">A centred square crop is made; the original is kept unchanged.</p>
          </div>
        </div>
      ) : (
        <p className="text-sm text-slate-text">No photo. A photo is optional.</p>
      )}
      <div className="flex flex-wrap gap-2">
        <AdminButton tone="outline" disabled={minor} aria-describedby={hint.describedBy} onClick={() => setOpen(true)}>
          {photo ? "Choose another photo" : "Choose a photo"}
        </AdminButton>
        {photo && (
          <AdminButton tone="ghost" onClick={() => onChange(null)}>
            Remove the photo
          </AdminButton>
        )}
      </div>
      {hint.node}
      {(refusal || error) && <p className="text-sm font-medium text-red-800">{refusal ?? error}</p>}
      <p className="text-xs text-slate-text">
        Only an image marked as showing people (consent confirmed at upload), at least {MIN_PHOTO_SIDE} × {MIN_PHOTO_SIDE}{" "}
        pixels.
      </p>
      {open && (
        <MediaChooser
          title="Choose a testimonial photo"
          kind="image"
          chosen={photo?.id}
          mayUpload={mayUpload}
          ineligible={photoProblem}
          note={`Only images marked as showing people (consent confirmed at upload), at least ${MIN_PHOTO_SIDE} × ${MIN_PHOTO_SIDE} pixels. A centred square crop is shown; the original is never changed. Never a photo of anyone under 18.`}
          onChoose={(image) => {
            const problem = photoProblem(image);
            setRefusal(problem);
            if (!problem)
              onChange({
                id: image.id,
                version: image.current.number,
                name: image.name,
                width: image.current.width,
                height: image.current.height,
                showsPeople: image.current.showsPeople,
                kind: image.kind,
              });
            setOpen(false);
          }}
          onClose={() => setOpen(false)}
        />
      )}
    </div>
  );
}

function usePreview(form: Form, programmeName: string) {
  const fields = {
    personName: form.personName,
    nameDisplay: form.nameDisplay,
    displayLabel: form.displayLabel,
    personRole: form.personRole,
    classNumber: form.classNumber ? Number(form.classNumber) : null,
    text: form.text,
  };
  const want = JSON.stringify(fields);
  const [result, setResult] = useState<{ want: string; data: PreviewResult | null }>({ want: "", data: null });
  useEffect(() => {
    let alive = true;
    const timer = window.setTimeout(() => {
      previewTestimonial(JSON.parse(want))
        .then((data) => alive && setResult({ want, data }))
        .catch(() => alive && setResult((old) => ({ want, data: old.data })));
    }, 400);
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [want]);
  const data = result.data;
  const caption = data ? [data.preview.caption, programmeName].filter(Boolean).join(", ") : programmeName;
  return { data, caption, updating: result.want !== want };
}

function EditorForm({
  overview,
  detail,
  mayUpload,
}: {
  overview: TestimonialOverview;
  detail: TestimonialDetail | null;
  mayUpload: boolean;
}) {
  const router = useRouter();
  const toast = useToast();
  const [form, setForm] = useState<Form>(detail ? formOf(detail) : EMPTY);
  const [photo, setPhoto] = useState<ChosenPhoto | PhotoRef | null>(detail?.photo ?? null);
  const [approved, setApproved] = useState(false);
  const [wordingNote, setWordingNote] = useState("");
  const [touched, setTouched] = useState(false);
  const set = <K extends keyof Form>(name: K, value: Form[K]) => setForm((old) => ({ ...old, [name]: value }));
  const programmeName = overview.programmes.find((p) => p.key === form.programme)?.name ?? "";
  const preview = usePreview(form, programmeName);
  const action = useAction<TestimonialDetail>((saved, message) => {
    toast(message);
    router.push(`/admin/testimonials/${saved.reference}`);
  });

  const textChanged = detail ? form.text !== detail.text : false;
  const needsWordingApproval = Boolean(detail?.wordingLocked && textChanged);
  const local = localProblems(form, photo);
  if (needsWordingApproval) {
    if (!approved) local.personApprovedWording = "Confirm that the person approved this change to their wording.";
    if (!wordingNote.trim()) local.wordingNote = "Say what was corrected and why.";
  }
  const errors = { ...(touched ? local : {}), ...(action.problem?.fields ?? {}) };
  const textMax = overview.limits.textMax;

  const body = (): Record<string, unknown> => {
    const all = { ...wire(form), photo: photo ? { id: photo.id, version: photo.version } : null };
    if (!detail) {
      // A new one: leave out what is empty, so nothing is recorded by accident.
      return Object.fromEntries(
        Object.entries(all as Record<string, unknown>).filter(([, v]) => v !== "" && v !== null && v !== false),
      );
    }
    const before: Record<string, unknown> = {
      ...wire(formOf(detail)),
      photo: detail.photo ? { id: detail.photo.id, version: detail.photo.version } : null,
    };
    const changed = Object.fromEntries(
      Object.entries(all).filter(([k, v]) => JSON.stringify(v) !== JSON.stringify(before[k])),
    );
    if (needsWordingApproval) Object.assign(changed, { personApprovedWording: approved, wordingNote });
    return { ...changed, lockVersion: detail.lockVersion };
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setTouched(true);
    if (Object.keys(local).length) return;
    if (detail) action.run(() => editTestimonial(detail.reference, body()), "Saved. The testimonial was changed.");
    else action.run(() => createTestimonial(body()), "Saved as a draft.");
  };

  const choices = overview.choices;
  const pick = (list: { value: string; label: string }[], placeholder: string) => [{ value: "", label: placeholder }, ...list];

  return (
    <form onSubmit={submit} noValidate className="flex flex-col gap-6">
      {touched && Object.keys(local).length > 0 && (
        <Alert tone="error" title="Please check the highlighted fields">
          {Object.keys(local).length} {Object.keys(local).length === 1 ? "field needs" : "fields need"} attention.
        </Alert>
      )}
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="flex flex-col gap-6">
          <Section title="Who it is from" description="Use the name and the way of naming that the person chose.">
            <TextField label="Person's name" value={form.personName} onChange={(v) => set("personName", v)} error={errors.personName} maxLength={120} autoComplete="off" />
            <SelectField
              label="Name shown as (the person's choice)"
              value={form.nameDisplay}
              onChange={(v) => set("nameDisplay", v)}
              options={pick(choices.nameDisplay, "Choose…")}
              error={errors.nameDisplay}
            />
            {form.nameDisplay === "anonymous" && (
              <TextField
                label="Anonymous label"
                help="For example the description the person agreed to. No marks or ranks."
                value={form.displayLabel}
                onChange={(v) => set("displayLabel", v)}
                error={errors.displayLabel}
                maxLength={80}
              />
            )}
            <div className="grid gap-4 sm:grid-cols-3">
              <SelectField label="Role" value={form.personRole} onChange={(v) => set("personRole", v)} options={pick(choices.personRole, "Choose…")} error={errors.personRole} />
              <SelectField
                label="Class (optional)"
                value={form.classNumber}
                onChange={(v) => set("classNumber", v)}
                options={[{ value: "", label: "No class" }, ...[6, 7, 8, 9, 10, 11, 12].map((n) => ({ value: String(n), label: `Class ${n}` }))]}
                error={errors.classNumber}
              />
              <SelectField
                label="Programme (optional)"
                value={form.programme}
                onChange={(v) => set("programme", v)}
                options={[{ value: "", label: "No programme" }, ...overview.programmes.map((p) => ({ value: p.key, label: p.name }))]}
                error={errors.programme}
              />
            </div>
          </Section>

          <Section
            title="The person's words"
            description={
              detail?.wordingLocked
                ? "This was sent for review, so the wording is the person's verbatim text. A change needs their approval and a note."
                : "Type the words exactly as the person gave them. You can fix typing mistakes until it is sent for review."
            }
          >
            <TextArea label="Wording" value={form.text} onChange={(v) => set("text", v)} maxLength={textMax} rows={6} error={errors.text} />
            <ClaimsWarning claims={preview.data?.claims ?? []} />
            {needsWordingApproval && (
              <div className="flex flex-col gap-3 rounded-xl border border-line bg-mist p-4">
                {detail?.originalText && (
                  <p className="text-sm text-slate-text">
                    <span className="font-semibold text-navy">Original wording: </span>
                    {detail.originalText}
                  </p>
                )}
                <Checkbox
                  label="The person approved this change to their wording"
                  checked={approved}
                  onChange={setApproved}
                  error={errors.personApprovedWording}
                />
                <TextArea
                  label="What was corrected and why"
                  value={wordingNote}
                  onChange={setWordingNote}
                  maxLength={NOTE_MAX}
                  rows={2}
                  error={errors.wordingNote}
                  help="Kept in the testimonial's history."
                />
              </div>
            )}
          </Section>

          <Section title="Photo (optional)">
            <PhotoPicker photo={photo} minor={form.subjectIsMinor} error={errors.photo} mayUpload={mayUpload} onChange={setPhoto} />
          </Section>

          <Section
            title="Consent"
            description="All five details are needed before it can be published: who gave consent and their name, the date, the method, where the proof is kept, and the scope."
          >
            <Checkbox
              label="The person is under 18"
              checked={form.subjectIsMinor}
              onChange={(v) => set("subjectIsMinor", v)}
              help="Then consent must come from a parent or guardian, and no photo can be used."
              error={errors.subjectIsMinor}
            />
            {form.subjectIsMinor && (
              <p className="rounded-xl border border-gold/60 bg-gold/[0.08] px-4 py-3 text-sm font-semibold text-[#7a5c1e]">
                Under 18: parent or guardian consent required. No photograph.
              </p>
            )}
            <div className="grid gap-4 sm:grid-cols-2">
              <SelectField
                label="Consent given by"
                value={form.consentGivenBy}
                onChange={(v) => set("consentGivenBy", v)}
                options={pick(
                  choices.consentGivenBy.filter((c) => !(form.subjectIsMinor && c.value === "self")),
                  "Not recorded yet",
                )}
                error={errors.consentGivenBy}
              />
              <TextField
                label="Name of the person who gave consent"
                value={form.consentGiverName}
                onChange={(v) => set("consentGiverName", v)}
                error={errors.consentGiverName}
                maxLength={120}
                autoComplete="off"
              />
              <TextField label="Consent date" type="date" max={today()} value={form.consentDate} onChange={(v) => set("consentDate", v)} error={errors.consentDate} />
              <SelectField
                label="Consent method"
                value={form.consentMethod}
                onChange={(v) => set("consentMethod", v)}
                options={pick(choices.consentMethod, "Not recorded yet")}
                error={errors.consentMethod}
              />
            </div>
            <TextField
              label="Where the proof is kept"
              help="A reference to where the signed form or email is kept, not the proof itself."
              value={form.consentProofReference}
              onChange={(v) => set("consentProofReference", v)}
              error={errors.consentProofReference}
              maxLength={200}
            />
            <TextField
              label="Consent scope"
              help="What the person agreed to, in the words recorded with their consent."
              value={form.consentScope}
              onChange={(v) => set("consentScope", v)}
              error={errors.consentScope}
              maxLength={300}
            />
            <TextField
              label="Consent review date (optional)"
              type="date"
              help={`A reminder only, shown ${overview.limits.reviewReminderDays} days ahead. Nothing expires or is unpublished automatically.`}
              value={form.consentReviewDate}
              onChange={(v) => set("consentReviewDate", v)}
              error={errors.consentReviewDate}
            />
          </Section>
        </div>

        <aside aria-labelledby="live-preview" className="flex flex-col gap-3 xl:sticky xl:top-6 xl:self-start">
          <h2 id="live-preview" className="text-base font-bold text-navy">
            Live preview
          </h2>
          <PreviewCard
            displayName={preview.data?.preview.displayName ?? ""}
            caption={preview.caption}
            text={form.text.trim()}
            photoUrl={form.subjectIsMinor ? null : photoUrl(photo)}
          />
          <p className="text-xs text-slate-text" aria-live="polite">
            {preview.updating ? "Updating the preview…" : `${form.text.length} of ${textMax} characters.`}
          </p>
        </aside>
      </div>

      <ProblemBox problem={action.problem} />
      <div className="flex flex-wrap gap-2">
        <AdminButton type="submit" busy={action.busy}>
          {detail ? "Save changes" : "Save as draft"}
        </AdminButton>
        <Link href={detail ? `/admin/testimonials/${detail.reference}` : "/admin/testimonials"} className={linkButton}>
          Cancel
        </Link>
      </div>
    </form>
  );
}

export function TestimonialEditor({ reference }: { reference?: string }) {
  const { session } = useAdminSession();
  const user = session.state === "authenticated" ? session.user : null;
  const mayEdit = Boolean(user?.permissions.editTestimonials);
  const mayUpload = Boolean(user?.permissions.manageMedia);
  const valid = reference === undefined || REFERENCE_PATTERN.test(reference);
  const [overview, setOverview] = useState<TestimonialOverview | null>(null);
  const [detail, setDetail] = useState<TestimonialDetail | null>(null);
  const [loadCount, setLoadCount] = useState(0);
  const [error, setError] = useState<{ message: string; status: number } | null>(
    valid ? null : { message: "", status: 404 },
  );

  useEffect(() => {
    if (!valid || !mayEdit) return;
    let alive = true;
    Promise.all([loadOverview(), reference ? loadTestimonial(reference) : Promise.resolve(null)])
      .then(([o, d]) => {
        if (!alive) return;
        setOverview(o);
        setDetail(d);
        setLoadCount((n) => n + 1);
      })
      .catch(
        (err) =>
          alive &&
          setError({ message: describeError(err, "this testimonial"), status: err instanceof AdminApiError ? err.status : 0 }),
      );
    return () => {
      alive = false;
    };
  }, [reference, valid, mayEdit]);

  const title = reference ? `Change ${reference}` : "New testimonial";
  const back = (
    <Link href={reference && valid ? `/admin/testimonials/${reference}` : "/admin/testimonials"} className={linkButton}>
      Back
    </Link>
  );
  if (!mayEdit)
    return (
      <>
        <PageTitle title={title} />
        <Alert tone="error">Your role cannot prepare or change testimonials. Ask a Super Admin if you need access.</Alert>
        <div>{back}</div>
      </>
    );
  if (error?.status === 404)
    return (
      <>
        <PageTitle title="Testimonial not found" />
        <EmptyState title="There is no testimonial with this reference">{back}</EmptyState>
      </>
    );
  if (error)
    return (
      <>
        <PageTitle title={title} />
        <Alert tone="error">{error.message}</Alert>
        <div>{back}</div>
      </>
    );
  if (!overview || (reference && !detail)) return <Pending error={null} label="Loading…" />;
  if (detail && !detail.workflow.canEdit)
    return (
      <>
        <PageTitle title={title} />
        <Alert tone="info">
          {detail.status === "in_review"
            ? "This testimonial is in review. Return it to draft before changing it."
            : detail.status === "published"
              ? "This testimonial is published. Unpublish it before changing it."
              : "This testimonial is archived. Restore it from the archive before changing it."}
        </Alert>
        <div>{back}</div>
      </>
    );
  return (
    <>
      <PageTitle
        title={title}
        description="Only with the person's consent, in their own words. No marks, ranks or achievement claims."
      />
      {/* A fresh form on every load: Next keeps a visited screen's state, and nothing typed should linger. */}
      <EditorForm key={`${loadCount}-${detail?.lockVersion ?? "new"}`} overview={overview} detail={detail} mayUpload={mayUpload} />
    </>
  );
}
