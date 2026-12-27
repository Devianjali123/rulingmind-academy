import type { Metadata } from "next";

import { AreaListModule } from "@/components/admin/site/AreaListModule";

export const metadata: Metadata = { title: "Site settings" };

export default function AdminAreaListPage() {
  return <AreaListModule group="settings" />;
}
