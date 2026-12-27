import { Fragment, type ReactNode } from "react";

import type { BoardMotifName } from "@/components/illustrations/BoardMotif";
import { Icon } from "@/components/illustrations/Icons";
import { CmsIllustration } from "@/components/illustrations/registry";
import { Reveal } from "@/components/motion/Reveal";
import { buttonClasses } from "@/components/ui/Button";
import { Eyebrow } from "@/components/ui/Eyebrow";
import type { IllustrationName } from "@/content/types";
import { cn } from "@/lib/cn";
import {
  hasImage,
  hasLink,
  mediaUrl,
  type Block,
  type ImageValue,
  type Inline,
  type LinkValue,
  type MediaRef,
  type PageContent,
} from "@/lib/cms/document";

import { SiteLink } from "./PublishedPages";

/* Pieces shared by the section designs. An empty optional value shows nothing. */

export type BodyProps<C = never> = {
  content: C;
  layout: string;
  /** The id of this section's heading. */
  id: string;
  /** The link name of this section, when it has one. */
  anchor: string;
  page: PageContent;
  dark: boolean;
  /** Shares the band of the section above it, so its heading is smaller. */
  joined: boolean;
};

export const muted = (dark: boolean) => (dark ? "text-white/80" : "text-slate-text");
/** Cards stay white on a navy background, so their text must stay navy. */
export const onCards = (dark: boolean) => dark && "text-navy";

/* SiteLink: an internal, in-page or external link; on the public website a
   link to an unpublished page is plain words (Phase 2D, W10). */
export { SiteLink };

const arrow = (href: string) => (/^https?:/.test(href) ? "external" : "arrow-right");

export function ButtonLink({
  link,
  variant = "primary",
  size = "md",
  className,
}: {
  link: LinkValue;
  variant?: "primary" | "secondary" | "outline-light" | "ghost";
  size?: "md" | "lg";
  className?: string;
}) {
  return (
    <SiteLink link={link} className={buttonClasses(variant, size, className)}>
      <span className="relative inline-flex items-center gap-2">
        {link.label}
        <Icon name={arrow(link.href)} className={size === "lg" ? "size-5" : "size-4"} />
      </span>
    </SiteLink>
  );
}

export function TextLink({ link, dark, className }: { link: LinkValue; dark?: boolean; className?: string }) {
  return (
    <SiteLink
      link={link}
      className={cn(
        "group inline-flex items-center gap-1.5 text-sm font-semibold",
        dark ? "text-gold-light hover:text-white" : "text-blue-bright hover:text-navy",
        className,
      )}
    >
      <span className="link-underline">{link.label}</span>
      <Icon name={arrow(link.href)} className="size-4 transition-transform duration-[var(--motion-base)] group-hover:translate-x-1" />
    </SiteLink>
  );
}

/** The link of a whole card (stretched over it). */
export function CardLink({ link, dark, className }: { link: LinkValue; dark?: boolean; className?: string }) {
  if (!hasLink(link)) return null;
  return (
    <SiteLink
      link={link}
      className={cn(
        "inline-flex items-center gap-1.5 text-sm font-semibold after:absolute after:inset-0 after:z-10 after:rounded-card",
        dark ? "text-gold-light" : "text-blue-bright",
        className,
      )}
    >
      {link.label}
      <Icon name={arrow(link.href)} className="size-4 transition-transform group-hover:translate-x-1" />
    </SiteLink>
  );
}

/**
 * An uploaded picture. The browser loads only the size it needs, when it comes into view.
 * Its width and height (from the server) let the browser keep the right space for it
 * before it arrives, so nothing below it jumps (Stage 10 Item 5, PF6); the size shown
 * is still set by the styles. `priority`: the page's main picture (the banner), fetched
 * before other pictures. It stays lazy, so on phones, where the banner hides its picture,
 * it is never downloaded.
 */
export function Picture({
  image,
  className,
  sizes,
  priority,
}: {
  image: ImageValue & { media: MediaRef };
  className?: string;
  sizes: string;
  priority?: boolean;
}) {
  const { media, alt } = image;
  const sized = Boolean(media.width && media.height);
  return (
    // Already made in several sizes by the server, and checked by it at every request
    // (Phase 2D, W3): never through the Next.js image optimiser, which would keep copies.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={mediaUrl(media, "medium")}
      srcSet={`${mediaUrl(media, "thumb")} 320w, ${mediaUrl(media, "medium")} 800w, ${mediaUrl(media, "large")} 1600w`}
      sizes={sizes}
      alt={alt}
      width={sized ? media.width : undefined}
      height={sized ? media.height : undefined}
      loading="lazy"
      fetchPriority={priority ? "high" : undefined}
      decoding="async"
      className={className}
    />
  );
}

