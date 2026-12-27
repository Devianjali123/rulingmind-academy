import type { Metadata } from "next";
import { Suspense } from "react";

import { Pending } from "@/components/admin/cms";
import { EnquiriesModule } from "@/components/admin/enquiries/EnquiriesModule";

export const metadata: Metadata = { title: "Enquiries" };

/** The filters sit in the address; a search term never does (owner decision E14). */
export default function AdminEnquiriesPage() {
  return (
    <Suspense fallback={<Pending error={null} label="Loading…" />}>
      <EnquiriesModule />
    </Suspense>
  );
}
