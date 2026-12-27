"use client";

import Link from "next/link";
import { createContext, useContext, useMemo, type ReactNode } from "react";

/*
 * Links of the CMS page designs (Phase 2D-3, decision W10).
 *
 * On the public website the pages that are published are known: a link to
 * any other page of this website is shown as plain words, never as a link.
 * The Admin Console preview has no such list, so its links are unchanged.
 * A link without an address is plain words everywhere.
 */

const Published = createContext<ReadonlySet<string> | null>(null);

export function PublishedPages({ pages, children }: { pages: readonly string[]; children: ReactNode }) {
  const known = useMemo(() => new Set(pages), [pages]);
  return <Published.Provider value={known}>{children}</Published.Provider>;
}

const isExternal = (href: string) => /^(https?:|mailto:|tel:)/.test(href);

/** The page of this website that an internal address points to. */
function pageOf(href: string) {
  const path = href.split(/[?#]/, 1)[0];
  return path.length > 1 ? path.replace(/\/+$/, "") : "/";
}

/** An internal link, an in-page link or an external one (opened safely). */
export function SiteLink({
  link,
  className,
  current,
  label,
  children,
}: {
  link: { href: string; newTab?: boolean };
  className?: string;
  current?: boolean;
  /** The link's name, when its content does not say it (for example a logo). Plain words keep their own text. */
  label?: string;
  children: ReactNode;
}) {
  const published = useContext(Published);
  const { href } = link;
  const internal = href.startsWith("/") && !href.startsWith("//");
  if (!href || (internal && published && !published.has(pageOf(href)))) {
    return <span className={className}>{children}</span>;
  }
  const common = {
    className,
    "aria-label": label,
    "aria-current": current ? ("page" as const) : undefined,
    target: link.newTab ? "_blank" : undefined,
    children,
  };
  if (isExternal(href)) return <a href={href} rel="noopener noreferrer" {...common} />;
  if (href.startsWith("#")) return <a href={href} {...common} />;
  return <Link href={href} rel={link.newTab ? "noopener" : undefined} {...common} />;
}
