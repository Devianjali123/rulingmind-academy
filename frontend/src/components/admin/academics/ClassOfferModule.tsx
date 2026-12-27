"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { linkButton, Pending, StatusBadges } from "@/components/admin/cms";
import { AdminButton, Alert, ConfirmDialog, EmptyState, PageTitle, Panel, useToast } from "@/components/admin/ui";
import {
  CLASS_FIELDS,
  describeOffer,
  describeRecord,
  inWords,
  useAcademics,
  type AcademicRow,
  type Offer,
} from "@/lib/admin/academics";
import { adminApi, AdminApiError } from "@/lib/admin/api";
import { useAdminData, type PageRow } from "@/lib/admin/cms";

import { BoardPages } from "./BoardPages";
import { ClassSetup } from "./ClassSetup";
import { HistoryNotReady, HistoryPanel } from "./History";
import { Back, RecordForm, useMay } from "./parts";

/** Entered for this class, and not with the decision "Not offered". */
function offered(offer: Offer, subjectId: number) {
  const entry = offer.subjects.find((item) => item.subjectId === subjectId);
  if (entry) return entry.status !== "not_offered";
  return offer.cells.some((cell) => cell.subjectId === subjectId && cell.status !== "not_offered");
}

type SubjectPage = PageRow & { classLevelId: number | null; subjectId: number | null };

/** One class: its name, what it offers and its subject pages. The same screen for all seven. */
export function ClassOfferModule({ number }: { number: number }) {
  const may = useMay();
  const { data, error, historyReady, reload } = useAcademics(["class-levels", "programmes", "boards", "subjects"]);
  const level = data?.["class-levels"]?.find((row) => row.number === number);
  if (!may.view) return <Alert tone="error">You do not have access to academic records.</Alert>;
  return (
    <>
      <Back href="/admin/academics">Academic records</Back>
      {!data ? (
        <Pending error={error} label="Loading the class…" />
      ) : !level ? (
        <EmptyState title="This class is not set up yet" />
      ) : (
        <>
          <PageTitle title={level.label} description="Changing this class never changes another class." />
          {!historyReady && may.manage && <HistoryNotReady />}
          <ClassDetails level={level} data={data} mayEdit={may.manage && historyReady} onSaved={reload} />
          <OfferSection level={level} boards={data.boards ?? []} subjects={data.subjects ?? []} mayEdit={may.manage && historyReady} />
        </>
      )}
    </>
  );
}

