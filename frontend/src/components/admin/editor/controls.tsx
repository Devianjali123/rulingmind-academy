"use client";

import { useId, useState, type ReactNode } from "react";

import { describedBy, FieldError } from "@/components/forms/fields";
import { CmsIllustration } from "@/components/illustrations/registry";
import { Icon, type IconName } from "@/components/illustrations/Icons";
import type { IllustrationName } from "@/content/types";
import { choiceLabel, hrefProblem, lengthOf, type FieldSpec } from "@/lib/admin/editor";
import { cn } from "@/lib/cn";

import { useEditor } from "./context";

/* Input controls of the page editor. Each one changes a single value. */

export const controlClass =
  "block w-full rounded-xl border bg-white px-3.5 py-2.5 text-base text-navy sm:text-[0.9375rem] " +
  "transition-[border-color,box-shadow] duration-[var(--motion-base)] placeholder:text-slate-text/60 " +
  "focus-visible:border-blue-bright focus-visible:ring-4 focus-visible:ring-blue-bright/20 focus-visible:outline-none";
export const borderFor = (error?: string) => (error ? "border-red-700 bg-red-50/40" : "border-line hover:border-navy/30");

/** Label, control, help, character count and error of one field. */
export function FieldShell({
  id,
  label,
  required,
  help,
  error,
  count,
  group,
  children,
}: {
  id: string;
  label: string;
  required?: boolean;
  help?: ReactNode;
  error?: string;
  count?: { used: number; max: number };
  /** Several controls under one name, instead of a label for one control. */
  group?: boolean;
  children: ReactNode;
}) {
  const over = count && count.used > count.max;
  const name = (
    <>
      {label}
      {required && <span className="ml-2 text-xs font-semibold text-gold-dark">Required</span>}
    </>
  );
  return (
    <div
      className="flex min-w-0 flex-col gap-1.5"
      {...(group && { role: "group", "aria-labelledby": `${id}-label`, "aria-describedby": describedBy(id, help ? "help" : undefined, error) })}
    >
      {group ? (
        <p id={`${id}-label`} className="text-sm font-semibold text-navy">
          {name}
        </p>
      ) : (
        <label id={`${id}-label`} htmlFor={id} className="text-sm font-semibold text-navy">
          {name}
        </label>
      )}
      {children}
      {(help || count) && (
        <div className="flex items-start justify-between gap-4 text-xs leading-relaxed text-slate-text">
          <p id={`${id}-help`}>{help}</p>
          {count && (
            <p className={cn("shrink-0 tabular-nums", over && "font-semibold text-red-800")}>
              {count.used} / {count.max}
              <span className="sr-only"> characters used</span>
            </p>
          )}
        </div>
      )}
      {error && <FieldError id={`${id}-error`}>{error}</FieldError>}
    </div>
  );
}

type ControlProps<T> = {
  id: string;
  spec: FieldSpec;
  value: T;
  error?: string;
  onChange: (value: T) => void;
  onBlur?: () => void;
};

export function TextControl({ id, spec, value, error, onChange, onBlur }: ControlProps<string>) {
  const max = spec.maxLength ?? 200;
  const tokens = spec.placeholders?.map((token) => `{${token}}`).join(", ");
  const help = [spec.help, tokens && `The website fills in ${tokens}.`].filter(Boolean).join(" ");
  const multiline = spec.kind === "textarea";
  const shared = {
    id,
    value,
    onBlur,
    "aria-invalid": error ? true : undefined,
    "aria-describedby": describedBy(id, "help", error),
    "aria-required": spec.required || undefined,
  };
  return (
    <FieldShell id={id} label={spec.label} required={spec.required} help={help} error={error} count={{ used: lengthOf(value), max }}>
      {multiline || max > 120 ? (
        // Long one-line texts wrap here too, but cannot contain line breaks.
        <textarea
          {...shared}
          rows={multiline ? 3 : 1}
          onChange={(event) => onChange(multiline ? event.target.value : event.target.value.replace(/\s*\n\s*/g, " "))}
          className={cn(controlClass, borderFor(error), "resize-y leading-relaxed [field-sizing:content]", multiline ? "min-h-24" : "min-h-12")}
        />
      ) : (
        <input {...shared} type="text" onChange={(event) => onChange(event.target.value)} className={cn(controlClass, borderFor(error))} />
      )}
    </FieldShell>
  );
}

export function CheckControl({ id, spec, value, onChange }: ControlProps<boolean>) {
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="flex min-h-11 cursor-pointer items-center gap-3 text-sm font-semibold text-navy">
        <input
          id={id}
          type="checkbox"
          checked={value}
          onChange={(event) => onChange(event.target.checked)}
          aria-describedby={spec.help ? `${id}-help` : undefined}
          className="size-5 shrink-0 accent-navy focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none"
        />
        {spec.label}
      </label>
      {spec.help && (
        <p id={`${id}-help`} className="text-xs text-slate-text">
          {spec.help}
        </p>
      )}
    </div>
  );
}

