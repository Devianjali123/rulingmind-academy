import type { Metadata } from "next";
import { Suspense } from "react";

import { AuthLoading } from "@/components/admin/AuthFrame";
import { PreviewScreen } from "@/components/admin/preview/PreviewScreen";
import { areaIn } from "@/lib/admin/site";

const positive = (value: unknown) => (Number.isInteger(Number(value)) && Number(value) > 0 ? Number(value) : null);

export const metadata: Metadata = { title: "Page preview" };

/** The saved draft of a page, or `?version=3`, or a site-wide area around a page (`?area=header&areaVersion=2`), in desktop, tablet and phone size. Uses the whole window. */
export default function AdminPreviewPage({ params, searchParams }: PageProps<"/admin/preview/[id]">) {
  return (
    <Suspense fallback={<AuthLoading />}>
      {Promise.all([params, searchParams]).then(([{ id }, query]) => {
        const key = typeof query.area === "string" ? (areaIn("menus", query.area) ?? areaIn("settings", query.area)) : undefined;
        return (
          <PreviewScreen
            key={JSON.stringify([id, query])}
            id={id}
            version={positive(query.version)}
            area={key ? { key, version: positive(query.areaVersion) } : null}
          />
        );
      })}
    </Suspense>
  );
}
