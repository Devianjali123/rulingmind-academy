"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";

import { Icon } from "@/components/illustrations/Icons";
import { isActiveGroup, isActivePath } from "@/components/site/NavLinks";
import { buttonClasses } from "@/components/ui/Button";
import { isNavGroup, mainNavigation, studentLogin, visibleLinks } from "@/content/navigation";
import { cn } from "@/lib/cn";

/**
 * Phone/tablet menu (below lg). CSS transitions only.
 * Closes on Escape, on link click, on route change and when resized to desktop.
 * Without JavaScript every destination is still reachable via the footer.
 */
export function MobileMenu() {
  const [isOpen, setOpen] = useState(false);
  const panelId = useId();
  const buttonRef = useRef<HTMLButtonElement>(null);
  const pathname = usePathname();

  // Close after navigating to another page (state reset during render).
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
    const onResize = () => {
      if (window.matchMedia("(min-width: 1024px)").matches) setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("resize", onResize);
    };
  }, [isOpen]);

  return (
    <div className="lg:hidden">
      <button
        ref={buttonRef}
        type="button"
        aria-expanded={isOpen}
        aria-controls={panelId}
        onClick={() => setOpen((value) => !value)}
        className="grid size-11 place-items-center rounded-full border border-white/25 text-white transition-colors duration-[var(--motion-base)] hover:border-gold-light"
      >
        <span className="sr-only">{isOpen ? "Close menu" : "Open menu"}</span>
        <span aria-hidden="true" className="relative block h-3.5 w-5">
          <span
            className={cn(
              "absolute left-0 h-0.5 w-5 rounded bg-current transition-transform duration-[var(--motion-base)] ease-[var(--ease-premium)]",
              isOpen ? "top-1.5 rotate-45" : "top-0",
            )}
          />
          <span
            className={cn(
              "absolute top-1.5 left-0 h-0.5 w-5 rounded bg-current transition-opacity duration-[var(--motion-quick)]",
              isOpen && "opacity-0",
            )}
          />
          <span
            className={cn(
              "absolute left-0 h-0.5 w-5 rounded bg-current transition-transform duration-[var(--motion-base)] ease-[var(--ease-premium)]",
              isOpen ? "top-1.5 -rotate-45" : "top-3",
            )}
          />
        </span>
      </button>

      <div
        id={panelId}
        hidden={!isOpen}
        className="menu-slide absolute inset-x-0 top-full max-h-[calc(100dvh-4.5rem)] overflow-y-auto border-t border-white/10 bg-navy-950/[0.98] px-5 pt-3 pb-6 shadow-floating sm:px-8"
      >
        <nav aria-label="Mobile">
          <ul className="menu-stagger flex flex-col">
            {visibleLinks(mainNavigation).map((item) => {
              if (isNavGroup(item)) {
                const groupActive = isActiveGroup(pathname, item);
                return (
                  <li key={item.label} className="border-b border-white/[0.06] py-2 last:border-b-0">
                    <p
                      id={`${panelId}-${item.activePrefix.replace(/\W/g, "")}`}
                      className={cn(
                        "flex items-center gap-2 px-3 pt-1.5 pb-1 text-xs font-semibold tracking-[0.16em] uppercase",
                        groupActive ? "text-gold-light" : "text-white/55",
                      )}
                    >
                      {item.label}
                      {groupActive && <span className="sr-only"> (current section)</span>}
                    </p>
                    <ul
                      aria-labelledby={`${panelId}-${item.activePrefix.replace(/\W/g, "")}`}
                      className={cn(
                        "ml-3 border-l border-white/10 pl-2",
                        item.children.length > 4 && "grid grid-cols-2 gap-x-1",
                      )}
                    >
                      {visibleLinks(item.children).map((child) => {
                        const compact = item.children.length > 4;
                        const current = isActivePath(pathname, child.href);
                        return (
                          <li key={child.href}>
                            <Link
                              href={child.href}
                              aria-current={current ? "page" : undefined}
                              onClick={() => setOpen(false)}
                              className={cn(
                                "flex items-center justify-between rounded-xl px-3 text-base font-medium transition-colors",
                                compact ? "py-2" : "py-3",
                                current ? "text-gold-light" : "text-white/90 hover:bg-white/5 hover:text-white",
                              )}
                            >
                              <span>
                                {child.label}
                                {compact && child.description && (
                                  <span className="block text-xs font-normal text-white/55">{child.description}</span>
                                )}
                              </span>
                              {!compact && <Icon name="arrow-right" className="size-4 opacity-50" />}
                            </Link>
                          </li>
                        );
                      })}
                    </ul>
                  </li>
                );
              }
              const active = isActivePath(pathname, item.href);
              return (
                <li key={item.href} className="border-b border-white/[0.06] last:border-b-0">
                  <Link
                    href={item.href}
                    aria-current={active ? "page" : undefined}
                    onClick={() => setOpen(false)}
                    className={cn(
                      "flex items-center justify-between rounded-xl px-3 py-3.5 text-base font-medium transition-colors",
                      active ? "text-gold-light" : "text-white/90 hover:bg-white/5 hover:text-white",
                    )}
                  >
                    {item.label}
                    <Icon name="arrow-right" className="size-4 opacity-50" />
                  </Link>
                </li>
              );
            })}
          </ul>
          <a
            href={studentLogin.href}
            rel="noopener noreferrer"
            className={buttonClasses("primary", "md", "mt-5 w-full")}
          >
            <span className="relative inline-flex items-center gap-2">
              {studentLogin.label}
              <Icon name="external" className="size-4" />
            </span>
          </a>
        </nav>
      </div>
    </div>
  );
}
