import type { Metadata } from "next";

import { AdminSessionProvider } from "@/lib/admin/session";

/**
 * Admin Console root. Never indexed, never cached by browsers or proxies
 * (proxy.ts also sends X-Robots-Tag and Cache-Control: no-store). The page
 * shells contain no data: everything is loaded from the Django API, which
 * checks the session, role and MFA on every request.
 */
export const metadata: Metadata = {
  title: { default: "Admin Console", template: "%s · Admin Console" },
  robots: { index: false, follow: false, nocache: true, googleBot: { index: false, follow: false } },
  referrer: "same-origin",
};

export default function AdminLayout({ children }: LayoutProps<"/admin">) {
  return <AdminSessionProvider>{children}</AdminSessionProvider>;
}
