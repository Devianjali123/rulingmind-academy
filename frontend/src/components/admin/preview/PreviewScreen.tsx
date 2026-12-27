"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { AuthLoading } from "@/components/admin/AuthFrame";
import { LastChange, Pending } from "@/components/admin/cms";
import { AdminButton, Alert, SelectField } from "@/components/admin/ui";
import { adminApi, AdminApiError, formatDateTime } from "@/lib/admin/api";
import { sortPages, type PageRecord, type PageRow, type RevisionRow } from "@/lib/admin/cms";
import { changesBetween, readRecovery } from "@/lib/admin/editor";
import { VERSION_KIND } from "@/lib/admin/release";
import { useSessionRoute } from "@/lib/admin/session";
import { areaUrl, recoveryName, type AreaKey, type AreaListRow } from "@/lib/admin/site";
import { cn } from "@/lib/cn";
import type { PageContent } from "@/lib/cms/document";
import type { SiteContent } from "@/lib/cms/site";

import type { PreviewMessage } from "./PreviewFrame";

type PreviewPage = PageRecord & PageContent & { version?: RevisionRow; site: SiteContent | null };
/** A site-wide area that is looked at, and which kept version of it (null: the draft). */
export type PreviewArea = { key: AreaKey; version: number | null };

/** Real screen widths. The preview is drawn at this size and scaled down to fit. */
const DEVICES = {
  desktop: { label: "Desktop", width: 1280, height: Infinity },
  tablet: { label: "Tablet", width: 820, height: 1180 },
  phone: { label: "Phone", width: 390, height: 844 },
} as const;
type Device = keyof typeof DEVICES;

const ALLOWED = ["/admin"];

/** The saved draft of one page, or an earlier version, as it would look on the website. Reads only. */
export function PreviewScreen({ id, version, area }: { id: string; version: number | null; area: PreviewArea | null }) {
  const { ok, session } = useSessionRoute(ALLOWED);
  if (!ok || session.state !== "authenticated") return <AuthLoading />;
  return <Preview id={/^\d{1,9}$/.test(id) ? Number(id) : 0} userId={session.user.id} version={version} area={area} />;
}

