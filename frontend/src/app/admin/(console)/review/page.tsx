import type { Metadata } from "next";

import { ReviewModule } from "@/components/admin/release/ReviewModule";

export const metadata: Metadata = { title: "Review" };

export default function AdminReviewPage() {
  return <ReviewModule />;
}
