import type { Metadata } from "next";

import { ReportsModule } from "@/components/admin/reports/ReportsModule";

export const metadata: Metadata = { title: "Reports" };

export default function AdminReportsPage() {
  return <ReportsModule />;
}
