"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";

import { Icon } from "@/components/illustrations/Icons";
import { isNavGroup, mainNavigation, visibleLinks, type NavGroup } from "@/content/navigation";
import { cn } from "@/lib/cn";

/** True when `href` is the current page (or a parent section of it). */
export function isActivePath(pathname: string, href: string) {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

/** True when the page belongs to a link group (e.g. any /subjects/... page). */
export function isActiveGroup(pathname: string, group: NavGroup) {
  return (
    isActivePath(pathname, group.activePrefix) || group.children.some((child) => isActivePath(pathname, child.href))
  );
}

const itemClasses = (active: boolean) =>
  cn(
    "relative flex items-center gap-1 rounded-full px-2 py-2 text-sm font-medium whitespace-nowrap transition-colors duration-[var(--motion-base)] xl:px-3.5",
    "after:absolute after:bottom-0.5 after:left-1/2 after:h-0.5 after:w-5 after:-translate-x-1/2 after:rounded-full after:bg-gold",
    "after:origin-center after:transition-transform after:duration-[var(--motion-base)] after:ease-[var(--ease-premium)]",
    active ? "text-white after:scale-x-100" : "text-white/75 after:scale-x-0 hover:bg-white/[0.07] hover:text-white",
  );

/**
 * Desktop dropdown for a link group (disclosure pattern): opens on click,
 * Enter/Space or pointer hover; closes on Escape (focus returns to the
 * button), click outside, focus leaving the menu, or navigation.
 */
function NavDropdown({ group, pathname }: { group: NavGroup; pathname: string }) {
  const [isOpen, setOpen] = useState(false);
  const panelId = useId();
  const rootRef = useRef<HTMLLIElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  // A click right after a hover-open keeps the menu open instead of closing it.
  const hoverOpened = useRef(false);
  const active = isActiveGroup(pathname, group);

  // Close after navigating (state reset during render).
  const [lastPath, setLastPath] = useState(pathname);
  if (pathname !== lastPath) {
    setLastPath(pathname);
    setOpen(false);
  }

  useEffect(() => {
    if (!isOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        buttonRef.current?.focus();
      }
    };
    const onPointer = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener("pointerdown", onPointer);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("pointerdown", onPointer);
    };
  }, [isOpen]);

  return (
    <li
      ref={rootRef}
      className="relative"
      onPointerEnter={(event) => {
        if (event.pointerType !== "mouse" || isOpen) return;
        hoverOpened.current = true;
        setOpen(true);
      }}
      onPointerLeave={(event) => {
        if (event.pointerType !== "mouse") return;
        hoverOpened.current = false;
        setOpen(false);
      }}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setOpen(false);
      }}
    >
      <button
        ref={buttonRef}
        type="button"
        aria-expanded={isOpen}
        aria-controls={panelId}
        onClick={() => {
          if (hoverOpened.current) {
            hoverOpened.current = false;
            return;
          }
          setOpen((value) => !value);
        }}
        className={itemClasses(active)}
      >
        {group.label}
        {active && <span className="sr-only"> (current section)</span>}
        <Icon
          name="chevron-down"
          className={cn(
            "size-3.5 transition-transform duration-[var(--motion-base)] ease-[var(--ease-premium)]",
            isOpen && "rotate-180",
          )}
        />
      </button>

      {/* pt-2 bridges the gap so hover does not drop while moving down */}
      <div id={panelId} hidden={!isOpen} className="absolute top-full left-1/2 z-50 w-64 -translate-x-1/2 pt-2">
        <ul className="menu-pop menu-stagger overflow-hidden rounded-card border border-white/10 bg-navy-950/[0.98] p-2 shadow-floating ring-1 ring-gold/10">
          {visibleLinks(group.children).map((child) => {
            const current = isActivePath(pathname, child.href);
            return (
              <li key={child.href}>
                <Link
                  href={child.href}
                  aria-current={current ? "page" : undefined}
                  onClick={() => setOpen(false)}
                  className={cn(
                    "group flex items-center justify-between gap-3 rounded-xl px-4 py-2.5 transition-colors duration-[var(--motion-base)]",
                    current ? "bg-white/[0.08]" : "hover:bg-white/[0.06]",
                  )}
                >
                  <span>
                    <span className={cn("block text-sm font-semibold", current ? "text-gold-light" : "text-white")}>
                      {child.label}
                    </span>
                    {child.description && (
                      <span className="mt-0.5 block text-xs text-white/60">{child.description}</span>
                    )}
                  </span>
                  <Icon
                    name="arrow-right"
                    className="size-4 text-gold-light opacity-60 transition-transform duration-[var(--motion-base)] group-hover:translate-x-1 group-hover:opacity-100"
                  />
                </Link>
              </li>
            );
          })}
        </ul>
      </div>
    </li>
  );
}

/** Desktop navigation (lg and up). The current page is marked with aria-current. */
export function NavLinks() {
  const pathname = usePathname();

  return (
    <nav aria-label="Main" className="hidden lg:block">
      <ul className="flex items-center gap-0.5 xl:gap-1">
        {visibleLinks(mainNavigation).map((item) => {
          if (isNavGroup(item)) {
            return <NavDropdown key={item.label} group={item} pathname={pathname} />;
          }
          const active = isActivePath(pathname, item.href);
          return (
            <li key={item.href}>
              <Link href={item.href} aria-current={active ? "page" : undefined} className={itemClasses(active)}>
                {item.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
