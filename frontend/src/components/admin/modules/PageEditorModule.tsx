"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import { linkButton, Pending, PreviewLink, StatusBadges } from "@/components/admin/cms";
import { BoardPageWarning } from "@/components/admin/academics/BoardPages";
import { AcademicUpdate } from "@/components/admin/editor/AcademicUpdate";
import { EditorContext, fieldId, problemsWithin, type DeleteRequest } from "@/components/admin/editor/context";
import { MergePanel, RecoveryPanel } from "@/components/admin/editor/EditorNotices";
import { AddSection, AreaPartEditor, PageTextEditor, PartMenu, SectionEditor, type Part } from "@/components/admin/editor/SectionEditor";
import { useUnsavedGuard } from "@/components/admin/editor/useUnsavedGuard";
import { AdminButton, Alert, ConfirmDialog, EmptyState, PageTitle, useToast } from "@/components/admin/ui";
import { adminApi, AdminApiError, formatDateTime } from "@/lib/admin/api";
import { KIND_LABEL, sortPages, type PageRow } from "@/lib/admin/cms";
import {
  applyEdit,
  carryOver,
  changesBetween,
  checkDocument,
  clearRecovery,
  describePath,
  partOf,
  readRecovery,
  sectionName,
  setAt,
  writeRecovery,
  type EditablePage,
  type Library,
  type Merge,
  type PageDocument,
  type Problems,
  type Recovery,
} from "@/lib/admin/editor";
import { remember } from "@/lib/admin/media";
import { useAdminSession } from "@/lib/admin/session";
import { cn } from "@/lib/cn";

type Loaded = { page: EditablePage; library: Library; pages: PageRow[]; recovery: Recovery | null };

/** What is being edited: a page, or a site-wide area in the form of a page (lib/admin/site). */
export type EditorTarget = {
  noun: "page" | "area";
  /** Name of the temporary copy in this browser. */
  copyId: number | string;
  recordUrl: string;
  description: string;
  preview: ReactNode;
  /** `synced`: the draft was updated from the academic records (pages only). */
  save: (lockVersion: number, document: PageDocument, synced: boolean) => Promise<{ saved: boolean; page: EditablePage }>;
  latest: () => Promise<EditablePage>;
  /** Both must stay the same function between redraws. */
  apply: (document: PageDocument, path: string, value: unknown) => PageDocument;
  /** Last step after combining versions. */
  settle: (merged: PageDocument, versions: PageDocument[]) => PageDocument;
};

/** Finds work that was never saved, if it still differs from what it started from. */
export function usefulRecovery(userId: number, copyId: number | string) {
  const copy = readRecovery(userId, copyId);
  return copy && changesBetween(copy.base, copy.document).length > 0 ? copy : null;
}

const pageTarget = (page: EditablePage): EditorTarget => ({
  noun: "page",
  copyId: page.id,
  recordUrl: `/admin/pages/${page.id}`,
  description: `${KIND_LABEL[page.kind]} at ${page.path}`,
  preview: <PreviewLink page={page} />,
  save: (lockVersion, content, synced) =>
    adminApi(`cms/pages/${page.id}/draft`, { method: "PUT", body: { lockVersion, content, ...(synced && { fromAcademicRecords: true }) } }),
  latest: () => adminApi(`cms/pages/${page.id}`),
  apply: applyEdit,
  settle: (merged) => merged,
});

/** Loads one page for editing. Every visit starts from the newest saved draft. */
export function PageEditorModule({ id }: { id: string }) {
  const { session } = useAdminSession();
  const user = session.state === "authenticated" ? session.user : null;
  const userId = user?.id;
  const mayEdit = user?.permissions.editContent ?? false;
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!mayEdit || userId === undefined) return;
    let alive = true;
    Promise.all([
      adminApi<EditablePage>(`cms/pages/${/^\d{1,9}$/.test(id) ? id : 0}`),
      adminApi<Library>("cms/section-types"),
      adminApi<{ results: PageRow[] }>("cms/pages"),
    ])
      .then(([page, library, pages]) => {
        if (!alive) return;
        remember(page.images);
        setLoaded({ page, library, pages: sortPages(pages.results), recovery: usefulRecovery(userId, page.id) });
      })
      .catch((problem) => {
        if (alive) setError(problem instanceof AdminApiError ? problem.message : "Please try again.");
      });
    return () => {
      // Next.js may keep this screen in memory; a later visit must load again.
      alive = false;
      setLoaded(null);
      setError(null);
    };
  }, [id, mayEdit, userId]);

  if (!user) return null;
  if (!mayEdit) {
    return (
      <EmptyState title="Your role can view pages but not edit them">
        <Link href={`/admin/pages/${id}`} className="font-semibold text-blue-bright hover:underline">
          Open the page record
        </Link>
      </EmptyState>
    );
  }
  if (!loaded) return <Pending error={error && `This page could not be opened. ${error}`} label="Loading editor…" />;
  return <Editor {...loaded} target={pageTarget(loaded.page)} userId={user.id} mayApprove={user.permissions.approveWording} />;
}

