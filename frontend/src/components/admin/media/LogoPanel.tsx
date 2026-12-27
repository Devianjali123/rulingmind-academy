"use client";

import Link from "next/link";

import { Pending, primaryLink } from "@/components/admin/cms";
import { NotSetUp } from "@/components/admin/site/parts";
import { Alert, Badge, Panel } from "@/components/admin/ui";
import { Wordmark } from "@/components/site/Wordmark";
import { useAdminData } from "@/lib/admin/cms";
import { areaApi, areaUrl, type Area } from "@/lib/admin/site";
import { cn } from "@/lib/cn";
import { mediaUrl, type MediaRef } from "@/lib/cms/document";

import { Thumb } from "./parts";

/** The logos in the saved draft of Website details, where they are chosen, reviewed and published. */
export function LogoPanel() {
  const { data: area, error } = useAdminData<Area>(areaApi("details"));
  if (!area) return <Pending error={error} label="Loading the logo…" />;
  const logoOf = (name: string) => (area.content.logos[name] as { media?: MediaRef }).media;
  const places = area.parts.find((part) => part.key === "logos")?.fields ?? [];
  const header = logoOf("onDark");
  return (
    <>
      {area.setUp ? (
        <Alert tone="info" title="Not on the public website yet">
          {area.isPublished && !area.hasUnpublishedChanges ? "These logos are published in this console. " : "These are the logos of the saved draft. "}
          The public website keeps its present text logo until the website is connected to the Admin Console, which needs your separate approval.
        </Alert>
      ) : (
        <NotSetUp />
      )}
      <Panel
        title="Sample header"
        description="How the logo looks in the navy website header."
        actions={
          <Link href={area.mayEdit && area.setUp ? `${areaUrl("details")}/edit` : areaUrl("details")} className={primaryLink}>
            {area.mayEdit && area.setUp ? "Change the logos" : "Open website details"}
          </Link>
        }
      >
        <div className="flex min-h-20 items-center justify-between gap-4 rounded-xl bg-navy px-5 py-3 text-white">
          {header ? <Thumb src={mediaUrl(header, "medium")} alt="Logo in the header" whole className="h-12 max-w-56 bg-none! bg-transparent!" /> : <Wordmark />}
          <span aria-hidden="true" className="rounded-full bg-gold px-4 py-2 text-xs font-semibold text-navy">
            Student Login
          </span>
        </div>
        {!header && <p className="mt-2 text-xs text-slate-text">No logo is chosen, so the present text logo is shown.</p>}
      </Panel>
      <div className="grid gap-4 lg:grid-cols-3">
        {places.map((place) => {
          const logo = logoOf(place.name);
          return (
            <Panel key={place.name}>
              <h2 className="text-base font-bold">{place.label}</h2>
              <p className="mt-1 text-xs leading-relaxed text-slate-text">{place.help}</p>
              <div
                className={cn(
                  "mt-4 grid h-36 place-items-center rounded-xl border border-line p-4",
                  place.name === "onDark" ? "bg-navy" : "bg-white",
                )}
              >
                {logo ? (
                  <Thumb src={mediaUrl(logo, "medium")} alt={place.label} whole className="max-h-28 max-w-full bg-none! bg-transparent!" />
                ) : (
                  <Badge tone="slate">Not chosen yet</Badge>
                )}
              </div>
            </Panel>
          );
        })}
      </div>
      {!area.mayEdit && <p className="text-sm text-slate-text">Only a Super Admin can choose the website logo.</p>}
    </>
  );
}
