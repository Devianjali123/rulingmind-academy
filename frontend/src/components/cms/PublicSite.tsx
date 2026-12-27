import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { connection } from "next/server";
import type { ReactNode } from "react";

import { BackgroundOrbs } from "@/components/decor/BackgroundOrbs";
import { Container } from "@/components/ui/Container";
import { Section } from "@/components/ui/Section";
import { publicPage, publicSite } from "@/lib/cms/public";
import { privacyContactFor, siteView, withContacts } from "@/lib/cms/site";

import { PageView } from "./PageView";
import { PublicFooter, PublicHeader } from "./PublicChrome";
import { PublishedPages } from "./PublishedPages";
import { PrivacyContact } from "./SiteChrome";

/*
 * The public website in CMS mode (Phase 2D-3). Used only while the master
 * switch is on (lib/cms/public.ts); with it off nothing here runs.
 *
 * Everything is read from the public API at the moment of the request. There
 * is no fallback to the website files (W12): while the header, the footer or
 * Website details are not published, no page is shown at all.
 */

const PORTAL_HOST = "learn.rulingmind.com";

/** Student Login may only ever lead to the learning portal. */
function isPortal(href: string) {
  try {
    const url = new URL(href);
    return url.protocol === "https:" && url.host === PORTAL_HOST;
  } catch {
    return false;
  }
}

/** Shown instead of every page while the site-wide areas are not published. */
function SiteUnavailable() {
  return (
    <main id="main-content" tabIndex={-1} className="outline-none">
      <Section tone="dark" className="flex min-h-dvh items-center">
        <BackgroundOrbs />
        <Container size="narrow" className="text-center">
          <h1 className="text-4xl font-semibold sm:text-5xl">This website is not available</h1>
          <p className="mx-auto mt-6 max-w-xl text-lg text-white/80">Please try again later.</p>
        </Container>
      </Section>
    </main>
  );
}

/** Header, main area and footer from the published site-wide areas. */
export async function CmsShell({ children }: { children: ReactNode }) {
  await connection();
  const site = await publicSite();
  const view = site.ready ? siteView(site) : null;
  if (!view || !isPortal(view.portal.href)) return <SiteUnavailable />;
  return (
    <PublishedPages pages={site.pages}>
      <PublicHeader view={view} />
      <main id="main-content" tabIndex={-1} className="outline-none">
        {children}
      </main>
      <PublicFooter view={view} />
    </PublishedPages>
  );
}

/** One published page, or the not-found page (unpublished and missing are the same). */
export async function CmsPage({ path }: { path: string }) {
  await connection();
  const [site, page] = await Promise.all([publicSite(), publicPage(path)]);
  if (!site.ready) return null; // the shell already says that the website is not available
  if (!page) notFound();
  const privacy = privacyContactFor(page, site);
  return (
    <>
      <PageView page={withContacts(page, site)} />
      {privacy && <PrivacyContact contact={privacy} />}
    </>
  );
}

/** Title and description of a published page. Always noindex, nofollow (W6); no sharing image (W7). */
export async function cmsMetadata(path: string): Promise<Metadata> {
  await connection();
  const [site, page] = await Promise.all([publicSite(), publicPage(path)]);
  const robots = { index: false, follow: false };
  const name = site.details?.names.siteName ?? "";
  if (!page) return { title: { absolute: name ? `Page not found | ${name}` : "Page not found" }, robots };
  const { title, description } = page.content.seo;
  const ending = site.search?.defaults.titleEnding || (name ? `| ${name}` : "");
  return {
    title: { absolute: page.kind === "home" || !ending ? title || name : `${title} ${ending}` },
    description: description || site.search?.defaults.description || undefined,
    robots,
  };
}