/** How the last save ended, until the next change. */
type Result = { kind: "saved" | "same"; at: string } | { kind: "failed" } | null;

/** Section ids cannot clash with "seo" and "breadcrumbs". */
const idKey = (sectionId: string) => `section:${sectionId}`;

type Gate =
  | { kind: "recovery"; copy: Recovery }
  | { kind: "merge"; merge: Merge; mine: PageDocument; latest: EditablePage }
  | null;

export function Editor({
  page: first,
  library,
  pages,
  recovery,
  target: given,
  userId,
  mayApprove,
}: Loaded & { target: EditorTarget; userId: number; mayApprove: boolean }) {
  const [page, setPage] = useState(first);
  const [target] = useState(given);
  const { session } = useAdminSession();
  /** Could publish this now: editing it would make them an author (two-person rule). */
  const reviewer =
    session.state === "authenticated" && session.user.permissions.publishContent && page.approval?.ownChanges === false;
  const { noun, copyId, recordUrl, apply, settle } = target;
  const [document, setDocument] = useState(first.content);
  const [gate, setGate] = useState<Gate>(recovery && { kind: "recovery", copy: recovery });
  // "seo", "breadcrumbs" or the id of a section: a section stays open while it moves.
  const [part, setPart] = useState(first.content.sections.length ? idKey(first.content.sections[0].id) : "seo");
  const [adding, setAdding] = useState(false);
  const [problems, setProblems] = useState<Problems>({});
  const [failure, setFailure] = useState<string | null>(null);
  const [result, setResult] = useState<Result>(null);
  const [notice, setNotice] = useState("");
  const [deleting, setDeleting] = useState<DeleteRequest | null>(null);
  const [undo, setUndo] = useState<{ name: string; before: PageDocument; part: string; label?: string } | null>(null);
  /** The unsaved draft contains an update from the academic records. */
  const [synced, setSynced] = useState(false);
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const [focus, setFocus] = useState<{ path: string } | null>(null);
  const [copyKept, setCopyKept] = useState(true);
  const summary = useRef<HTMLDivElement>(null);

  const base = page.content;
  const changes = useMemo(() => changesBetween(base, document), [base, document]);
  const dirty = changes.length > 0;
  const guard = useUnsavedGuard(dirty || gate?.kind === "merge", recordUrl);

  /* --- temporary copy in this browser --- */
  const pending = useRef<(() => void) | null>(null);
  useEffect(() => {
    if (gate) return; // The stored copy is still needed.
    if (!dirty) {
      pending.current = null;
      clearRecovery(userId, copyId);
      return;
    }
    const write = () => {
      pending.current = null;
      setCopyKept(writeRecovery(userId, copyId, { lockVersion: page.lockVersion, base, document }));
    };
    pending.current = write;
    const timer = window.setTimeout(write, 500);
    return () => window.clearTimeout(timer);
  }, [gate, dirty, base, document, copyId, page.lockVersion, userId]);
  useEffect(() => {
    const flush = () => pending.current?.();
    window.addEventListener("pagehide", flush);
    return () => {
      window.removeEventListener("pagehide", flush);
      flush();
    };
  }, []);
  const forget = () => {
    pending.current = null;
    clearRecovery(userId, copyId);
  };

  /* --- editing and saving --- */
  const edit = useCallback((path: string, value: unknown) => {
    setDocument((current) => apply(current, path, value));
    setResult(null);
    setNotice("");
    setUndo(null);
    setProblems((current) => {
      const solved = problemsWithin(current, path);
      return solved.length ? Object.fromEntries(Object.entries(current).filter(([key]) => !solved.includes(key))) : current;
    });
  }, [apply]);
  const context = useMemo(
    () => ({ library, pages, problems, edit, say: setNotice, confirmDelete: setDeleting }),
    [library, pages, problems, edit],
  );

  /** Show the part of the page that a location belongs to. */
  const openPart = (path: string) => {
    const index = path.match(/^sections\[(\d+)\]/)?.[1];
    if (index) setPart(idKey(document.sections[Number(index)].id));
    else if (partOf(path) === "seo" || partOf(path) === "breadcrumbs") setPart(partOf(path));
    setAdding(false);
  };
  const report = (found: Problems, message: string | null) => {
    setProblems(found);
    setFailure(message);
    const [firstPath] = Object.keys(found);
    if (firstPath) openPart(firstPath);
    setResult({ kind: "failed" });
    toast("The draft was not saved. See the message at the top.", "error");
    window.requestAnimationFrame(() => summary.current?.focus());
  };
  const startFrom = (latest: EditablePage, next: PageDocument) => {
    setPage(latest);
    setDocument(next);
    setProblems({});
    setFailure(null);
    setGate(null);
    setUndo(null);
    setNotice("");
  };
  const save = async () => {
    const found = checkDocument(library, document);
    if (Object.keys(found).length) return report(found, null);
    setBusy(true);
    setFailure(null);
    setProblems({});
    try {
      const answer = await target.save(page.lockVersion, document, synced);
      // Success is reported only when the server sent back the draft it now holds.
      const stored = answer?.page?.content;
      if (!stored || answer.page.lockVersion < page.lockVersion + Number(answer.saved)) {
        throw new AdminApiError(0, { message: "The server did not confirm the save. Reload the page to see what was stored." });
      }
      setPage(answer.page);
      setSynced(false);
      // Anything typed while saving is kept as a new unsaved change.
      setDocument((current) => (current === document ? stored : settle(carryOver(document, current, stored).document, [current, stored])));
      setProblems({});
      setUndo(null);
      setNotice("");
      setResult({ kind: answer.saved ? "saved" : "same", at: new Date().toISOString() });
      toast(answer.saved ? `Draft of ${answer.page.title} saved. Nothing was published.` : "The saved draft already has this content.");
    } catch (problem) {
      const error = problem instanceof AdminApiError ? problem : null;
      if (error?.code === "edit_conflict") await compare();
      else if (error?.errors.length) report(Object.fromEntries(error.errors.map((item) => [item.path, item.message])), null);
      else report({}, `${error?.message ?? "Something went wrong."} Your changes are still here.`);
    }
    setBusy(false);
  };
  /** Someone else saved first: fetch their version and put the two side by side. */
  const compare = async () => {
    try {
      const latest = await target.latest();
      setGate({ kind: "merge", merge: carryOver(base, document, latest.content), mine: document, latest });
    } catch {
      report({}, `Someone else changed this ${noun}, and their version could not be loaded. Your changes are still here. Try again.`);
    }
  };
  const restore = (copy: Recovery) => {
    const merge = carryOver(copy.base, copy.document, page.content);
    if (merge.overlaps.length || merge.lost.length) setGate({ kind: "merge", merge, mine: copy.document, latest: page });
    else startFrom(page, settle(merge.document, [copy.document, page.content]));
  };

  // Move to a field named in the list of problems, once its section is on screen.
  useEffect(() => {
    const control = focus && window.document.getElementById(fieldId(focus.path));
    control?.focus();
    control?.scrollIntoView({ block: "center" });
  }, [focus]);

  const heading = (
    <PageTitle
      title={`Edit ${page.title}`}
      description={target.description}
      actions={
        <>
          <Link href={recordUrl} className={linkButton}>
            {noun === "page" ? "Page record" : "Status and history"}
          </Link>
          {target.preview}
        </>
      }
    />
  );
  const dialogs = (
    <>
      <ConfirmDialog
        open={deleting !== null}
        title={`Delete this ${deleting?.what ?? "item"}?`}
        confirmLabel="Delete"
        cancelLabel="Keep it"
        tone="danger"
        onConfirm={() => {
          if (!deleting) return;
          deleting.run();
          setNotice(`“${deleting.name}” was deleted from this draft.`);
          setUndo({ name: deleting.name, before: document, part });
          setDeleting(null);
        }}
        onCancel={() => setDeleting(null)}
      >
        <p>“{deleting?.name}” and everything in it will be removed from this draft. The public website does not change.</p>
        {deleting?.detail && <p className="mt-2 font-semibold text-red-800">{deleting.detail}</p>}
        <p className="mt-2">
          You can undo this right after deleting. After saving, the earlier version stays in Version history. To keep the content
          but not show it, use Hide instead.
        </p>
      </ConfirmDialog>
      <ConfirmDialog
        open={guard.asking}
        title="Leave without saving?"
        confirmLabel="Discard changes and leave"
        cancelLabel="Keep editing"
        tone="danger"
        onConfirm={() => {
          forget();
          guard.leave();
        }}
        onCancel={guard.stay}
      >
        Your changes to {page.title} have not been saved. If you leave now, they are discarded.
      </ConfirmDialog>
    </>
  );

  if (gate) {
    return (
      <>
        {heading}
        {gate.kind === "recovery" ? (
          <RecoveryPanel
            library={library}
            copy={gate.copy}
            noun={noun}
            newer={gate.copy.lockVersion !== page.lockVersion}
            onRestore={() => restore(gate.copy)}
            onDiscard={() => {
              forget();
              setGate(null);
            }}
          />
        ) : (
          <MergePanel
            library={library}
            merge={gate.merge}
            noun={noun}
            mine={gate.mine}
            latest={gate.latest}
            onContinue={(next) => startFrom(gate.latest, settle(next, [gate.mine, gate.latest.content]))}
            onDiscard={() => {
              forget();
              startFrom(gate.latest, gate.latest.content);
            }}
          />
        )}
        {dialogs}
      </>
    );
  }

  // Sections first, in page order; breadcrumbs and search text after them.
  const places = [
    ...document.sections.map((section, n) => ({
      key: idKey(section.id),
      path: `sections[${n}]`,
      hidden: !section.visible,
      ...sectionName(library, section),
      ...(noun === "area" && { label: library.sectionTypes[n].description }),
    })),
    ...(noun === "page"
      ? [
          { key: "breadcrumbs", path: "breadcrumbs", title: library.breadcrumbs.label, label: "Path above the page title" },
          { key: "seo", path: "seo", title: library.seo.label, label: "Title and description for search engines" },
        ]
      : []),
  ];
  const parts: Part[] = places.map((item) => ({
    ...item,
    changed: changes.some((change) => partOf(change.path) === item.path),
    problems: problemsWithin(problems, item.path).length,
  }));
  const position = document.sections.findIndex((section) => idKey(section.id) === part);
  const section = document.sections[position];
  const changed = parts.find((item) => item.key === part)?.changed ?? false;
  const undoPart = (value: unknown) => {
    setDocument((current) => setAt(current, section ? `sections[${position}]` : part, value));
    setProblems({});
    setResult(null);
    setUndo(null);
    setNotice("Your changes to this part were undone.");
  };
  const problemList = Object.entries(problems);
  const blocked = problemList.length === 1 ? "this field" : `these ${problemList.length} fields`;

  return (
    <EditorContext.Provider value={context}>
      {heading}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-slate-text">
        <StatusBadges page={page} />
        {noun === "page" && page.kind === "class" && <span>Only this class changes. Every other class has its own separate page.</span>}
        {noun === "page" && typeof page.classLevel === "number" && ["class", "board", "subject"].includes(page.kind) && (
          <AcademicUpdate
            pageId={page.id}
            document={document}
            onApply={(next) => {
              setUndo({ name: "The lists from before the update", before: document, part, label: "Undo update" });
              setDocument(next);
              setSynced(true);
              setResult(null);
              setNotice("The lists were updated from the academic records. Not saved yet.");
            }}
          />
        )}
      </div>
      {noun === "page" && page.kind === "board" && typeof page.classLevel === "number" && <BoardPageWarning pageId={page.id} />}
      {page.reviewState === "in_review" && (
        <Alert tone="info" title={reviewer ? "You are a reviewer of this" : undefined}>
          This {noun} is waiting for review. Saving a change to its content takes it out of review.
          {reviewer &&
            " If you change its content, you become one of its authors, and another Publisher or Super Admin must approve it. To ask for changes instead, use “Request changes” on the review screen. Approving wording does not count as a change."}
        </Alert>
      )}
      {page.reviewState === "changes_requested" && page.review.comment && (
        <Alert tone="info" title="Changes requested">
          {page.review.comment}
        </Alert>
      )}
      <div ref={summary} tabIndex={-1} className="outline-none empty:hidden">
        {problemList.length > 0 && (
          <Alert tone="error" title={`The draft was not saved. Please correct ${blocked}:`}>
            <ul className="list-disc pl-5">
              {problemList.map(([path, message]) => (
                <li key={path}>
                  <button
                    type="button"
                    onClick={() => {
                      openPart(path);
                      setFocus({ path });
                    }}
                    className="text-left underline underline-offset-2 hover:no-underline"
                  >
                    {describePath(library, document, path)}
                  </button>
                  : {message}
                </li>
              ))}
            </ul>
          </Alert>
        )}
        {failure && (
          <Alert tone="error" title="The draft was not saved">
            {failure}
          </Alert>
        )}
      </div>

      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 lg:grid-cols-[17rem_minmax(0,1fr)]">
        <PartMenu
          parts={parts}
          noun={noun}
          current={part}
          adding={adding}
          onChoose={(key) => {
            setPart(key);
            setAdding(false);
          }}
          onAdd={noun === "page" ? () => setAdding(true) : undefined}
        />
        {adding ? (
          <AddSection
            document={document}
            library={library}
            kind={page.kind}
            after={position}
            onAdded={(added) => {
              setPart(idKey(added.id));
              setAdding(false);
            }}
            onClose={() => setAdding(false)}
          />
        ) : section && noun === "area" ? (
          <AreaPartEditor
            key={section.id}
            section={section}
            path={`sections[${position}]`}
            changed={changed}
            onUndo={() => undoPart(base.sections[position])}
          />
        ) : section ? (
          <SectionEditor
            key={section.id}
            section={section}
            before={base.sections.find((item) => item.id === section.id)}
            document={document}
            kind={page.kind}
            mayApprove={mayApprove}
            changed={changed}
            onUndo={() => undoPart(base.sections.find((item) => item.id === section.id))}
            onOpen={(next) => setPart(idKey(next.id))}
          />
        ) : part === "seo" || part === "breadcrumbs" ? (
          <PageTextEditor key={part} part={part} document={document} changed={changed} onUndo={() => undoPart(base[part])} />
        ) : (
          <EmptyState title="Choose a part of the page, or add a section" />
        )}
      </div>

      <div
        className={cn(
          "sticky bottom-0 z-20 -mx-4 border-t px-4 py-3 sm:-mx-6 sm:px-6 lg:mx-0 lg:rounded-t-2xl lg:border-x lg:shadow-raised",
          !dirty && (result?.kind === "saved" || result?.kind === "same")
            ? "border-emerald-700/40 bg-emerald-50"
            : result?.kind === "failed"
              ? "border-red-700/40 bg-red-50"
              : "border-line bg-white",
        )}
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0 flex-1 basis-64 text-sm text-slate-text">
            <p role="status">
              {notice && <span className="mr-1.5 font-semibold text-navy">{notice}</span>}
              {busy ? (
                "Saving…"
              ) : result?.kind === "failed" ? (
                <strong className="text-red-800">Not saved. See the message at the top of this page. Your changes are still here.</strong>
              ) : dirty ? (
                <>
                  <strong className="text-navy">
                    {changes.length} unsaved change{changes.length === 1 ? "" : "s"}.
                  </strong>{" "}
                  {copyKept
                    ? "A temporary copy is kept in this browser."
                    : "This browser cannot keep a temporary copy, so save often."}
                </>
              ) : result ? (
                <SavedMessage result={result} title={page.title} recordUrl={recordUrl} />
              ) : (
                "No changes yet."
              )}
            </p>
            {undo && (
              <button
                type="button"
                onClick={() => {
                  setDocument(undo.before);
                  setPart(undo.part);
                  setProblems({});
                  setUndo(null);
                  if (undo.label) setSynced(false);
                  setNotice(`“${undo.name}” is back.`);
                }}
                className="mt-1 min-h-9 font-semibold text-blue-bright underline underline-offset-2"
              >
                {undo.label ?? "Undo delete"}
              </button>
            )}
          </div>
          <div className="flex gap-2">
            <AdminButton tone="outline" disabled={busy} onClick={() => (dirty ? guard.ask(recordUrl) : guard.go(recordUrl))}>
              Cancel
            </AdminButton>
            <AdminButton tone="primary" busy={busy} disabled={!dirty} onClick={() => void save()}>
              Save draft
            </AdminButton>
          </div>
        </div>
      </div>
      {dialogs}
    </EditorContext.Provider>
  );
}

function SavedMessage({ result, title, recordUrl }: { result: NonNullable<Result>; title: string; recordUrl: string }) {
  if (result.kind === "failed") return null;
  return (
    <span className="text-emerald-900">
      <strong className="text-base">
        {result.kind === "saved" ? `✓ Draft of ${title} saved` : `✓ Nothing to save: the draft of ${title} already has this content`}
      </strong>
      <span className="block">
        {formatDateTime(result.at)}. The public website has not changed.{" "}
        <Link href={recordUrl} className="font-semibold text-blue-bright underline underline-offset-2">
          Review and history
        </Link>
      </span>
    </span>
  );
}
