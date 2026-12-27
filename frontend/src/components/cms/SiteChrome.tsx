"use client";

import { useEffect, useId, useRef, useState, type ReactNode } from "react";

import { Icon } from "@/components/illustrations/Icons";
import { isActivePath } from "@/components/site/NavLinks";
import { Wordmark } from "@/components/site/Wordmark";
import { buttonClasses } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { cn } from "@/lib/cn";
import { mediaUrl } from "@/lib/cms/document";
import type { SiteContent, SiteLinkItem, SiteMenuItem, SiteView } from "@/lib/cms/site";

import { SiteLink } from "./parts";

/*
 * The website header and footer, drawn from the site-wide areas of the CMS in
 * the design of the present ones (components/site). Used by the admin preview
 * and, in CMS mode (Phase 2D), by the public website.
 */

const isCurrent = (path: string, href: string) => href.startsWith("/") && isActivePath(path, href.split("#")[0]);
const isCurrentGroup = (path: string, item: SiteMenuItem) => item.links.some((link) => isCurrent(path, link.href));

function Brand({ view }: { view: SiteView }) {
  return view.logo ? (
    // eslint-disable-next-line @next/next/no-img-element -- library image, sized and checked by the server
    <img src={mediaUrl(view.logo, "medium")} alt={view.name} className="h-11 w-auto max-w-52 object-contain object-left" />
  ) : (
    <Wordmark />
  );
}

function PortalButton({ view, className }: { view: SiteView; className: string }) {
  return (
    <a href={view.portal.href} rel="noopener noreferrer" className={buttonClasses("primary", "md", className)}>
      <span className="relative inline-flex items-center gap-2">
        {view.portal.label}
        <Icon name="external" className="size-4" />
      </span>
    </a>
  );
}

/* --- header --- */

const itemClasses = (active: boolean) =>
  cn(
    "relative flex items-center gap-1 rounded-full px-2 py-2 text-sm font-medium whitespace-nowrap transition-colors duration-[var(--motion-base)] xl:px-3.5",
    "after:absolute after:bottom-0.5 after:left-1/2 after:h-0.5 after:w-5 after:-translate-x-1/2 after:rounded-full after:bg-gold",
    "after:origin-center after:transition-transform after:duration-[var(--motion-base)] after:ease-[var(--ease-premium)]",
    active ? "text-white after:scale-x-100" : "text-white/75 after:scale-x-0 hover:bg-white/[0.07] hover:text-white",
  );

