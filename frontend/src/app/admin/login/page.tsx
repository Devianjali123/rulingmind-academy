import type { Metadata } from "next";

import { LoginScreen } from "@/components/admin/screens/LoginScreen";

export const metadata: Metadata = { title: "Sign in" };

export default function AdminLoginPage() {
  return <LoginScreen />;
}
