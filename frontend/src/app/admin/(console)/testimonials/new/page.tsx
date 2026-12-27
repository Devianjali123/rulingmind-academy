import type { Metadata } from "next";

import { TestimonialEditor } from "@/components/admin/testimonials/TestimonialEditor";

export const metadata: Metadata = { title: "New testimonial" };

export default function AdminNewTestimonialPage() {
  return <TestimonialEditor />;
}
