import type { Metadata } from "next";
import { Suspense } from "react";

import { Pending } from "@/components/admin/cms";
import { TestimonialDetailModule } from "@/components/admin/testimonials/TestimonialDetailModule";

export const metadata: Metadata = { title: "Testimonial" };

/** One testimonial, for example /admin/testimonials/TST-ABCD2345. */
export default function AdminTestimonialPage({ params }: PageProps<"/admin/testimonials/[reference]">) {
  return (
    <Suspense fallback={<Pending error={null} label="Loading…" />}>
      {params.then(({ reference }) => (
        <TestimonialDetailModule key={reference} reference={reference} />
      ))}
    </Suspense>
  );
}
