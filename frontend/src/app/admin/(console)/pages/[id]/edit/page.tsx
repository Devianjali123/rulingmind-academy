import type { Metadata } from "next";
import { Suspense } from "react";

import { Pending } from "@/components/admin/cms";
import { PageEditorModule } from "@/components/admin/modules/PageEditorModule";

export const metadata: Metadata = { title: "Edit page" };

/** The editor of one page, for example one of the seven classes. */
export default function AdminPageEditorPage({ params }: PageProps<"/admin/pages/[id]/edit">) {
  return (
    <Suspense fallback={<Pending error={null} label="Loading editor…" />}>
      {params.then(({ id }) => (
        <PageEditorModule key={id} id={id} />
      ))}
    </Suspense>
  );
}
