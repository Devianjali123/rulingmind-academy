import Link from "next/link";
import { Fragment, type ReactNode } from "react";

import { Icon } from "@/components/illustrations/Icons";
import { CmsIllustration } from "@/components/illustrations/registry";
import { CtaBand } from "@/components/site/CtaBand";
import { PageHero } from "@/components/site/PageHero";
import { buttonClasses } from "@/components/ui/Button";
import { visible } from "@/content/academics";
import { sectionOrder, type CmsCta, type CmsHero, type CmsLink, type CmsSection } from "@/content/types";

/**
 * Adapters between CMS-shaped page content (content/types.ts) and the shared
 * page components. Pages stay layout code; wording, links, artwork,
 * visibility and order come from content.
 */

/** Hero of a CMS page: breadcrumbs, artwork by name, published links in order. */
export function CmsPageHero({
  hero,
  breadcrumbs,
  hideVisualOnPhones = true,
}: {
  hero: CmsHero;
  breadcrumbs: readonly { label: string; href?: string }[];
  hideVisualOnPhones?: boolean;
}) {
  const links = visible(hero.links);
  return (
    <PageHero
      breadcrumbs={breadcrumbs}
      eyebrow={hero.eyebrow}
      title={hero.title}
      intro={hero.intro}
      visual={<CmsIllustration image={hero.image} />}
      hideVisualOnPhones={hideVisualOnPhones}
      pattern={hero.pattern}
      highlights={hero.highlights}
    >
      <HeroActions links={links} />
    </PageHero>
  );
}

/** Closing call-to-action band of a CMS page. */
export function CmsCtaBand({ id, cta }: { id: string; cta: CmsCta }) {
  return (
    <CtaBand
      id={id}
      eyebrow={cta.eyebrow}
      heading={cta.heading}
      text={cta.text}
      links={visible(cta.links)}
      portalText={cta.portalText}
    />
  );
}

/** Internal links use next/link; external ones open as plain links with rel="noopener". */
export function CmsButton({
  link,
  variant = "primary",
  size = "md",
  className,
}: {
  link: CmsLink;
  variant?: "primary" | "secondary" | "outline-light" | "ghost";
  size?: "md" | "lg";
  className?: string;
}) {
  const content = (
    <span className="relative inline-flex items-center gap-2">
      {link.label}
      <Icon name={link.external ? "external" : "arrow-right"} className={size === "lg" ? "size-5" : "size-4"} />
    </span>
  );
  const classes = buttonClasses(variant, size, className);
  if (link.external) {
    return (
      <a href={link.href} rel="noopener noreferrer" className={classes}>
        {content}
      </a>
    );
  }
  if (link.href.startsWith("#")) {
    return (
      <a href={link.href} className={classes}>
        {content}
      </a>
    );
  }
  return (
    <Link href={link.href} className={classes}>
      {content}
    </Link>
  );
}

/**
 * Hero actions: one prominent primary button, then compact light text links
 * (keeps the hero to one row of actions on phones and desktops).
 */
export function HeroActions({ links }: { links: readonly CmsLink[] }) {
  if (links.length === 0) return null;
  const [primary, ...secondary] = links;
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
      <CmsButton link={primary} />
      {secondary.map((link) => (
        <CmsTextLink
          key={link.href}
          link={link}
          className="group inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-white/90 transition-colors hover:text-gold-light"
        />
      ))}
    </div>
  );
}

/** Text link with an arrow (internal or external). */
export function CmsTextLink({ link, className }: { link: CmsLink; className?: string }) {
  const classes =
    className ?? "group inline-flex items-center gap-1.5 text-sm font-semibold text-blue-bright hover:text-navy";
  const content = (
    <>
      <span className="link-underline">{link.label}</span>
      <Icon
        name={link.external ? "external" : "arrow-right"}
        className="size-4 transition-transform duration-[var(--motion-base)] group-hover:translate-x-1"
      />
    </>
  );
  return link.external ? (
    <a href={link.href} rel="noopener noreferrer" className={classes}>
      {content}
    </a>
  ) : (
    <Link href={link.href} className={classes}>
      {content}
    </Link>
  );
}

/** Renders published sections in their configured order. */
export function OrderedSections<K extends string>({
  sections,
  render,
}: {
  sections: Record<K, CmsSection>;
  render: Record<K, () => ReactNode>;
}) {
  return (
    <>
      {sectionOrder(sections).map((key) => (
        <Fragment key={key}>{render[key]()}</Fragment>
      ))}
    </>
  );
}
