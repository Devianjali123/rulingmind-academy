import type { Metadata } from "next";

import { DashboardModule } from "@/components/admin/modules/DashboardModule";

export const metadata: Metadata = { title: "Dashboard" };

export default function AdminDashboardPage() {
  return <DashboardModule />;
}