/** Opens on click, Enter, Space or pointer; closes on Escape, outside, or when the focus leaves. */
function Dropdown({ item, path }: { item: SiteMenuItem; path: string }) {
  const [isOpen, setOpen] = useState(false);
  const panelId = useId();
  const root = useRef<HTMLLIElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  // A click right after a hover-open keeps the list open.
  const hoverOpened = useRef(false);
  const active = isCurrentGroup(path, item);

  useEffect(() => {
    if (!isOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpen(false);
      button.current?.focus();
    };
    const onPointer = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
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
      ref={root}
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
        ref={button}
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
        {item.label}
        {active && <span className="sr-only"> (current section)</span>}
        <Icon
          name="chevron-down"
          className={cn("size-3.5 transition-transform duration-[var(--motion-base)] ease-[var(--ease-premium)]", isOpen && "rotate-180")}
        />
      </button>
      {/* pt-2 bridges the gap, so that hovering does not stop on the way down */}
      <div id={panelId} hidden={!isOpen} className="absolute top-full left-1/2 z-50 w-64 -translate-x-1/2 pt-2">
        <ul className="menu-pop menu-stagger max-h-[calc(100dvh-6rem)] overflow-y-auto rounded-card border border-white/10 bg-navy-950/[0.98] p-2 shadow-floating ring-1 ring-gold/10">
          {item.links.map((link) => {
            const current = isCurrent(path, link.href);
            return (
              <li key={link.id}>
                <SiteLink
                  link={link}
                  current={current}
                  className={cn(
                    "group flex items-center justify-between gap-3 rounded-xl px-4 py-2.5 transition-colors duration-[var(--motion-base)]",
                    current ? "bg-white/[0.08]" : "hover:bg-white/[0.06]",
                  )}
                >
                  <span className="min-w-0">
                    <span className={cn("block text-sm font-semibold", current ? "text-gold-light" : "text-white")}>{link.label}</span>
                    {link.description && <span className="mt-0.5 block text-xs text-white/60">{link.description}</span>}
                  </span>
                  <Icon
                    name="arrow-right"
                    className="size-4 shrink-0 text-gold-light opacity-60 transition-transform duration-[var(--motion-base)] group-hover:translate-x-1 group-hover:opacity-100"
                  />
                </SiteLink>
              </li>
            );
          })}
        </ul>
      </div>
    </li>
  );
}

function PhoneMenu({ view, path }: { view: SiteView; path: string }) {
  const [isOpen, setOpen] = useState(false);
  const panelId = useId();
  const button = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!isOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpen(false);
      button.current?.focus();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isOpen]);
  const bar = "absolute left-0 h-0.5 w-5 rounded bg-current transition-transform duration-[var(--motion-base)] ease-[var(--ease-premium)]";

  return (
    <div className="lg:hidden">
      <button
        ref={button}
        type="button"
        aria-expanded={isOpen}
        aria-controls={panelId}
        onClick={() => setOpen((value) => !value)}
        className="grid size-11 place-items-center rounded-full border border-white/25 text-white transition-colors duration-[var(--motion-base)] hover:border-gold-light"
      >
        <span className="sr-only">{isOpen ? "Close menu" : "Open menu"}</span>
        <span aria-hidden="true" className="relative block h-3.5 w-5">
          <span className={cn(bar, isOpen ? "top-1.5 rotate-45" : "top-0")} />
          <span
            className={cn(
              "absolute top-1.5 left-0 h-0.5 w-5 rounded bg-current transition-opacity duration-[var(--motion-quick)]",
              isOpen && "opacity-0",
            )}
          />
          <span className={cn(bar, isOpen ? "top-1.5 -rotate-45" : "top-3")} />
        </span>
      </button>
      <div
        id={panelId}
        hidden={!isOpen}
        className="menu-slide absolute inset-x-0 top-full max-h-[calc(100dvh-4.5rem)] overflow-y-auto border-t border-white/10 bg-navy-950/[0.98] px-5 pt-3 pb-6 shadow-floating sm:px-8"
      >
        <nav aria-label="Mobile">
          <ul className="menu-stagger flex flex-col">
            {view.menu.map((item) =>
              item.links.length ? (
                <PhoneGroup key={item.id} item={item} path={path} />
              ) : (
                <li key={item.id} className="border-b border-white/[0.06] last:border-b-0">
                  <PhoneLink link={item} path={path} className="py-3.5">
                    {item.label}
                  </PhoneLink>
                </li>
              ),
            )}
          </ul>
          <PortalButton view={view} className="mt-5 w-full" />
        </nav>
      </div>
    </div>
  );
}

function PhoneLink({ link, path, className, children, plain }: { link: SiteLinkItem; path: string; className: string; children: ReactNode; plain?: boolean }) {
  const current = isCurrent(path, link.href);
  return (
    <SiteLink
      link={link}
      current={current}
      className={cn(
        "flex items-center justify-between rounded-xl px-3 text-base font-medium transition-colors",
        className,
        current ? "text-gold-light" : "text-white/90 hover:bg-white/5 hover:text-white",
      )}
    >
      <span className="min-w-0 break-words">{children}</span>
      {!plain && <Icon name="arrow-right" className="size-4 shrink-0 opacity-50" />}
    </SiteLink>
  );
}