/** The caption and credit line of an uploaded picture, when it has them (Phase 2D, W9). */
export function MediaCaption({ media, className }: { media: MediaRef; className?: string }) {
  const parts = [media.caption, media.credit].filter(Boolean);
  if (!parts.length) return null;
  return <figcaption className={cn("mt-2 text-sm leading-snug opacity-80", className)}>{parts.join(" · ")}</figcaption>;
}

const hasCaption = (media: MediaRef) => Boolean(media.caption || media.credit);

/** The picture of a banner: an uploaded image (the page's main picture) or built-in artwork. */
export function BannerPicture({ image }: { image: ImageValue }) {
  if (image.media) {
    const picture = (
      <Picture
        image={{ ...image, media: image.media }}
        sizes="(min-width: 1024px) 28rem, 24rem"
        priority
        className="mx-auto max-h-[28rem] w-full max-w-sm rounded-[26px] object-cover shadow-floating lg:max-w-md"
      />
    );
    return hasCaption(image.media) ? (
      <figure className="mx-auto w-full max-w-sm lg:max-w-md">
        {picture}
        <MediaCaption media={image.media} className="text-center" />
      </figure>
    ) : (
      picture
    );
  }
  return image.illustration ? <CmsIllustration image={{ illustration: image.illustration, alt: image.alt }} /> : null;
}

/**
 * The picture of a card, a step or a text section. Pictures of cards get one
 * shape, so that cards beside each other line up; `natural` keeps the whole picture.
 */
export function Artwork({ image, className, natural }: { image: ImageValue | undefined; className?: string; natural?: boolean }) {
  if (!hasImage(image) || !image) return null;
  if (image.media && hasCaption(image.media)) {
    return (
      <figure className={cn("relative mb-4", className)}>
        <div className="overflow-hidden rounded-xl">
          <Picture
            image={{ ...image, media: image.media }}
            sizes={natural ? "(min-width: 1024px) 32rem, 100vw" : "(min-width: 1024px) 24rem, (min-width: 640px) 50vw, 100vw"}
            className={cn("w-full", natural ? "mx-auto max-h-[32rem] object-contain" : "aspect-[3/2] object-cover")}
          />
        </div>
        <MediaCaption media={image.media} />
      </figure>
    );
  }
  return (
    <div className={cn("relative mb-4 overflow-hidden rounded-xl", className)}>
      {image.media ? (
        <Picture
          image={{ ...image, media: image.media }}
          sizes={natural ? "(min-width: 1024px) 32rem, 100vw" : "(min-width: 1024px) 24rem, (min-width: 640px) 50vw, 100vw"}
          className={cn("w-full", natural ? "mx-auto max-h-[32rem] object-contain" : "aspect-[3/2] object-cover")}
        />
      ) : (
        <CmsIllustration image={{ illustration: image.illustration as IllustrationName, alt: image.alt }} className="max-w-full" />
      )}
    </div>
  );
}

type HeadingText = { eyebrow?: string; heading?: string; intro?: string; moreLink?: LinkValue };

/** Label, heading and introduction at the top of a section. */
export function Heading({
  id,
  text,
  dark,
  joined,
  align = "left",
  introClass = "mt-3 text-lg",
  children,
}: {
  id: string;
  text: HeadingText;
  dark: boolean;
  joined?: boolean;
  align?: "left" | "center";
  introClass?: string;
  children?: ReactNode;
}) {
  if (joined) {
    const link = text.moreLink;
    if (!text.heading && !text.intro && !hasLink(link)) return null;
    return (
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          {text.eyebrow && <Eyebrow className={dark ? "text-gold-light" : "text-slate-text"}>{text.eyebrow}</Eyebrow>}
          {text.heading && (
            <h2 id={id} className="text-2xl font-semibold sm:text-3xl">
              {text.heading}
            </h2>
          )}
          {text.intro && <p className={cn("mt-2", muted(dark))}>{text.intro}</p>}
          {children}
        </div>
        {link && hasLink(link) && <TextLink link={link} dark={dark} />}
      </div>
    );
  }
  if (!text.eyebrow && !text.heading && !text.intro && !children) return null;
  return (
    <Reveal className={cn("max-w-2xl", align === "center" && "mx-auto text-center")}>
      {text.eyebrow && (
        <Eyebrow className={cn("eyebrow-line", dark ? "text-gold-light" : "text-slate-text", align === "center" && "justify-center")}>
          {text.eyebrow}
        </Eyebrow>
      )}
      {text.heading && (
        <h2 id={id} className="mt-2 text-[1.625rem] leading-[1.15] font-semibold sm:text-[2rem] lg:text-[2.375rem]">
          {text.heading}
        </h2>
      )}
      {text.intro && <p className={cn(introClass, muted(dark))}>{text.intro}</p>}
      {children}
    </Reveal>
  );
}

