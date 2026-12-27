import type { Metadata } from "next";
import { Suspense } from "react";

import { Pending } from "@/components/admin/cms";
import { TestimonialEditor } from "@/components/admin/testimonials/TestimonialEditor";

export const metadata: Metadata = { title: "Change testimonial" };

export default function AdminEditTestimonialPage({ params }: PageProps<"/admin/testimonials/[reference]/edit">) {
  return (
    <Suspense fallback={<Pending error={null} label="Loading…" />}>
      {params.then(({ reference }) => (
        <TestimonialEditor key={reference} reference={reference} />
      ))}
    </Suspense>
  );
}
