import type { Metadata } from "next";

import { MfaScreen } from "@/components/admin/screens/MfaScreen";

export const metadata: Metadata = { title: "Verify sign-in" };

export default function AdminMfaPage() {
  return <MfaScreen />;
}