function ClassDetails({
  level,
  data,
  mayEdit,
  onSaved,
}: {
  level: AcademicRow;
  data: NonNullable<ReturnType<typeof useAcademics>["data"]>;
  mayEdit: boolean;
  onSaved: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const [past, setPast] = useState(false);
  const toast = useToast();
  if (past)
    return (
      <HistoryPanel
        title={`History of ${level.label}: name and programme`}
        url={`academics/class-levels/${level.id}`}
        describe={describeRecord(CLASS_FIELDS)}
        mayRestore={mayEdit}
        onRestored={onSaved}
        onClose={() => setPast(false)}
      />
    );
  return (
    <Panel
      title="Name and programme"
      actions={
        !editing && (
          <>
            <AdminButton tone="outline" onClick={() => setPast(true)}>
              History<span className="sr-only"> of name and programme</span>
            </AdminButton>
            {mayEdit && (
              <AdminButton tone="outline" onClick={() => setEditing(true)}>
                Edit
              </AdminButton>
            )}
          </>
        )
      }
    >
      {editing ? (
        <RecordForm
          key={level.updatedAt}
          fields={CLASS_FIELDS}
          row={level}
          data={data}
          address={`/admin/academics/classes/${level.number}`}
          saveLabel="Save changes"
          onSave={async (body) => {
            await adminApi(`academics/class-levels/${level.id}`, { method: "PATCH", body });
            toast("The class was saved.");
            setEditing(false);
            onSaved();
          }}
          onCancel={() => setEditing(false)}
          onLatest={() => {
            setEditing(false);
            onSaved();
          }}
        />
      ) : (
        <p className="text-sm text-slate-text">
          {level.label}, {inWords(CLASS_FIELDS[1], level, data) || "no programme chosen"}
        </p>
      )}
    </Panel>
  );
}

function OfferSection({
  level,
  boards,
  subjects,
  mayEdit,
}: {
  level: AcademicRow;
  boards: AcademicRow[];
  subjects: AcademicRow[];
  mayEdit: boolean;
}) {
  const [past, setPast] = useState(false);
  const { data, error, reload } = useAdminData<Offer>(`academics/class-levels/${level.id}/offer`);
  const pages = useAdminData<{ results: SubjectPage[] }>("cms/subject-pages");
  const [saved, setSaved] = useState<Offer | null>(null);
  const offer = saved ?? data;
  if (!offer) return <Pending error={error} label="Loading what this class offers…" />;
  const latest = () => {
    setSaved(null);
    reload();
  };
  return (
    <>
      {past && (
        <HistoryPanel
          key={`history-${offer.version}`}
          title={`History of what ${level.label} offers`}
          url={`academics/offers/${level.id}`}
          describe={describeOffer}
          mayRestore={mayEdit}
          onRestored={latest}
          onClose={() => setPast(false)}
        />
      )}
      <ClassSetup
        key={offer.version}
        level={level}
        mayEdit={mayEdit}
        onHistory={past ? null : () => setPast(true)}
        offer={offer}
        boards={boards}
        subjects={subjects}
        onSaved={setSaved}
        onLatest={latest}
      />
      {pages.data ? (
        <>
          <SubjectPages level={level} offer={offer} subjects={subjects} pages={pages.data.results} />
          <BoardPages level={level} offer={offer} boards={boards} />
        </>
      ) : (
        <Pending error={pages.error} label="Loading subject pages…" />
      )}
    </>
  );
}

/** Every subject of every class has its own page, with its own content. */
function SubjectPages({ level, offer, subjects, pages }: { level: AcademicRow; offer: Offer; subjects: AcademicRow[]; pages: SubjectPage[] }) {
  const may = useMay();
  const router = useRouter();
  const toast = useToast();
  const [creating, setCreating] = useState<AcademicRow | null>(null);
  const [busy, setBusy] = useState(false);
  const own = pages.filter((page) => page.classLevelId === level.id);
  const listed = subjects.filter(
    (subject) => offered(offer, subject.id) || own.some((page) => page.subjectId === subject.id),
  );
  const create = async () => {
    if (!creating) return;
    setBusy(true);
    try {
      const page = await adminApi<{ id: number; title: string }>("cms/subject-pages", {
        method: "POST",
        body: { classLevelId: level.id, subjectId: creating.id },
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
    <Panel title="Subject pages" description={`Each subject of ${level.label} can have its own page. No content is shared with another class.`}>
      {!listed.length ? (
        <EmptyState title="Not entered yet">Save at least one subject for this class first.</EmptyState>
      ) : (
        <ul className="-my-5 divide-y divide-line">
          {listed.map((subject) => {
            const page = own.find((item) => item.subjectId === subject.id);
            return (
              <li key={subject.id} className="flex flex-wrap items-center justify-between gap-3 py-4">
                <div className="min-w-0">
                  <p className="font-semibold break-words text-navy">{subject.label}</p>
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
                  subject.isActive && (
                    <AdminButton tone="outline" onClick={() => setCreating(subject)}>
                      Create page<span className="sr-only"> for {subject.label}</span>
                    </AdminButton>
                  )
                )}
              </li>
            );
          })}
        </ul>
      )}
      <ConfirmDialog
        open={creating !== null}
        title={`Create a page for ${level.label} ${creating?.label ?? ""}?`}
        confirmLabel="Create empty page"
        tone="primary"
        busy={busy}
        onConfirm={() => void create()}
        onCancel={() => setCreating(null)}
      >
        The page starts as an empty draft. No text or syllabus is copied from another class or subject. Nothing is published.
      </ConfirmDialog>
    </Panel>
  );
}
