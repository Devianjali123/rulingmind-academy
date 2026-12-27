import type { Metadata } from "next";

import { PasswordScreen } from "@/components/admin/screens/PasswordScreen";

export const metadata: Metadata = { title: "Choose a new password" };

export default function AdminPasswordPage() {
  return <PasswordScreen />;
}
