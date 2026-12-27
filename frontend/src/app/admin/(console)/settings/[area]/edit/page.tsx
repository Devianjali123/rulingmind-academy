import type { Metadata } from "next";
import { Suspense } from "react";

import { Pending } from "@/components/admin/cms";
import { AreaEditorModule } from "@/components/admin/site/AreaEditorModule";
import { EmptyState } from "@/components/admin/ui";
import { areaIn } from "@/lib/admin/site";

export const metadata: Metadata = { title: "Edit site settings" };

export default function AdminAreaEditorPage({ params }: PageProps<"/admin/settings/[area]/edit">) {
  return (
    <Suspense fallback={<Pending error={null} label="Loading editor…" />}>
      {params.then(({ area }) => {
        const key = areaIn("settings", area);
        return key ? <AreaEditorModule key={key} area={key} /> : <EmptyState title="There is nothing at this address" />;
      })}
    </Suspense>
  );
}
