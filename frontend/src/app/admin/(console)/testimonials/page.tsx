import type { Metadata } from "next";
import { Suspense } from "react";

import { Pending } from "@/components/admin/cms";
import { TestimonialsModule } from "@/components/admin/testimonials/TestimonialsModule";

export const metadata: Metadata = { title: "Testimonials" };

/** Filters sit in the address; a search term never does. */
export default function AdminTestimonialsPage() {
  return (
    <Suspense fallback={<Pending error={null} label="Loading…" />}>
      <TestimonialsModule />
    </Suspense>
  );
}
