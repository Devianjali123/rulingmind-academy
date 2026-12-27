"use client";

import { usePathname } from "next/navigation";

import type { SiteView } from "@/lib/cms/site";

import { CmsFooter, CmsHeader } from "./SiteChrome";

/** The CMS header and footer on the public website, marking the current page (Phase 2D-3). */
export function PublicHeader({ view }: { view: SiteView }) {
  return <CmsHeader view={view} path={usePathname()} />;
}

export function PublicFooter({ view }: { view: SiteView }) {
  return <CmsFooter view={view} path={usePathname()} />;
}
