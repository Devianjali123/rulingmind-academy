import { footer as currentFooter, isNavGroup, mainNavigation, studentLogin, visibleLinks } from "@/content/navigation";
import { site as currentSite } from "@/lib/site";

import { shown, type Entry, type IconValue, type LinkValue, type MediaRef, type PageContent, type SectionValue } from "./document";

/**
 * The six site-wide areas as the CMS stores them, and what the header and
 * footer show from them. An area that was never saved keeps the website's
 * present values. Used by the admin preview; no screen code here.
 */

type MenuLink = Entry & LinkValue & { description?: string };
type MenuItem = MenuLink & { links: MenuLink[] };
type Upload = { media?: MediaRef };
export type ContactType = "phone" | "whatsapp" | "email" | "address" | "social" | "hours";
type ContactItem = Entry & {
  type: ContactType;
  label: string;
  value: string;
  link: string;
  confirmed: boolean;
  onContactPage: boolean;
  inFooter: boolean;
};
export type SiteContent = {
  header: { menu: { items: MenuItem[] } } | null;
  footer: {
    about: { description: string };
    columns: { columns: (Entry & { heading: string; links: MenuLink[] })[] };
    portal: { linkText: string };
    bottom: { copyright: string; legalLinks: MenuLink[] };
  } | null;
  details: {
    names: { siteName: string; tagline: string };
    logos: { onDark: Upload; onLight: Upload; icon: Upload };
    portal: { label: string; address: string };
  } | null;
  contact: { details: { items: ContactItem[] } } | null;
  search: object | null;
  legal: {
    statements: { position: string; boardNote: string };
    privacyContact: { name: string; email: string; address: string; confirmed: boolean };
    pages: { privacyPolicy: string; terms: string };
  } | null;
};

export type SiteLinkItem = { id: string; label: string; href: string; newTab: boolean; description: string };
export type SiteMenuItem = SiteLinkItem & { links: SiteLinkItem[] };
export type Contact = { id: string; type: ContactType; icon: IconValue; label: string; value: string; href: string };
export type SiteView = {
  name: string;
  tagline: string;
  logo: MediaRef | null;
  portal: { label: string; href: string };
  menu: SiteMenuItem[];
  footer: {
    description: string;
    position: string;
    boardNote: string;
    columns: { id: string; heading: string; links: SiteLinkItem[] }[];
    portalText: string;
    copyright: string;
    legal: SiteLinkItem[];
    contacts: Contact[];
  };
};

const link = (item: MenuLink): SiteLinkItem => ({
  id: item.id,
  label: item.label,
  href: item.href,
  newTab: item.newTab,
  description: item.description ?? "",
});
const links = (items: MenuLink[]) => shown(items).map(link);
/** Links that still come from the website files. */
const present = (items: readonly { label: string; href: string; order: number; published: boolean; description?: string }[]) =>
  visibleLinks(items).map((item): SiteLinkItem => ({ id: item.href, label: item.label, href: item.href, newTab: false, description: item.description ?? "" }));

/* --- contact details --- */

const ICON: Record<ContactType, IconValue> = {
  phone: "phone",
  whatsapp: "phone",
  email: "mail",
  address: "map-pin",
  social: "share",
  hours: "calendar",
};

function contactHref({ type, value, link: address }: ContactItem) {
  const digits = value.replace(/[^\d]/g, "");
  if (type === "phone") return `tel:${value.startsWith("+") ? "+" : ""}${digits}`;
  if (type === "whatsapp") return `https://wa.me/${digits}`;
  return type === "email" ? `mailto:${value}` : address;
}

/** Only details that are shown and were confirmed as official. */
function contacts(site: SiteContent, place: "onContactPage" | "inFooter"): Contact[] {
  return shown(site.contact?.details.items)
    .filter((item) => item.confirmed && item.value && item[place])
    .map((item) => ({ id: item.id, type: item.type, icon: ICON[item.type], label: item.label, value: item.value, href: contactHref(item) }));
}

/** What an entry of the page's own contact section stands for. */
const TYPE_OF: Partial<Record<string, ContactType>> = { phone: "phone", mail: "email", "map-pin": "address", share: "social" };

/**
 * The Contact page with the central contact details in place of its own
 * placeholders. The stored page itself is not changed.
 */
export function withContacts(page: PageContent, site: SiteContent | null | undefined): PageContent {
  const found = site ? contacts(site, "onContactPage") : [];
  if (!found.length) return page;
  const address = found.find((item) => item.type === "address");
  const fill = (section: SectionValue): SectionValue => {
    const content = section.content as Record<string, unknown>;
    if (section.type === "contact_details") {
      const own = (content.details as { icon: string }[]).filter((item) => !found.some((other) => other.type === TYPE_OF[item.icon]));
      const central = found.map((item) => ({ ...item, visible: true, status: "confirmed", placeholder: "" }));
      return { ...section, content: { ...content, details: [...central, ...own] } };
    }
    if (section.type === "location" && address && content.status !== "confirmed") {
      const directions = address.href ? { label: "Directions", href: address.href, newTab: true } : content.directionsLink;
      return { ...section, content: { ...content, status: "confirmed", address: address.value, directionsLink: directions } };
    }
    return section;
  };
  return { ...page, content: { ...page.content, sections: page.content.sections.map(fill) } };
}

/** The privacy contact, on the page that was chosen as the Privacy Policy. */
export function privacyContactFor(page: PageContent, site: SiteContent | null | undefined) {
  const legal = site?.legal;
  return legal?.privacyContact.confirmed && legal.pages.privacyPolicy === page.path ? legal.privacyContact : null;
}

/* --- header and footer --- */

export const anythingSaved = (site: SiteContent | null | undefined): site is SiteContent =>
  Boolean(site && (site.header || site.footer || site.details || site.contact || site.legal));

export function siteView(site: SiteContent): SiteView {
  const { header, footer, details, legal } = site;
  return {
    name: details?.names.siteName ?? currentSite.name,
    tagline: details?.names.tagline ?? currentSite.tagline,
    logo: details?.logos.onDark.media ?? null,
    portal: details ? { label: details.portal.label, href: details.portal.address } : { ...studentLogin },
    menu: header
      ? shown(header.menu.items).map((item) => ({ ...link(item), links: links(item.links) }))
      : visibleLinks(mainNavigation).map((item) =>
          isNavGroup(item)
            ? { id: item.label, label: item.label, href: "", newTab: false, description: "", links: present(item.children) }
            : { ...present([item])[0], links: [] },
        ),
    footer: {
      // The website's present description is the statement, so it is not shown twice.
      description: footer ? footer.about.description : legal ? "" : currentFooter.description,
      position: legal?.statements.position ?? "",
      boardNote: legal?.statements.boardNote ?? "",
      columns: footer
        ? shown(footer.columns.columns).map((column) => ({ id: column.id, heading: column.heading, links: links(column.links) }))
        : [...currentFooter.columns]
            .sort((a, b) => a.order - b.order)
            .map((column) => ({ id: column.heading, heading: column.heading, links: present(column.links) })),
      portalText: footer?.portal.linkText ?? "Learning portal",
      copyright: footer?.bottom.copyright ?? currentFooter.copyright,
      legal: footer ? links(footer.bottom.legalLinks) : present(currentFooter.legal),
      contacts: contacts(site, "inFooter"),
    },
  };
}
