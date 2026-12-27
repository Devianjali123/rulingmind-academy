import type { Metadata } from "next";
import { Suspense } from "react";

import { ClassOfferModule } from "@/components/admin/academics/ClassOfferModule";
import { Pending } from "@/components/admin/cms";
import { EmptyState } from "@/components/admin/ui";

export const metadata: Metadata = { title: "Academic records" };

/** What one class offers, for example /admin/academics/classes/7. */
export default function AdminClassOfferPage({ params }: PageProps<"/admin/academics/classes/[number]">) {
  return (
    <Suspense fallback={<Pending error={null} label="Loading…" />}>
      {params.then(({ number }) =>
        /^([6-9]|1[0-2])$/.test(number) ? (
          <ClassOfferModule key={number} number={Number(number)} />
        ) : (
          <EmptyState title="There is nothing at this address" />
        ),
      )}
    </Suspense>
  );
}
