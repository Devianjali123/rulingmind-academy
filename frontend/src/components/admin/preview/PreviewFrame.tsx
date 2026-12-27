"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";

import { PageView } from "@/components/cms/PageView";
import { CmsFooter, CmsHeader, PrivacyContact } from "@/components/cms/SiteChrome";
import type { PageContent } from "@/lib/cms/document";
import { anythingSaved, privacyContactFor, siteView, withContacts, type SiteContent } from "@/lib/cms/site";

/** Messages between the preview screen and the page shown inside it. */
export type PreviewMessage = { type: "rm-preview:ready" } | { type: "rm-preview:page"; page: PageContent; site: SiteContent | null };

/**
 * The page inside the preview screen. It loads no content itself: the preview
 * screen around it sends the draft. Opened on its own it stays empty.
 * `header` and `footer` are the website's present ones, used until something
 * is saved under Menus or Site settings.
 * Links and forms are switched off so that nothing can be sent or left.
 */
export function PreviewFrame({ header, footer }: { header: ReactNode; footer: ReactNode }) {
  const [shown, setShown] = useState<{ page: PageContent; site: SiteContent | null } | null>(null);
  const [notice, setNotice] = useState<{ text: string } | null>(null);

  useEffect(() => {
    if (window.parent === window) return;
    const receive = (event: MessageEvent<PreviewMessage>) => {
      if (event.origin !== window.location.origin || event.source !== window.parent) return;
      if (event.data?.type === "rm-preview:page") setShown({ page: event.data.page, site: event.data.site });
    };
    window.addEventListener("message", receive);
    window.parent.postMessage({ type: "rm-preview:ready" } satisfies PreviewMessage, window.location.origin);
    return () => window.removeEventListener("message", receive);
  }, []);

  const view = useMemo(() => {
    if (!shown) return null;
    const { page, site } = shown;
    return { page: withContacts(page, site), chrome: anythingSaved(site) ? siteView(site) : null, privacy: privacyContactFor(page, site) };
  }, [shown]);
  const path = view?.page.path;
  useEffect(() => {
    const stopLink = (event: MouseEvent) => {
      const link = event.target instanceof Element ? event.target.closest("a[href]") : null;
      if (!link) return;
      const href = link.getAttribute("href") ?? "";
      const [target, anchor] = href.split("#");
      event.preventDefault();
      if (anchor && (target === "" || target === path)) {
        const place = document.getElementById(anchor);
        place?.scrollIntoView();
        place?.focus({ preventScroll: true });
        if (!place) setNotice({ text: `Nothing on this page has the link name “${anchor}”.` });
        return;
      }
      setNotice({ text: `This link goes to ${href}. Links do not open in the preview.` });
    };
    const stopForm = (event: SubmitEvent) => {
      event.preventDefault();
      event.stopPropagation();
    };
    document.addEventListener("click", stopLink, true);
    document.addEventListener("auxclick", stopLink, true);
    document.addEventListener("submit", stopForm, true);
    return () => {
      document.removeEventListener("click", stopLink, true);
      document.removeEventListener("auxclick", stopLink, true);
      document.removeEventListener("submit", stopForm, true);
    };
  }, [path]);

  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => setNotice(null), 5000);
    return () => window.clearTimeout(timer);
  }, [notice]);

  if (!view) return <p className="sr-only">This window only works inside the page preview of the Admin Console.</p>;
  const { page, chrome, privacy } = view;
  const empty = !page.content.sections.some((section) => section.visible);
  return (
    <>
      {chrome ? <CmsHeader view={chrome} path={page.path} /> : header}
      <main id="main-content" tabIndex={-1} className="outline-none">
        {empty ? (
          <p className="px-6 py-24 text-center text-slate-text">This page has no visible sections yet.</p>
        ) : (
          <PageView page={page} />
        )}
        {privacy && <PrivacyContact contact={privacy} />}
      </main>
      {chrome ? <CmsFooter view={chrome} path={page.path} /> : footer}
      <p role="status" className="pointer-events-none fixed inset-x-4 bottom-4 z-50 flex justify-center">
        {notice && (
          <span className="max-w-full rounded-xl border border-gold/50 bg-white px-4 py-2.5 text-sm font-semibold break-words text-navy shadow-floating">
            {notice.text}
          </span>
        )}
      </p>
    </>
  );
}
