"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

/** Footer link that marks the current page (aria-current + a visible gold state). */
export function FooterLink({ href, className, children }: { href: string; className?: string; children: ReactNode }) {
  const current = usePathname() === href;
  return (
    <Link
      href={href}
      aria-current={current ? "page" : undefined}
      className={cn(className, "aria-[current=page]:text-gold-light")}
    >
      {children}
    </Link>
  );
}