/** The section link of designs that do not place it themselves. */
export function MoreLink({ link, dark, joined, className }: { link: LinkValue; dark: boolean; joined?: boolean; className?: string }) {
  if (joined || !hasLink(link)) return null;
  return (
    <p className={cn("mt-6", className)}>
      <TextLink link={link} dark={dark} />
    </p>
  );
}

export function Disclaimer({ text, dark }: { text: string; dark: boolean }) {
  if (!text) return null;
  return (
    <p className={cn("mt-6 flex max-w-3xl gap-3 text-sm leading-relaxed", muted(dark))}>
      <Icon name="document" className={cn("size-5 shrink-0", dark ? "text-gold-light" : "text-gold-dark")} />
      {text}
    </p>
  );
}

/** "Awaiting approval" and similar labels. */
export function AwaitingPill({ children, className }: { children: ReactNode; className?: string }) {
  if (!children) return null;
  return (
    <span
      className={cn(
        "inline-flex w-fit max-w-full shrink-0 items-center gap-1.5 rounded-full bg-gold/15 px-2.5 py-1 text-[0.7rem] font-semibold tracking-[0.1em] text-gold-deep uppercase",
        className,
      )}
    >
      <span aria-hidden="true" className="size-1.5 rounded-full bg-gold" />
      {children}
    </span>
  );
}

function Words({ value, dark }: { value: Inline[]; dark?: boolean }) {
  return value.map((part, index) => {
    let words: ReactNode = part.text;
    if (part.italic) words = <em>{words}</em>;
    if (part.bold) words = <strong>{words}</strong>;
    if (part.href) {
      words = (
        <SiteLink link={{ href: part.href }} className={cn("font-semibold underline underline-offset-2", dark ? "text-gold-light" : "text-blue-bright")}>
          {words}
        </SiteLink>
      );
    }
    return <Fragment key={index}>{words}</Fragment>;
  });
}

/** Formatted text. It is stored as data, never as HTML. */
export function Rich({ value, className, dark }: { value: Block[]; className?: string; dark?: boolean }) {
  return value.map((block, index) => {
    if (block.type === "paragraph") {
      return (
        <p key={index} className={cn("leading-relaxed", className)}>
          <Words value={block.children} dark={dark} />
        </p>
      );
    }
    const items = block.items.map((item, n) => (
      <li key={n} className={block.ordered ? "leading-relaxed" : "flex gap-2.5 leading-relaxed"}>
        {!block.ordered && <span aria-hidden="true" className="mt-2.5 size-1.5 shrink-0 rounded-full bg-gold" />}
        <span>
          <Words value={item} dark={dark} />
        </span>
      </li>
    ));
    return block.ordered ? (
      <ol key={index} className={cn("mt-2 list-decimal space-y-1.5 pl-5 text-left", className)}>
        {items}
      </ol>
    ) : (
      <ul key={index} className={cn("mt-2 space-y-1.5 text-left", className)}>
        {items}
      </ul>
    );
  });
}

/** Grid columns: the design's own, unless a number was chosen. */
export function columnClass(columns: string | undefined, usual: string) {
  if (columns === "2") return "sm:grid-cols-2";
  if (columns === "3") return "sm:grid-cols-2 lg:grid-cols-3";
  if (columns === "4") return "sm:grid-cols-2 lg:grid-cols-4";
  return usual;
}

/** Abstract artwork of each board (design, not data). Not an official emblem. */
const motifs: Record<string, BoardMotifName> = { cbse: "national", "telangana-ssc": "state-a", "ap-ssc": "state-b" };
export const motifOf = (board: string | null): BoardMotifName => motifs[board ?? ""] ?? "national";

export const nameOf = (records: Record<string, { name: string }>, key: string | number | null) =>
  records[String(key)]?.name ?? String(key ?? "");
