import type { Metadata } from "next";

import { FormsModule } from "@/components/admin/modules/FormsModule";

export const metadata: Metadata = { title: "Forms" };

export default function AdminFormsPage() {
  return <FormsModule />;
}
