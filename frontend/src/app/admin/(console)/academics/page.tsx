import type { Metadata } from "next";

import { AcademicsModule } from "@/components/admin/academics/AcademicsModule";

export const metadata: Metadata = { title: "Academic records" };

export default function AdminAcademicsPage() {
  return <AcademicsModule />;
}
