import { Reveal } from "@/components/motion/Reveal";
import { cn } from "@/lib/cn";
import { shown, squareUrl, type Entry, type ShownTestimonial } from "@/lib/cms/document";

import { Heading, type BodyProps } from "./parts";

/**
 * The Testimonials section (Stage 5-6). The page stores only which
 * testimonials to show, in order; the words, the chosen name, the caption and
 * the photo come from the testimonial records. The server sends only those
 * that may be shown now (published, with complete consent, not withdrawn), so
 * any other is simply left out here. The words are shown exactly as recorded.
 */

export type TestimonialsContent = {
  eyebrow: string;
  heading: string;
  intro: string;
  testimonials: (Entry & { testimonial: string })[];
};

/** Up to two initials of the shown name, for a person without a photo. */
function initialsOf(name: string) {
  const letters = name
    .split(/\s+/)
    .map((part) => part.replace(/[^\p{L}]/gu, "").charAt(0))
    .filter(Boolean);
  return letters.slice(0, 2).join("").toUpperCase();
}

function Portrait({ item, large }: { item: ShownTestimonial; large: boolean }) {
  const size = large ? "size-16" : "size-12";
  if (item.photo) {
    return (
      // Private until Phase 2D; the square crop is made by the server.
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={squareUrl(item.photo, !large)}
        alt={item.photo.altText}
        width={large ? 64 : 48}
        height={large ? 64 : 48}
        loading="lazy"
        decoding="async"
        className={cn(size, "shrink-0 rounded-full object-cover ring-2 ring-gold/60")}
      />
    );
  }
  const initials = initialsOf(item.displayName);
  return (
    <span aria-hidden="true" className={cn(size, "grid shrink-0 place-items-center rounded-full bg-navy font-semibold text-gold-light")}>
      {initials || "“"}
    </span>
  );
}

function Quote({ item, large, dark }: { item: ShownTestimonial; large: boolean; dark: boolean }) {
  return (
    <figure
      className={cn(
        "relative flex h-full flex-col rounded-panel border p-6",
        large && "sm:p-8",
        dark ? "border-white/15 bg-white text-navy" : "border-line bg-white shadow-soft",
      )}
    >
      <span aria-hidden="true" className="font-display text-5xl leading-none text-gold">
        “
      </span>
      <blockquote className={cn("mt-1 flex-1 whitespace-pre-line text-navy", large ? "text-xl leading-relaxed sm:text-2xl" : "leading-relaxed")}>
        <p>{item.text}</p>
      </blockquote>
      <figcaption className="mt-6 flex items-center gap-3">
        <Portrait item={item} large={large} />
        <span className="flex flex-col">
          <span className="font-semibold text-navy">{item.displayName}</span>
          {item.caption && <span className="text-sm text-slate-text">{item.caption}</span>}
        </span>
      </figcaption>
    </figure>
  );
}

export function TestimonialsBody({ content, layout, id, page, dark, joined }: BodyProps<TestimonialsContent>) {
  const records = page.shared.testimonials ?? {};
  const items = shown(content.testimonials)
    .map((entry) => ({ entry, item: records[entry.testimonial] }))
    .filter((found): found is { entry: Entry & { testimonial: string }; item: ShownTestimonial } => Boolean(found.item));
  const large = layout === "quotes";
  return (
    <>
      <Heading id={id} text={content} dark={dark} joined={joined} align={large ? "center" : "left"} />
      {items.length > 0 && (
        <ul className={cn("mt-8", large ? "mx-auto grid max-w-3xl gap-6" : "grid gap-5 md:grid-cols-2 lg:grid-cols-3")}>
          {items.map(({ entry, item }, index) => (
            <li key={entry.id}>
              <Reveal index={index} className="h-full">
                <Quote item={item} large={large} dark={dark} />
              </Reveal>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
