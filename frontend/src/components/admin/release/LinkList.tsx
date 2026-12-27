import Link from "next/link";

import type { LinkFrom } from "@/lib/admin/release";
import { areaUrl } from "@/lib/admin/site";

/** Pages and site-wide areas that link to a page, with the places of the links. */
export function LinkList({ links }: { links: LinkFrom[] }) {
  return (
    <ul className="divide-y divide-line rounded-xl border border-line bg-white px-4">
      {links.map((link) => (
        <li key={link.key} className="py-2.5 text-sm text-slate-text">
          <Link
            href={link.type === "site" ? areaUrl(link.area) : `/admin/pages/${link.pageId}`}
            className="font-semibold text-navy underline decoration-navy/30 underline-offset-2 hover:decoration-navy"
          >
            {link.title}
          </Link>{" "}
          <span className="break-all">{link.type === "site" ? "on every page" : link.path}</span>
          {link.live.length > 0 && <span className="block text-xs">Published version: {link.live.join(", ")}</span>}
          {link.draft.length > 0 && <span className="block text-xs">Draft: {link.draft.join(", ")}</span>}
        </li>
      ))}
    </ul>
  );
}
