import { Suspense } from "react";

import { CmsShell } from "@/components/cms/PublicSite";
import { SiteFooter } from "@/components/site/SiteFooter";
import { SiteHeader } from "@/components/site/SiteHeader";
import { cmsMode } from "@/lib/cms/public";

/**
 * Public website shell: sticky header, main content, footer. With the CMS
 * master switch on (Phase 2D, off by default) the header and footer come from
 * the published site-wide areas, with no fallback to these components.
 */
export default function SiteLayout({ children }: LayoutProps<"/">) {
  if (cmsMode()) {
    return (
      <Suspense fallback={null}>
        <CmsShell>{children}</CmsShell>
      </Suspense>
    );
  }
  return (
    <>
      <SiteHeader />
      <main id="main-content" tabIndex={-1} className="outline-none">
        {children}
      </main>
      <SiteFooter />
    </>
  );
}
