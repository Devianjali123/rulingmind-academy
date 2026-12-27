import Link from "next/link";

import { linkButton } from "@/components/admin/cms";
import { Alert } from "@/components/admin/ui";
import type { PageRow } from "@/lib/admin/cms";
import type { Area, AreaKey } from "@/lib/admin/site";

/* Small pieces shared by the screens of the site-wide areas. */

/** Until the owner approves the database step, nothing can be saved here. */
export function NotSetUp() {
  return (
    <Alert tone="info" title="These tools are not switched on yet">
      The screens are ready, but their storage has not been added to this database. That is a separate step that needs the owner&apos;s approval
      after a database backup. Until then nothing can be saved here, and the website keeps its present header, footer and details.
    </Alert>
  );
}

/** The page on which an area is best seen. Search settings are not visible on any page. */
function previewPage(area: Pick<Area, "key" | "content">, pages: PageRow[]) {
  const privacy = area.key === "legal" && (area.content.pages?.privacyPolicy as string | undefined);
  const wanted = area.key === "contact" ? "/contact" : privacy || "/";
  return pages.find((page) => page.path === wanted) ?? pages.find((page) => page.path === "/") ?? pages[0];
}

export function previewUrl(area: Pick<Area, "key" | "content">, pages: PageRow[], version?: number) {
  const page = area.key === "search" ? undefined : previewPage(area, pages);
  return page ? `/admin/preview/${page.id}?area=${area.key}${version ? `&areaVersion=${version}` : ""}` : null;
}

export function AreaPreviewLink({ area, pages }: { area: Pick<Area, "key" | "title" | "content">; pages: PageRow[] }) {
  const href = previewUrl(area, pages);
  return href ? (
    <Link href={href} target={`rm-preview-area-${area.key}`} prefetch={false} className={linkButton}>
      <span>
        Preview<span className="sr-only"> {area.title} (opens in a new tab)</span>
      </span>
    </Link>
  ) : null;
}

/** What each area needs people to know before they change it. */
export const ADVICE: Partial<Record<AreaKey, string>> = {
  contact:
    "Enter only details that the Academy has officially approved. Nothing is filled in for you, and a detail reaches visitors only after it is ticked as official.",
  legal:
    "Use only wording that the Academy has approved. The text of the Privacy Policy and Terms is edited as a page under Website pages; here you choose which pages they are.",
};
