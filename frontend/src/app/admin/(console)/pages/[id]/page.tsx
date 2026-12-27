import type { Metadata } from "next";
import { Suspense } from "react";

import { Pending } from "@/components/admin/cms";
import { PageRecordModule } from "@/components/admin/modules/PageRecordModule";

export const metadata: Metadata = { title: "Page record" };

/** One page's own record, for example one of the seven classes. */
export default function AdminPageRecordPage({ params }: PageProps<"/admin/pages/[id]">) {
  return (
    <Suspense fallback={<Pending error={null} label="Loading page…" />}>
      {params.then(({ id }) => (
        <PageRecordModule id={id} />
      ))}
    </Suspense>
  );
}
