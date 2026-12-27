import type { Metadata } from "next";
import { Suspense } from "react";

import { Pending } from "@/components/admin/cms";
import { EnquiryDetailModule } from "@/components/admin/enquiries/EnquiryDetailModule";

export const metadata: Metadata = { title: "Enquiry" };

/** One enquiry, for example /admin/enquiries/CLS-ABCD2345. */
export default function AdminEnquiryPage({ params }: PageProps<"/admin/enquiries/[reference]">) {
  return (
    <Suspense fallback={<Pending error={null} label="Loading…" />}>
      {params.then(({ reference }) => (
        <EnquiryDetailModule key={reference} reference={reference} />
      ))}
    </Suspense>
  );
}
