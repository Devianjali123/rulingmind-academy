import type { Metadata } from "next";
import { Suspense } from "react";

import { Pending } from "@/components/admin/cms";
import { PageReviewModule } from "@/components/admin/release/PageReviewModule";

export const metadata: Metadata = { title: "Review page" };

/** Compare, approve and publish one page. `?with=3` compares with version 3. */
export default function AdminPageReviewPage({ params, searchParams }: PageProps<"/admin/pages/[id]/review">) {
  return (
    <Suspense fallback={<Pending error={null} label="Loading review…" />}>
      {Promise.all([params, searchParams]).then(([{ id }, query]) => {
        const asked = Number(query.with);
        return <PageReviewModule key={`${id}-${asked}`} id={id} asked={Number.isInteger(asked) && asked > 0 ? asked : null} />;
      })}
    </Suspense>
  );
}
