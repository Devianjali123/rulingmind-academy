import type { Metadata } from "next";

import { AccountModule } from "@/components/admin/modules/AccountModule";

export const metadata: Metadata = { title: "My account" };

export default function AdminAccountPage() {
  return <AccountModule />;
}