export function ChoiceControl({ id, spec, value, error, onChange, onBlur }: ControlProps<string>) {
  return (
    <FieldShell id={id} label={spec.label} required={spec.required} help={spec.help} error={error}>
      <select
        id={id}
        value={value}
        onBlur={onBlur}
        onChange={(event) => onChange(event.target.value)}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(id, spec.help, error)}
        className={cn(controlClass, borderFor(error))}
      >
        {!spec.defaultValue && <option value="">{spec.required ? "Choose…" : "None"}</option>}
        {spec.choices?.map((choice) => (
          <option key={choice} value={choice}>
            {choiceLabel(choice)}
          </option>
        ))}
      </select>
    </FieldShell>
  );
}

/**
 * A class, programme, board or subject from the shared academic records, or a
 * published testimonial (Stage 5-6). The server lists only testimonials that
 * may be shown now and refuses any other.
 */
export function ReferenceControl({ id, spec, value, error, onChange, onBlur }: ControlProps<string | number | null>) {
  const { library } = useEditor();
  const target = spec.target ?? "class";
  const names = Object.entries(library.references[target] ?? {});
  const current = value === null ? "" : String(value);
  const testimonial = target === "testimonial";
  const help = testimonial
    ? "Only published testimonials with complete consent are listed. Their words, name and photo come from the Testimonials screen and cannot be changed here."
    : "The name comes from the shared academic records, so it is the same on every page.";
  return (
    <FieldShell id={id} label={spec.label} required={spec.required} help={help} error={error}>
      <select
        id={id}
        value={current}
        onBlur={onBlur}
        onChange={(event) => onChange(target === "class" && event.target.value ? Number(event.target.value) : event.target.value || null)}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(id, help, error)}
        className={cn(controlClass, borderFor(error))}
      >
        <option value="">{spec.required ? "Choose…" : "None"}</option>
        {current && !names.some(([key]) => key === current) && (
          <option value={current}>{testimonial ? `${current} (cannot be shown now)` : current}</option>
        )}
        {names.map(([key, name]) => (
          <option key={key} value={key}>
            {name}
          </option>
        ))}
      </select>
    </FieldShell>
  );
}

/** Icons and artwork are chosen by looking at them. The choices are drawn only while the list is open. */
export function PickerControl({ id, spec, value, error, onChange }: ControlProps<string>) {
  const [open, setOpen] = useState(false);
  const artwork = spec.picker === "illustration";
  const draw = (choice: string, large: boolean) =>
    artwork ? (
      <CmsIllustration
        image={{ illustration: choice as IllustrationName, alt: "" }}
        className={cn("pointer-events-none rounded-lg shadow-none", large ? "w-full" : "w-16")}
      />
    ) : (
      <Icon name={choice as IconName} className="size-6" />
    );
  const choose = (choice: string) => {
    onChange(choice);
    setOpen(false);
    document.getElementById(id)?.focus();
  };
  const help = spec.help || (artwork ? "Artwork that belongs to the website, used when no uploaded image is chosen." : undefined);
  return (
    <FieldShell id={id} label={spec.label} required={spec.required} help={help} error={error}>
      {/* The preview sits beside the button, not inside it: any text drawn in the artwork is decoration,
          and every word visible on the button is part of its name (WCAG 2.5.3, Label in Name). */}
      <div className="flex items-center gap-3">
        {value ? (
          <span aria-hidden="true" className="shrink-0 text-gold-dark">
            {draw(value, false)}
          </span>
        ) : null}
        <button
          id={id}
          type="button"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
          aria-labelledby={`${id}-label ${id}-value ${id}-action`}
          aria-describedby={describedBy(id, help, error)}
          className={cn(controlClass, borderFor(error), "flex min-h-12 min-w-0 flex-1 items-center gap-3 text-left")}
        >
          <span id={`${id}-value`} className="flex-1">
            {value ? choiceLabel(value) : "None"}
          </span>{" "}
          <span id={`${id}-action`} className="text-sm font-semibold text-blue-bright">
            {open ? "Close" : "Change"}
          </span>
        </button>
      </div>
      {open && (
        <div
          role="group"
          aria-label={`Choose: ${spec.label}`}
          className={cn(
            "feedback-enter grid max-h-80 gap-2 overflow-y-auto rounded-xl border border-line bg-mist/60 p-3",
            artwork ? "grid-cols-2 sm:grid-cols-3" : "grid-cols-3 sm:grid-cols-4 md:grid-cols-6",
          )}
        >
          {[...(spec.required ? [] : [""]), ...(spec.choices ?? [])].map((choice) => (
            <button
              key={choice || "none"}
              type="button"
              onClick={() => choose(choice)}
              aria-pressed={choice === value}
              className={cn(
                "flex min-h-16 flex-col items-center justify-center gap-1.5 rounded-lg border bg-white p-2 text-center text-xs text-navy",
                "hover:border-navy/40 focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none",
                choice === value ? "border-gold ring-1 ring-gold" : "border-line",
              )}
            >
              {choice && draw(choice, true)}
              {choice ? choiceLabel(choice) : "None"}
            </button>
          ))}
        </div>
      )}
    </FieldShell>
  );
}

