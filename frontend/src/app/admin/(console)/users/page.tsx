import type { Metadata } from "next";

import { UsersModule } from "@/components/admin/modules/UsersModule";

export const metadata: Metadata = { title: "Users and roles" };

export default function AdminUsersPage() {
  return <UsersModule />;
}
