import type { Metadata } from "next";
import { Suspense } from "react";

import { RecordsScreen } from "@/components/admin/academics/RecordsScreen";
import { Pending } from "@/components/admin/cms";

export const metadata: Metadata = { title: "Academic records" };

/** One kind of record, for example /admin/academics/subjects. */
export default function AdminAcademicRecordsPage({ params }: PageProps<"/admin/academics/[records]">) {
  return (
    <Suspense fallback={<Pending error={null} label="Loading…" />}>
      {params.then(({ records }) => (
        <RecordsScreen records={records} />
      ))}
    </Suspense>
  );
}