/* --- links --- */

type LinkKind = "page" | "anchor" | "web" | "email" | "phone";
const LINK_KINDS: Record<LinkKind, { label: string; prefix: string; field: string; placeholder: string }> = {
  page: { label: "Page on this website", prefix: "/", field: "Page", placeholder: "" },
  anchor: { label: "Section on this page", prefix: "#", field: "Section name", placeholder: "faq-questions" },
  web: { label: "Another website", prefix: "https://", field: "Web address", placeholder: "https://www.example.com" },
  email: { label: "Email address", prefix: "mailto:", field: "Email address", placeholder: "name@example.com" },
  phone: { label: "Phone number", prefix: "tel:", field: "Phone number", placeholder: "+91 and 10 digits" },
};

function kindOf(href: string): LinkKind {
  if (href.startsWith("/")) return "page";
  if (href.startsWith("#")) return "anchor";
  if (/^mailto:/i.test(href)) return "email";
  if (/^tel:/i.test(href)) return "phone";
  return href ? "web" : "page";
}

/** Choose where a link goes: a website page from the list, or another address. */
export function HrefControl({ id, spec, value, error, onChange, onBlur }: ControlProps<string>) {
  const { pages } = useEditor();
  const sectionId = useId();
  const [chosen, setChosen] = useState<LinkKind>(() => kindOf(value));
  // A value set from elsewhere (undo, recovery) decides; an empty one keeps the choice.
  const kind = value ? kindOf(value) : chosen;
  const { prefix, field, placeholder } = LINK_KINDS[kind];
  const [path, anchor = ""] = kind === "page" ? value.split("#") : [""];
  const known = !path || pages.some((page) => page.path === path);
  const shown = kind === "web" ? value : value.slice(prefix.length);

  const changeKind = (next: LinkKind) => {
    setChosen(next);
    onChange("");
  };
  const write = (text: string) => {
    const clean = text.trim();
    if (kind === "web") return onChange(clean && !/^[a-z]+:/i.test(clean) && clean.length > 8 ? `https://${clean}` : clean);
    onChange(clean && prefix + (kind === "phone" ? clean.replace(/[\s()-]/g, "") : clean.replace(/^#/, "")));
  };

  return (
    <FieldShell id={id} label={spec.label} required={spec.required} help={spec.help} error={error} group>
      <div className="grid gap-2 sm:grid-cols-[minmax(0,13rem)_minmax(0,1fr)]">
        <select
          value={kind}
          onChange={(event) => changeKind(event.target.value as LinkKind)}
          aria-label="Kind of link"
          className={cn(controlClass, "border-line hover:border-navy/30")}
        >
          {Object.entries(LINK_KINDS).map(([key, item]) => (
            <option key={key} value={key}>
              {item.label}
            </option>
          ))}
        </select>
        {kind === "page" ? (
          <select
            id={id}
            value={path}
            onBlur={onBlur}
            onChange={(event) => onChange(event.target.value)}
            aria-label={field}
            aria-invalid={error ? true : undefined}
            className={cn(controlClass, borderFor(error))}
          >
            <option value="">{spec.required ? "Choose a page…" : "No link"}</option>
            {!known && <option value={path}>{path}</option>}
            {pages.map((page) => (
              <option key={page.path} value={page.path}>
                {page.title} ({page.path})
              </option>
            ))}
          </select>
        ) : (
          <input
            id={id}
            type="text"
            value={shown}
            onBlur={onBlur}
            onChange={(event) => write(event.target.value)}
            placeholder={placeholder}
            aria-label={field}
            aria-invalid={error ? true : undefined}
            autoComplete="off"
            spellCheck={false}
            className={cn(controlClass, borderFor(error))}
          />
        )}
      </div>
      {kind === "page" && path && (
        <div className="flex flex-wrap items-center gap-2 text-xs text-slate-text">
          <label htmlFor={sectionId}>Go to a section of that page (optional): #</label>
          <input
            id={sectionId}
            type="text"
            value={anchor}
            onBlur={onBlur}
            onChange={(event) => {
              const name = event.target.value.trim().replace(/^#/, "");
              onChange(name ? `${path}#${name}` : path);
            }}
            autoComplete="off"
            spellCheck={false}
            className="min-h-9 w-40 rounded-lg border border-line bg-white px-2.5 text-sm text-navy focus-visible:border-blue-bright focus-visible:ring-4 focus-visible:ring-blue-bright/20 focus-visible:outline-none"
          />
        </div>
      )}
      {value && !hrefProblem(value) && (
        <p className="text-xs break-all text-slate-text">
          Goes to <span className="font-semibold text-navy">{value}</span>
        </p>
      )}
    </FieldShell>
  );
}