function PhoneGroup({ item, path }: { item: SiteMenuItem; path: string }) {
  const id = useId();
  const active = isCurrentGroup(path, item);
  const compact = item.links.length > 4;
  return (
    <li className="border-b border-white/[0.06] py-2 last:border-b-0">
      <p
        id={id}
        className={cn(
          "flex items-center gap-2 px-3 pt-1.5 pb-1 text-xs font-semibold tracking-[0.16em] uppercase",
          active ? "text-gold-light" : "text-white/55",
        )}
      >
        {item.label}
        {active && <span className="sr-only"> (current section)</span>}
      </p>
      <ul aria-labelledby={id} className={cn("ml-3 border-l border-white/10 pl-2", compact && "grid grid-cols-2 gap-x-1")}>
        {item.links.map((link) => (
          <li key={link.id}>
            <PhoneLink link={link} path={path} className={compact ? "py-2" : "py-3"} plain={compact}>
              {link.label}
              {compact && link.description && <span className="block text-xs font-normal text-white/55">{link.description}</span>}
            </PhoneLink>
          </li>
        ))}
      </ul>
    </li>
  );
}

export function CmsHeader({ view, path }: { view: SiteView; path: string }) {
  return (
    <header data-tone="dark" className="glass-nav sticky top-0 z-40 text-white">
      <div aria-hidden="true" className="rule-gold h-px opacity-60" />
      <Container size="wide" className="relative flex h-18 items-center justify-between gap-4">
        {/* Named like the present header's home link: its visible words (or the logo's alt text) plus ": home"
            for screen readers, read once (WCAG 2.5.3, label in name). */}
        <SiteLink link={{ href: "/" }} className="shrink-0 rounded-lg">
          <Brand view={view} />
          <span className="sr-only">: home</span>
        </SiteLink>
        <nav aria-label="Main" className="hidden lg:block">
          <ul className="flex items-center gap-0.5 xl:gap-1">
            {view.menu.map((item) =>
              item.links.length ? (
                <Dropdown key={item.id} item={item} path={path} />
              ) : (
                <li key={item.id}>
                  <SiteLink link={item} current={isCurrent(path, item.href)} className={itemClasses(isCurrent(path, item.href))}>
                    {item.label}
                  </SiteLink>
                </li>
              ),
            )}
          </ul>
        </nav>
        <div className="flex items-center gap-3">
          <PortalButton view={view} className="whitespace-nowrap max-sm:hidden" />
          <PhoneMenu view={view} path={path} />
        </div>
      </Container>
    </header>
  );
}

/* --- footer --- */

const footerLink =
  "inline-flex items-center gap-1.5 text-sm text-white/70 transition-colors duration-[var(--motion-base)] hover:text-gold-light aria-[current=page]:text-gold-light";
const footerHeading = "font-sans text-xs font-semibold tracking-[0.18em] text-gold-light uppercase";
/** Whole class names, so that Tailwind finds them. The first column holds the logo. */
const footerGrid: Record<number, string> = {
  1: "lg:grid-cols-[1.3fr_1fr]",
  2: "lg:grid-cols-[1.3fr_1fr_1fr]",
  3: "lg:grid-cols-[1.3fr_1fr_1fr_1fr]",
  4: "lg:grid-cols-[1.3fr_1fr_1fr_1fr_1fr]",
  5: "lg:grid-cols-[1.3fr_1fr_1fr_1fr_1fr_1fr]",
};

