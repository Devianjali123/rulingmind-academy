import Link from "next/link";

import { Icon } from "@/components/illustrations/Icons";

/** Breadcrumb trail for inner pages (dark hero surfaces). Last item = current page. */
export function Breadcrumbs({ items }: { items: readonly { label: string; href?: string }[] }) {
  return (
    <nav aria-label="Breadcrumb">
      <ol className="flex flex-wrap items-center gap-1.5 text-sm text-white/70">
        {items.map((item, index) => {
          const last = index === items.length - 1;
          return (
            <li key={item.label} className="inline-flex items-center gap-1.5">
              {item.href && !last ? (
                <Link href={item.href} className="rounded transition-colors hover:text-gold-light">
                  {item.label}
                </Link>
              ) : (
                <span aria-current={last ? "page" : undefined} className="text-white">
                  {item.label}
                </span>
              )}
              {!last && <Icon name="arrow-right" className="size-3.5 opacity-50" />}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
