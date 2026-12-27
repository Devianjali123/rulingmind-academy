import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { CmsPageLoading } from "@/components/cms/CmsRoute";
import { CmsPage, cmsMetadata } from "@/components/cms/PublicSite";
import { cmsMode } from "@/lib/cms/public";

/*
 * Published custom pages (Phase 2D-3, decision W11). In CMS mode only,
 * src/proxy.ts sends an address here after the backend has confirmed that a
 * custom page is published there (Phase 2D C3), so a custom page keeps its
 * own address, for example /summer-revision; every other address gets a real
 * 404 before rendering. The 27 core routes keep their own folders. This
 * folder's own address (/custom-pages/...) gets the not-found page from
 * proxy.ts, and with the master switch off nothing is ever sent here. The
 * checks below stay as a second line of defence.
 */

const PATH = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

async function pathOf(params: Promise<{ path: string[] }>) {
  const { path } = await params;
  return path.every((part) => PATH.test(part)) ? `/${path.join("/")}` : null;
}

export async function generateMetadata({ params }: PageProps<"/custom-pages/[...path]">): Promise<Metadata> {
  if (!cmsMode()) return {};
  const path = await pathOf(params);
  return path ? cmsMetadata(path) : {};
}

async function CustomPage({ params }: { params: Promise<{ path: string[] }> }) {
  const path = await pathOf(params);
  if (!path) notFound();
  return <CmsPage path={path} />;
}

export default function CustomPageRoute({ params }: PageProps<"/custom-pages/[...path]">) {
  if (!cmsMode()) notFound();
  return (
    <Suspense fallback={<CmsPageLoading />}>
      <CustomPage params={params} />
    </Suspense>
  );
}
