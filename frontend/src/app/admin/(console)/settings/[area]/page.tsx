import type { Metadata } from "next";
import { Suspense } from "react";

import { Pending } from "@/components/admin/cms";
import { AreaRecordModule } from "@/components/admin/site/AreaRecordModule";
import { EmptyState } from "@/components/admin/ui";
import { areaIn } from "@/lib/admin/site";

export const metadata: Metadata = { title: "Site settings" };

/** Status, publishing and history of one area; `?with=3` compares it with that version. */
export default function AdminAreaPage({ params, searchParams }: PageProps<"/admin/settings/[area]">) {
  return (
    <Suspense fallback={<Pending error={null} label="Loading…" />}>
      {Promise.all([params, searchParams]).then(([{ area }, query]) => {
        const key = areaIn("settings", area);
        const version = Number(query.with);
        return key ? (
          <AreaRecordModule key={`${key}-${version}`} area={key} asked={Number.isInteger(version) && version > 0 ? version : null} />
        ) : (
          <EmptyState title="There is nothing at this address" />
        );
      })}
    </Suspense>
  );
}
