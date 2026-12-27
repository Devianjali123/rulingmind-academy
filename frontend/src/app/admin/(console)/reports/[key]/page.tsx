import type { Metadata } from "next";
import { Suspense } from "react";

import { Pending } from "@/components/admin/cms";
import { ReportScreen } from "@/components/admin/reports/ReportsModule";

export const metadata: Metadata = { title: "Report" };

/** One report, for example /admin/reports/media. */
export default function AdminReportPage({ params }: PageProps<"/admin/reports/[key]">) {
  return (
    <Suspense fallback={<Pending error={null} label="Loading…" />}>
      {params.then(({ key }) => (
        <ReportScreen reportKey={key} />
      ))}
    </Suspense>
  );
}
