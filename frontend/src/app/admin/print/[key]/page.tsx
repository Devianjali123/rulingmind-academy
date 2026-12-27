import type { Metadata } from "next";
import { Suspense } from "react";

import { AuthLoading } from "@/components/admin/AuthFrame";
import { PrintScreen } from "@/components/admin/reports/ExportTools";

export const metadata: Metadata = { title: "Print a report" };

/** A report laid out for the browser's Print / Save as PDF. Uses the whole window; recorded in the audit log. */
export default function ReportPrintPage({ params }: PageProps<"/admin/print/[key]">) {
  return (
    <Suspense fallback={<AuthLoading />}>
      {params.then(({ key }) => (
        <PrintScreen key={key} reportKey={key} />
      ))}
    </Suspense>
  );
}
