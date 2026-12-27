"use client";

import { useId, useState } from "react";

import { MediaChooser } from "@/components/admin/media/MediaChooser";
import { Thumb } from "@/components/admin/media/parts";
import { Badge } from "@/components/admin/ui";
import type { FieldSpec, Values } from "@/lib/admin/editor";
import { currentRef, knownFrom, recall, remember, type MediaImage } from "@/lib/admin/media";
import { useAdminSession } from "@/lib/admin/session";
import { cn } from "@/lib/cn";
import { mediaUrl, type ImageValue, type MediaRef } from "@/lib/cms/document";

import { fieldId, useEditor } from "./context";

const button =
  "inline-flex min-h-10 items-center rounded-lg border border-line bg-white px-3 text-sm font-semibold text-navy hover:border-navy/40 " +
  "hover:bg-mist focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none";

/** Choose, change or take away one image of the library. The exact version that was chosen is kept. */
function Picker({
  label,
  path,
  media,
  alt,
  logo,
  dark,
  captions,
  onChoose,
  onRemove,
}: {
  label: string;
  path: string;
  media: MediaRef | undefined;
  alt: string;
  logo?: boolean;
  dark?: boolean;
  /** This place can have its own caption (page images; not logos or sharing images). */
  captions?: boolean;
  onChoose: (picked: MediaImage) => void;
  onRemove: () => void;
}) {
  const captionId = useId();
  const { problems, edit, say } = useEditor();
  const { session } = useAdminSession();
  const mayUpload = session.state === "authenticated" && session.user.permissions.manageMedia;
  const [open, setOpen] = useState(false);
  const known = media && recall(media.id);
  const error = problems[`${path}.media`];
  const noun = logo ? "logo" : "image";
  // Several of these can be on one screen, so each button also names its place.
  const place = <span className="sr-only">: {label}</span>;

  const choose = (picked: MediaImage) => {
    remember({ [picked.id]: knownFrom(picked) });
    onChoose(picked);
    say(`“${picked.name}” was chosen. Save the draft to keep it.`);
    setOpen(false);
  };

  return (
    <div id={fieldId(`${path}.media`)} tabIndex={-1} className="outline-none">
      {media ? (
        <div className="flex flex-col gap-3 rounded-xl border border-gold/60 bg-gold/[0.05] p-3 sm:flex-row sm:items-center">
          <Thumb
            src={mediaUrl(media, "thumb")}
            alt={alt}
            whole
            className={cn("aspect-[4/3] w-full shrink-0 rounded-lg border border-line sm:w-36", dark && "bg-navy! bg-none!")}
          />
          <div className="min-w-0 flex-1">
            <p className="text-sm font-semibold break-words text-navy">{known?.name ?? "Uploaded image"}</p>
            {known && known.current !== media.version && (
              <p className="mt-1 text-xs text-slate-text">
                <Badge tone="navy">Version {media.version}</Badge> The library has a different current version.
              </p>
            )}
            <div className="mt-2 flex flex-wrap gap-2">
              <button type="button" className={button} onClick={() => setOpen(true)}>
                Change {noun}
                {place}
              </button>
              {known && known.current !== media.version && (
                <button
                  type="button"
                  className={button}
                  onClick={() => {
                    // Keeps this place's own caption.
                    edit(`${path}.media`, { ...media, version: known.current });
                    say("The current version of the image was chosen. Save the draft to keep it.");
                  }}
                >
                  Use the current version
                  {place}
                </button>
              )}
              <button
                type="button"
                className={button}
                onClick={() => {
                  onRemove();
                  say(`The ${noun} was taken out of this place. It stays in the Media Library.`);
                }}
              >
                Remove {noun}
                {place}
              </button>
            </div>
          </div>
        </div>
      ) : (
        <button type="button" className={button} onClick={() => setOpen(true)}>
          {logo ? "Choose a logo" : "Choose an uploaded image"}
          {place}
        </button>
      )}
      {media && captions && (
        <div className="mt-3 flex flex-col gap-1.5">
          <label htmlFor={captionId} className="text-sm font-semibold text-navy">
            Caption in this place (optional)
          </label>
          <input
            id={captionId}
            type="text"
            maxLength={300}
            value={media.caption ?? ""}
            onChange={(event) => {
              const { caption: _old, ...rest } = media;
              void _old;
              const text = event.target.value;
              // An empty caption is left out, so the image's default caption is used.
              edit(`${path}.media`, text ? { ...rest, caption: text } : rest);
            }}
            aria-describedby={`${captionId}-help`}
            aria-invalid={problems[`${path}.media.caption`] ? true : undefined}
            className="block w-full rounded-xl border border-line bg-white px-4 py-2.5 text-base hover:border-navy/30 focus-visible:border-blue-bright focus-visible:ring-4 focus-visible:ring-blue-bright/20 focus-visible:outline-none"
          />
          <p id={`${captionId}-help`} className="text-xs text-slate-text">
            Only for this place. Leave it empty to use the image&apos;s default caption from the Media Library. Replacing the picture in the
            library keeps this caption.
          </p>
          {problems[`${path}.media.caption`] && (
            <p className="text-sm font-medium text-red-800">{problems[`${path}.media.caption`]}</p>
          )}
        </div>
      )}
      {error && <p className="mt-2 text-sm font-medium text-red-800">{error}</p>}
      {open && (
        <MediaChooser
          title={`Choose: ${label.toLowerCase()}`}
          kind={logo ? "logo" : ""}
          chosen={media?.id}
          mayUpload={mayUpload}
          onChoose={choose}
          onClose={() => setOpen(false)}
        />
      )}
    </div>
  );
}

/** The uploaded image of a banner, section or card. Without one, the built-in artwork below it is used. */
export function ImageControl({ spec, value, path }: { spec: FieldSpec; value: Values; path: string }) {
  const { edit } = useEditor();
  const image = value as unknown as ImageValue;
  return (
    <Picker
      label={spec.label}
      path={path}
      media={image.media}
      alt={image.alt}
      captions
      // Keep the person's own words (alternative text and this place's caption); suggest the library's text only for an empty field.
      onChoose={(picked) =>
        edit(path, {
          ...image,
          illustration: "",
          alt: image.alt || picked.altText,
          media: { ...currentRef(picked), ...(image.media?.caption ? { caption: image.media.caption } : {}) },
        })
      }
      onRemove={() => edit(path, { illustration: "", alt: "" })}
    />
  );
}

/** A logo or sharing image: only the picture, without other fields. */
export function UploadControl({ spec, value, path }: { spec: FieldSpec; value: { media?: MediaRef }; path: string }) {
  const { edit } = useEditor();
  return (
    <div role="group" aria-label={spec.label} className="text-sm">
      <p className="font-semibold text-navy">{spec.label}</p>
      {spec.help && <p className="mt-1 mb-2 text-xs text-slate-text">{spec.help}</p>}
      <Picker
        label={spec.label}
        path={path}
        media={value.media}
        alt=""
        logo={spec.purpose === "logo"}
        dark={path.endsWith(".onDark")}
        onChoose={(picked) => edit(`${path}.media`, currentRef(picked))}
        onRemove={() => edit(path, {})}
      />
    </div>
  );
}
