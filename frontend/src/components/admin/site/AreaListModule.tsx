"use client";

import Link from "next/link";

import { linkButton, Pending, primaryLink, StatusBadges } from "@/components/admin/cms";
import { Badge, PageTitle } from "@/components/admin/ui";
import { formatDateTime } from "@/lib/admin/api";
import { useAdminData } from "@/lib/admin/cms";
import { areaUrl, groupOf, type AreaGroup, type AreaListRow } from "@/lib/admin/site";

import { NotSetUp } from "./parts";

const TEXT: Record<AreaGroup, { title: string; description: string }> = {
  menus: { title: "Menus", description: "The links at the top and at the foot of every page." },
  settings: { title: "Site settings", description: "Details that are entered once and used across the whole website." },
};

/** Header menu and footer, or the four groups of site settings. */
export function AreaListModule({ group }: { group: AreaGroup }) {
  const { data, error } = useAdminData<{ setUp: boolean; results: AreaListRow[] }>("cms/site");
  return (
    <>
      <PageTitle {...TEXT[group]} />
      {!data ? (
        <Pending error={error} label="Loading…" />
      ) : (
        <>
          {!data.setUp && <NotSetUp />}
          <ul className="grid gap-4 md:grid-cols-2">
            {data.results
              .filter((area) => groupOf(area.key) === group)
              .map((area) => (
                <AreaCard key={area.key} area={area} setUp={data.setUp} />
              ))}
          </ul>
          <p className="text-sm text-slate-text">
            Publishing here does not change the public website yet. It keeps its present header, footer and details until it is connected to this
            console.
          </p>
        </>
      )}
    </>
  );
}

function AreaCard({ area, setUp }: { area: AreaListRow; setUp: boolean }) {
  const url = areaUrl(area.key);
  return (
    <li className="flex flex-col gap-3 rounded-[var(--radius-card)] border border-line bg-white p-5 shadow-soft">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h2 className="text-lg font-bold text-navy">{area.title}</h2>
        {area.isSaved ? <StatusBadges page={area} /> : <Badge tone="slate">Nothing saved yet</Badge>}
      </div>
      <p className="text-sm text-slate-text">{area.description}</p>
      {area.superAdminOnly && <p className="text-xs font-semibold text-slate-text">Only a Super Admin can change this.</p>}
      {area.updatedAt && (
        <p className="text-xs break-words text-slate-text">
          Last change {formatDateTime(area.updatedAt)}
          {area.updatedBy && ` by ${area.updatedBy}`}
        </p>
      )}
      <div className="mt-auto flex flex-wrap gap-2 pt-2">
        <Link href={url} className={linkButton}>
          <span>
            Status and history<span className="sr-only"> of {area.title}</span>
          </span>
        </Link>
        {area.mayEdit && setUp && (
          <Link href={`${url}/edit`} className={primaryLink}>
            <span>
              Edit<span className="sr-only"> {area.title}</span>
            </span>
          </Link>
        )}
      </div>
    </li>
  );
}
