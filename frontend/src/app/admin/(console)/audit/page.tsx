import type { Metadata } from "next";

import { AuditModule } from "@/components/admin/modules/AuditModule";

export const metadata: Metadata = { title: "Audit log" };

export default function AdminAuditPage() {
  return <AuditModule />;
}
