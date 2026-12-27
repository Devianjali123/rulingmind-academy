import type { Metadata } from "next";

import { ClassesModule } from "@/components/admin/modules/ClassesModule";

export const metadata: Metadata = { title: "Classes 6–12" };

export default function AdminClassesPage() {
  return <ClassesModule />;
}
