"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Pending } from "@/components/admin/cms";
import { Editor, usefulRecovery, type EditorTarget } from "@/components/admin/modules/PageEditorModule";
import { EmptyState } from "@/components/admin/ui";
import { adminApi, AdminApiError } from "@/lib/admin/api";
import { sortPages, type PageRow } from "@/lib/admin/cms";
import type { Recovery } from "@/lib/admin/editor";
import { remember } from "@/lib/admin/media";
import { useAdminSession } from "@/lib/admin/session";
import {
  applyAreaEdit,
  areaApi,
  areaLibrary,
  areaUrl,
  asPage,
  keepHonest,
  recoveryName,
  saveArea,
  type Area,
  type AreaKey,
} from "@/lib/admin/site";

import { ADVICE, AreaPreviewLink, NotSetUp } from "./parts";

type Loaded = { area: Area; pages: PageRow[]; recovery: Recovery | null };

const fetchArea = async (key: AreaKey) => {
  const area = await adminApi<Area>(areaApi(key));
  remember(area.images);
  return area;
};

const areaTarget = (area: Area, pages: PageRow[]): EditorTarget => ({
  noun: "area",
  copyId: recoveryName(area.key),
  recordUrl: areaUrl(area.key),
  description: ADVICE[area.key] ?? area.description,
  preview: <AreaPreviewLink area={area} pages={pages} />,
  save: (lockVersion, document) => saveArea(area, lockVersion, document),
  latest: async () => asPage(await fetchArea(area.key)),
  apply: applyAreaEdit,
  settle: keepHonest,
});

/** The editor of one site-wide area, with the same tools as the page editor. */
export function AreaEditorModule({ area: key }: { area: AreaKey }) {
  const { session } = useAdminSession();
  const userId = session.state === "authenticated" ? session.user.id : undefined;
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (userId === undefined) return;
    let alive = true;
    Promise.all([fetchArea(key), adminApi<{ results: PageRow[] }>("cms/pages")])
      .then(([area, pages]) => {
        if (alive) setLoaded({ area, pages: sortPages(pages.results), recovery: usefulRecovery(userId, recoveryName(key)) });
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
  }, [key, userId]);

  if (userId === undefined) return null;
  if (!loaded) return <Pending error={error && `This could not be opened. ${error}`} label="Loading editor…" />;
  const { area, pages, recovery } = loaded;
  if (!area.setUp) return <NotSetUp />;
  if (!area.mayEdit) {
    return (
      <EmptyState title={`Your role can view ${area.title} but not change it`}>
        <Link href={areaUrl(key)} className="font-semibold text-blue-bright hover:underline">
          Open status and history
        </Link>
      </EmptyState>
    );
  }
  return (
    <Editor
      page={asPage(area)}
      library={areaLibrary(area.parts)}
      pages={pages}
      recovery={recovery}
      target={areaTarget(area, pages)}
      userId={userId}
      mayApprove={false}
    />
  );
}
