"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { AuthLoading } from "@/components/admin/AuthFrame";
import { currentItem, isActive, NAV_GROUPS } from "@/components/admin/navigation";
import { Badge, EmptyState, ToastProvider } from "@/components/admin/ui";
import { Wordmark } from "@/components/site/Wordmark";
import { displayName, type AdminUser } from "@/lib/admin/api";
import { useAdminSession, useSessionRoute } from "@/lib/admin/session";
import { cn } from "@/lib/cn";

const ALLOWED = ["/admin"];

function SidebarNav({ user, pathname, onNavigate }: { user: AdminUser; pathname: string; onNavigate?: () => void }) {
  return (
    <nav aria-label="Admin Console" className="-mx-1 min-h-0 flex-1 overflow-y-auto px-1 [scrollbar-color:rgb(255_255_255/0.25)_transparent] [scrollbar-width:thin]">
      {NAV_GROUPS.map((group) => ({ ...group, items: group.items.filter((item) => item.show(user)) }))
        .filter((group) => group.items.length > 0)
        .map((group) => (
          <div key={group.label} className="mb-5 last:mb-0">
            <h2 className="mb-1.5 px-3 font-sans text-xs font-semibold tracking-normal text-white/75">{group.label}</h2>
            <ul className="flex flex-col gap-1">
              {group.items.map((item) => {
                const active = isActive(pathname, item.href);
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      onClick={onNavigate}
                      aria-current={active ? "page" : undefined}
                      className={cn(
                        "admin-nav-link group flex min-h-11 items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold",
                        active ? "bg-white/[0.1] text-white" : "text-white/70 hover:bg-white/[0.06] hover:text-white",
                      )}
                    >
                      <span className={cn(active ? "text-gold-light" : "text-white/55 group-hover:text-gold-light")}>
                        {item.icon}
                      </span>
                      {item.label}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
    </nav>
  );
}

export function ConsoleShell({ children }: { children: ReactNode }) {
  const { ok, session } = useSessionRoute(ALLOWED);
  const { signOut } = useAdminSession();
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);
  const drawerRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const drawer = drawerRef.current;
    if (!drawer) return;
    if (menuOpen && !drawer.open) drawer.showModal();
    if (!menuOpen && drawer.open) drawer.close();
  }, [menuOpen]);

  if (!ok || session.state !== "authenticated") return <AuthLoading />;
  const user = session.user;
  const current = currentItem(pathname);
  const allowed = !current || current.show(user);
  const insideScreen = current !== undefined && pathname !== current.href;

  return (
    <ToastProvider>
      <div className="min-h-dvh bg-mist lg:grid lg:grid-cols-[16.5rem_minmax(0,1fr)]">
        {/* Desktop sidebar */}
        <aside className="admin-sidebar sticky top-0 hidden h-dvh flex-col gap-6 px-4 py-6 lg:flex">
          <Link
            href="/admin"
            className="rounded-lg px-2 text-white focus-visible:ring-2 focus-visible:ring-gold-light focus-visible:outline-none"
          >
            <Wordmark />
          </Link>
          <SidebarNav user={user} pathname={pathname} />
          <p className="px-2 text-[0.7rem] font-semibold tracking-[0.18em] text-white/75 uppercase">
            Admin Console
          </p>
        </aside>

        {/* Mobile drawer */}
        <dialog
          ref={drawerRef}
          aria-label="Admin menu"
          onClose={() => setMenuOpen(false)}
          className="admin-drawer m-0 h-dvh max-h-none w-[min(18rem,85vw)] p-0 backdrop:bg-navy-950/55 lg:hidden"
        >
          <div className="admin-sidebar flex h-full flex-col gap-6 px-4 py-6">
            <div className="flex items-center justify-between text-white">
              <Wordmark />
              <button
                type="button"
                onClick={() => setMenuOpen(false)}
                className="grid size-11 place-items-center rounded-xl text-white/80 hover:bg-white/10 focus-visible:ring-2 focus-visible:ring-gold-light focus-visible:outline-none"
              >
                <span className="sr-only">Close menu</span>
                <svg
                  aria-hidden="true"
                  viewBox="0 0 24 24"
                  className="size-5"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={2}
                >
                  <path d="M6 6l12 12M18 6 6 18" strokeLinecap="round" />
                </svg>
              </button>
            </div>
            <SidebarNav user={user} pathname={pathname} onNavigate={() => setMenuOpen(false)} />
          </div>
        </dialog>

        <div className="flex min-w-0 flex-col">
          <header className="sticky top-0 z-30 border-b border-line bg-white/90 backdrop-blur supports-[backdrop-filter]:bg-white/75">
            <div className="flex min-h-16 items-center gap-3 px-4 sm:px-6">
              <button
                type="button"
                onClick={() => setMenuOpen(true)}
                aria-haspopup="dialog"
                className="grid size-11 place-items-center rounded-xl text-navy hover:bg-navy/5 focus-visible:ring-2 focus-visible:ring-blue-bright focus-visible:outline-none lg:hidden"
              >
                <span className="sr-only">Open menu</span>
                <svg
                  aria-hidden="true"
                  viewBox="0 0 24 24"
                  className="size-5"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={2}
                >
                  <path d="M4 7h16M4 12h16M4 17h16" strokeLinecap="round" />
                </svg>
              </button>
              <nav aria-label="Breadcrumb" className="min-w-0 flex-1">
                <ol className="flex items-center gap-2 truncate text-sm">
                  <li className={cn(current?.href === "/admin" ? "font-semibold text-navy" : "text-slate-text")}>
                    {current?.href === "/admin" ? (
                      <span aria-current="page">Admin</span>
                    ) : (
                      <Link href="/admin" className="hover:text-navy hover:underline">
                        Admin
                      </Link>
                    )}
                  </li>
                  {current && current.href !== "/admin" && (
                    <>
                      <li aria-hidden="true" className="text-slate-text">
                        /
                      </li>
                      {insideScreen ? (
                        <li className="truncate text-slate-text">
                          <Link href={current.href} className="hover:text-navy hover:underline">
                            {current.label}
                          </Link>
                        </li>
                      ) : (
                        <li className="truncate font-semibold text-navy" aria-current="page">
                          {current.label}
                        </li>
                      )}
                    </>
                  )}
                </ol>
              </nav>
              <div className="flex items-center gap-3">
                <div className="hidden text-right sm:block">
                  <p className="max-w-[14rem] truncate text-sm font-semibold text-navy">{displayName(user)}</p>
                  <p className="text-xs text-slate-text">{user.role?.name}</p>
                </div>
                {user.role && (
                  <span className="sm:hidden">
                    <Badge tone="gold">{user.role.name}</Badge>
                  </span>
                )}
                <button
                  type="button"
                  onClick={() => void signOut()}
                  className="min-h-11 rounded-xl border border-line px-3.5 text-sm font-semibold text-navy hover:border-navy/40 hover:bg-mist focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none"
                >
                  Sign out
                </button>
              </div>
            </div>
            <div aria-hidden="true" className="h-0.5 bg-gradient-to-r from-gold/0 via-gold/70 to-gold/0" />
          </header>
          <main id="main-content" tabIndex={-1} className="flex-1 px-4 py-6 outline-none sm:px-6 lg:px-10 lg:py-8">
            <div className="mx-auto flex max-w-6xl flex-col gap-6">
              {allowed ? (
                children
              ) : (
                <EmptyState title="Your role cannot open this screen" pageHeading>
                  Ask a Super Admin if you need access. You are signed in as {user.role?.name}.
                </EmptyState>
              )}
            </div>
          </main>
        </div>
      </div>
    </ToastProvider>
  );
}
