import type { Metadata } from "next";
import { Suspense } from "react";

import { Pending } from "@/components/admin/cms";
import { PagesModule } from "@/components/admin/modules/PagesModule";

export const metadata: Metadata = { title: "Website pages" };

/** The list reads its first filter from the address, which is only known in the browser. */
export default function AdminPagesPage() {
  return (
    <Suspense fallback={<Pending error={null} label="Loading pages…" />}>
      <PagesModule />
    </Suspense>
  );
}