function Preview({ id: first, userId, version, area }: { id: number; userId: number; version: number | null; area: PreviewArea | null }) {
  const router = useRouter();
  const [id, setId] = useState(first);
  const [around, setAround] = useState<{ title: string; pages: PageRow[] } | null>(null);
  const areaKey = area?.key;
  const areaVersion = area?.version;
  const [page, setPage] = useState<PreviewPage | null>(null);
  const [unsaved, setUnsaved] = useState(false);
  const [checkedAt, setCheckedAt] = useState<Date | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [device, setDevice] = useState<Device>("desktop");
  const lastLoad = useRef(0);

  const load = useCallback(() => {
    lastLoad.current = Date.now();
    const query = areaKey ? `?area=${areaKey}${areaVersion ? `&areaVersion=${areaVersion}` : ""}` : "";
    return adminApi<PreviewPage>(`cms/pages/${id}${version ? `/revisions/${version}` : ""}/preview${query}`)
      .then((next) => {
        const copy = readRecovery(userId, areaKey ? recoveryName(areaKey) : id);
        setPage(next);
        setUnsaved(!version && !areaVersion && copy !== null && changesBetween(copy.base, copy.document).length > 0);
        setCheckedAt(new Date());
        setError(null);
      })
      .catch((problem) => {
        setError(problem instanceof AdminApiError ? problem.message : "Please try again.");
        // Keep the page on screen only when the server was out of reach.
        if (!(problem instanceof AdminApiError) || problem.status !== 0) setPage(null);
      });
  }, [id, userId, version, areaKey, areaVersion]);

  // An area can be looked at around any page.
  useEffect(() => {
    if (!areaKey) return;
    let alive = true;
    Promise.all([adminApi<{ results: AreaListRow[] }>("cms/site"), adminApi<{ results: PageRow[] }>("cms/pages")])
      .then(([areas, pages]) => {
        if (alive) setAround({ title: areas.results.find((row) => row.key === areaKey)?.title ?? "", pages: sortPages(pages.results) });
      })
      .catch(() => undefined); // Only the choice of page is missing then.
    return () => {
      alive = false;
    };
  }, [areaKey]);

  useEffect(() => {
    void load();
    // Coming back from the editor shows what was saved there.
    const back = () => {
      if (document.visibilityState === "visible" && Date.now() - lastLoad.current > 3000) void load();
    };
    window.addEventListener("focus", back);
    document.addEventListener("visibilitychange", back);
    return () => {
      window.removeEventListener("focus", back);
      document.removeEventListener("visibilitychange", back);
    };
  }, [load]);

  const close = () => {
    window.close();
    // A tab that was not opened by a Preview button cannot close itself.
    window.setTimeout(() => router.push(areaKey ? areaUrl(areaKey) : id ? `/admin/pages/${id}` : "/admin/pages"), 150);
  };

  const title = area
    ? `${area.version ? `Version ${area.version}` : "Preview"} of ${around?.title || "this area"}`
    : page
      ? `${page.version ? `Version ${page.version.number}` : "Preview"} of ${page.title}`
      : "Preview";
  const hidden = page?.content.sections.filter((section) => !section.visible).length ?? 0;
  return (
    <div className="flex h-dvh flex-col bg-mist">
      <header className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 border-b border-line bg-white px-4 py-3 sm:px-6">
        <div className="min-w-0 flex-1 basis-64">
          <h1 className="truncate font-display text-xl font-semibold text-navy">{title}</h1>
          {page && around && (
            <p className="text-xs text-slate-text">
              Shown around {page.title}. Only administrators can see this preview; it does not change the website.
            </p>
          )}
          {page && !area && (
            <p className="text-xs text-slate-text">
              {page.version ? `${VERSION_KIND[page.version.kind]} ${formatDateTime(page.version.createdAt)}` : "Saved draft"} at {page.path}. Only
              administrators can see this preview; it does not change the website.
            </p>
          )}
        </div>
        {around && around.pages.length > 0 && (
          <SelectField
            label="Show around"
            value={String(id)}
            onChange={(value) => setId(Number(value))}
            options={around.pages.map((row) => ({ value: String(row.id), label: row.title }))}
            className="w-full sm:w-64"
          />
        )}
        <div role="group" aria-label="Screen size" className="flex rounded-xl border border-line bg-mist p-1">
          {(Object.keys(DEVICES) as Device[]).map((key) => (
            <button
              key={key}
              type="button"
              aria-pressed={device === key}
              onClick={() => setDevice(key)}
              className={cn(
                "min-h-9 rounded-lg px-3.5 text-sm font-semibold focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none",
                device === key ? "bg-navy text-white shadow-soft" : "text-navy hover:bg-white",
              )}
            >
              {DEVICES[key].label}
            </button>
          ))}
        </div>
        <div className="flex gap-2">
          <AdminButton tone="outline" onClick={() => void load()}>
            Refresh
          </AdminButton>
          <AdminButton onClick={close}>Close preview</AdminButton>
        </div>
      </header>

      <main id="main-content" tabIndex={-1} className="flex min-h-0 flex-1 flex-col gap-3 p-3 outline-none sm:p-4">
        {error && page && <Alert tone="error">The preview could not be refreshed. {error}</Alert>}
        {unsaved && (
          <Alert tone="info" title="You have unsaved changes in the editor">
            This preview shows the last saved draft. Save the draft in the editor to see your changes here.
          </Alert>
        )}
        {page ? (
          <Screen page={page} device={device} />
        ) : (
          <Pending error={error && `This preview could not be opened. ${error}`} label="Loading preview…" />
        )}
        {page && (
          <div className="flex flex-wrap justify-between gap-x-6 gap-y-1 text-xs text-slate-text">
            <p className="[&_span]:inline [&_span]:before:content-['_by_']">
              {area ? null : page.version ? (
                <>This is version {page.version.number}. The draft may be different.</>
              ) : (
                <>
                  Last change: <LastChange page={page} />
                </>
              )}
            </p>
            <p role="status">
              {hidden > 0 && `${hidden} hidden section${hidden === 1 ? " is" : "s are"} not shown. `}
              {checkedAt && `Loaded at ${checkedAt.toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata" })}.`}
            </p>
          </div>
        )}
      </main>
    </div>
  );
}

/** One frame for all three sizes: changing the size does not load the page again. */
function Screen({ page, device }: { page: PreviewPage; device: Device }) {
  const area = useRef<HTMLDivElement>(null);
  const frame = useRef<HTMLIFrameElement>(null);
  const [space, setSpace] = useState({ width: 0, height: 0 });
  const [ready, setReady] = useState(0);

  useEffect(() => {
    if (!area.current) return;
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      setSpace({ width, height });
    });
    observer.observe(area.current);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const receive = (event: MessageEvent<PreviewMessage>) => {
      if (event.origin !== window.location.origin || event.source !== frame.current?.contentWindow) return;
      if (event.data?.type === "rm-preview:ready") setReady((count) => count + 1);
    };
    window.addEventListener("message", receive);
    return () => window.removeEventListener("message", receive);
  }, []);

  useEffect(() => {
    if (!ready) return;
    const { path, kind, title, classLevel, board, content, shared, site } = page;
    const message: PreviewMessage = {
      type: "rm-preview:page",
      page: { path, kind, title, classLevel, board, content, shared },
      site: site ?? null,
    };
    frame.current?.contentWindow?.postMessage(message, window.location.origin);
  }, [page, ready]);

  const size = DEVICES[device];
  const width = device === "desktop" ? Math.max(size.width, space.width) : size.width;
  const scale = Math.min(1, space.width / width);
  const height = Math.min(size.height, space.height / (scale || 1));
  return (
    // "clip", not "hidden": links inside the frame must not scroll this area.
    <div ref={area} className="relative min-h-48 flex-1 overflow-clip">
      {space.width > 0 && (
        <div
          className="relative mx-auto overflow-clip rounded-xl border border-line bg-white shadow-raised"
          style={{ width: width * scale, height: height * scale }}
        >
          <iframe
            ref={frame}
            src={`/admin/preview/${page.id}/frame`}
            title={`${page.title}, ${size.label.toLowerCase()} size`}
            className="absolute top-0 left-0 origin-top-left border-0"
            style={{ width, height, transform: `scale(${scale})` }}
          />
        </div>
      )}
    </div>
  );
}
