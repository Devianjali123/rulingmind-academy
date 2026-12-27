import type { Metadata } from "next";

import { AreaListModule } from "@/components/admin/site/AreaListModule";

export const metadata: Metadata = { title: "Menus" };

export default function AdminAreaListPage() {
  return <AreaListModule group="menus" />;
}
