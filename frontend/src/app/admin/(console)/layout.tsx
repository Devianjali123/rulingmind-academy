import { Suspense } from "react";

import { AuthLoading } from "@/components/admin/AuthFrame";
import { ConsoleShell } from "@/components/admin/ConsoleShell";

/**
 * Signed-in area: sidebar, top bar and breadcrumbs around every module.
 * The shell reads the address, which is only known on request for a page
 * record, so it needs a Suspense boundary.
 */
export default function ConsoleLayout({ children }: LayoutProps<"/admin">) {
  return (
    <Suspense fallback={<AuthLoading />}>
      <ConsoleShell>{children}</ConsoleShell>
    </Suspense>
  );
}