export function CmsFooter({ view, path }: { view: SiteView; path: string }) {
  const { footer } = view;
  const isPage = (href: string) => href === path;
  return (
    <footer data-tone="dark" className="relative isolate overflow-hidden bg-navy-950 text-white">
      <div aria-hidden="true" className="rule-gold h-px opacity-70" />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-40 right-[-10%] -z-10 size-[28rem] rounded-full bg-blue-deep/40 blur-3xl"
      />
      <Container size="wide" className="section-y-compact">
        <div className={cn("grid grid-cols-2 gap-x-6 gap-y-9 md:grid-cols-4 lg:gap-10", footerGrid[footer.columns.length + 1])}>
          <div className="col-span-2 max-w-sm md:col-span-4 lg:col-span-1">
            <Brand view={view} />
            <p className="mt-5 font-display text-lg text-gold-light italic">{view.tagline}</p>
            {[footer.description, footer.position].filter(Boolean).map((text) => (
              <p key={text} className="mt-4 text-sm leading-relaxed whitespace-pre-line text-white/65">
                {text}
              </p>
            ))}
          </div>
          {footer.columns.map((column) => (
            <nav key={column.id} aria-label={`Footer: ${column.heading}`}>
              <h2 className={footerHeading}>{column.heading}</h2>
              <ul className="mt-4 space-y-2.5">
                {column.links.map((link) => (
                  <li key={link.id}>
                    <SiteLink link={link} current={isPage(link.href)} className={footerLink}>
                      {link.label}
                    </SiteLink>
                  </li>
                ))}
              </ul>
            </nav>
          ))}
          <div>
            <h2 className={footerHeading}>{view.portal.label}</h2>
            <ul className="mt-4 space-y-2.5">
              <li>
                <a href={view.portal.href} rel="noopener noreferrer" className={footerLink}>
                  {footer.portalText}
                  <Icon name="external" className="size-3.5" />
                </a>
              </li>
            </ul>
          </div>
        </div>
        {footer.contacts.length > 0 && (
          <ul aria-label="Contact details" className="mt-9 flex flex-wrap gap-x-8 gap-y-4 border-t border-white/10 pt-6">
            {footer.contacts.map((contact) => (
              <li key={contact.id} className="flex max-w-sm min-w-0 gap-3 text-sm">
                {contact.icon && <Icon name={contact.icon} className="mt-0.5 size-4 shrink-0 text-gold-light" />}
                <span className="min-w-0">
                  <span className="block text-xs text-white/55">{contact.label}</span>
                  {contact.href ? (
                    <SiteLink link={contact} className="break-words whitespace-pre-line text-white/85 hover:text-gold-light">
                      {contact.value}
                    </SiteLink>
                  ) : (
                    <span className="break-words whitespace-pre-line text-white/85">{contact.value}</span>
                  )}
                </span>
              </li>
            ))}
          </ul>
        )}
        {footer.boardNote && (
          <p className="mt-8 max-w-4xl text-xs leading-relaxed whitespace-pre-line text-white/55">{footer.boardNote}</p>
        )}
        <div className="mt-8 flex flex-col gap-4 border-t border-white/10 pt-6 text-sm text-white/60 sm:flex-row sm:items-center sm:justify-between">
          <p>{footer.copyright}</p>
          {footer.legal.length > 0 && (
            <nav aria-label="Legal">
              <ul className="flex flex-wrap gap-x-6 gap-y-2">
                {footer.legal.map((link) => (
                  <li key={link.id}>
                    <SiteLink link={link} current={isPage(link.href)} className="transition-colors hover:text-gold-light aria-[current=page]:text-gold-light">
                      {link.label}
                    </SiteLink>
                  </li>
                ))}
              </ul>
            </nav>
          )}
        </div>
      </Container>
    </footer>
  );
}

/* --- privacy contact --- */

export function PrivacyContact({ contact }: { contact: NonNullable<SiteContent["legal"]>["privacyContact"] }) {
  return (
    <section aria-labelledby="privacy-contact-heading" className="bg-white pb-14">
      <Container size="narrow">
        <div className="rounded-card border border-line bg-mist/60 p-6">
          <h2 id="privacy-contact-heading" className="text-xl font-semibold">
            Contact for privacy questions
          </h2>
          <p className="mt-3 font-semibold text-navy">{contact.name}</p>
          {contact.email && (
            <p className="mt-1">
              <a href={`mailto:${contact.email}`} className="font-medium break-all text-blue-bright hover:text-navy">
                {contact.email}
              </a>
            </p>
          )}
          {contact.address && <address className="mt-1 whitespace-pre-line text-slate-text not-italic">{contact.address}</address>}
        </div>
      </Container>
    </section>
  );
}
