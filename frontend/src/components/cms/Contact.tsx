import { Icon } from "@/components/illustrations/Icons";
import { MapPlaceholderArtwork } from "@/components/illustrations/MapPlaceholderArtwork";
import { Reveal } from "@/components/motion/Reveal";
import { cn } from "@/lib/cn";
import { hasLink, shown, type Entry, type IconValue, type LinkValue } from "@/lib/cms/document";

import { AwaitingPill, Heading, onCards, SiteLink, type BodyProps } from "./parts";

/* Contact details and location. Unconfirmed details stay marked as awaiting. */

type Detail = Entry & {
  icon: IconValue;
  label: string;
  status: "awaiting" | "confirmed";
  value: string;
  href: string;
  placeholder: string;
};
type DetailsContent = { eyebrow: string; heading: string; intro: string; awaitingLabel: string; details: Detail[] };

export function ContactDetailsBody({ content, id, dark }: BodyProps<DetailsContent>) {
  return (
    <>
      <Heading id={id} text={content} dark={dark} />
      <ul className={cn("grid gap-4 sm:grid-cols-2 lg:gap-5", onCards(dark))}>
        {shown(content.details).map((detail, index) => (
          <li key={detail.id}>
            <Channel detail={detail} awaitingLabel={content.awaitingLabel} index={index} />
          </li>
        ))}
      </ul>
    </>
  );
}

function Channel({ detail, awaitingLabel, index }: { detail: Detail; awaitingLabel: string; index: number }) {
  const confirmed = detail.status === "confirmed" && detail.value !== "";
  return (
    <Reveal index={index} className="h-full">
      <div className="group hover-lift h-full rounded-card">
        <article
          className={cn(
            "relative flex h-full flex-col overflow-hidden rounded-card bg-white p-5 shadow-soft sm:p-6",
            confirmed ? "border border-line" : "border border-dashed border-gold/50",
          )}
        >
          <div
            aria-hidden="true"
            className="absolute -top-10 -right-10 size-28 rounded-full bg-gold/10 transition-transform duration-[var(--motion-smooth)] group-hover:scale-125"
          />
          <div className="relative flex flex-wrap items-start justify-between gap-3">
            {detail.icon && (
              <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-brand-gradient text-gold-light shadow-raised">
                <Icon name={detail.icon} className="size-6" />
              </span>
            )}
            {!confirmed && <AwaitingPill>{awaitingLabel}</AwaitingPill>}
          </div>
          <h3 className="relative mt-5 text-xl font-semibold">{detail.label}</h3>
          {confirmed ? (
            detail.href ? (
              <SiteLink link={detail} className="relative mt-1.5 font-medium text-blue-bright hover:text-navy">
                {detail.value}
              </SiteLink>
            ) : (
              <p className="relative mt-1.5 font-medium text-navy">{detail.value}</p>
            )
          ) : (
            <>
              <p className="relative mt-1.5 text-sm leading-relaxed text-slate-text">{detail.placeholder}</p>
              <span aria-hidden="true" className="relative mt-auto block pt-5">
                <span className="block h-2.5 w-3/4 rounded-full border border-dashed border-navy/20" />
              </span>
            </>
          )}
        </article>
      </div>
    </Reveal>
  );
}

type LocationContent = {
  eyebrow: string;
  heading: string;
  intro: string;
  status: "awaiting" | "confirmed";
  awaitingLabel: string;
  addressHeading: string;
  address: string;
  directionsLink: LinkValue;
  placeholder: string;
  placeholderNote: string;
  artworkCaption: string;
};

/** No map service is ever loaded; the picture is a drawing. */
export function LocationBody({ content, id, dark }: BodyProps<LocationContent>) {
  const confirmed = content.status === "confirmed" && content.address !== "";
  return (
    <>
      <div className="flex flex-col">
        <Heading id={id} text={content} dark={dark} />
        <Reveal className="mt-5 flex-1">
          <div
            className={cn(
              "flex h-full flex-col rounded-card bg-white p-5 text-navy shadow-soft sm:p-6",
              confirmed ? "border border-line" : "border border-dashed border-gold/50",
            )}
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span className="inline-flex items-center gap-2 font-display text-lg font-semibold">
                <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-navy text-gold-light">
                  <Icon name="map-pin" className="size-5" />
                </span>
                {content.addressHeading}
              </span>
              {!confirmed && <AwaitingPill>{content.awaitingLabel}</AwaitingPill>}
            </div>
            {confirmed ? (
              <>
                <address className="mt-4 text-base leading-relaxed whitespace-pre-line text-navy not-italic">{content.address}</address>
                {hasLink(content.directionsLink) && (
                  <SiteLink
                    link={content.directionsLink}
                    className="mt-auto inline-flex w-fit items-center gap-1.5 pt-4 text-sm font-semibold text-blue-bright hover:text-navy"
                  >
                    {content.directionsLink.label}
                    <Icon name="external" className="size-3.5" />
                  </SiteLink>
                )}
              </>
            ) : (
              <>
                <p className="mt-4 font-medium text-navy">{content.placeholder}</p>
                <p className="mt-2 text-sm text-slate-text">{content.placeholderNote}</p>
              </>
            )}
          </div>
        </Reveal>
      </div>
      <Reveal className="h-full">
        <figure className="relative h-full min-h-80 overflow-hidden rounded-panel border border-line shadow-floating">
          <MapPlaceholderArtwork className="absolute inset-0" />
          <figcaption className="absolute inset-x-3 bottom-3 flex flex-wrap items-center justify-between gap-2 rounded-xl bg-white/90 px-4 py-3 text-sm shadow-soft backdrop-blur-sm sm:inset-x-4 sm:bottom-4">
            {!confirmed && <span className="font-semibold text-navy">{content.placeholder}</span>}
            <span className="text-xs text-slate-text">{content.artworkCaption}</span>
          </figcaption>
        </figure>
      </Reveal>
    </>
  );
}
