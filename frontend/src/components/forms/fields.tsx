import type { ReactNode } from "react";

import type { FormOption } from "@/content/forms";
import { visible } from "@/content/academics";
import { cn } from "@/lib/cn";

/**
 * Accessible form controls: visible <label>, help and error text linked with
 * aria-describedby, aria-invalid on errors, a required/optional mark in the
 * label text, and a visible focus ring.
 */

const controlBase =
  "block w-full rounded-xl border bg-white px-4 py-3 text-base text-navy shadow-[inset_0_1px_2px_rgba(16,38,77,0.06)] " +
  "transition-[border-color,box-shadow] duration-[var(--motion-base)] placeholder:text-slate-text/60 " +
  "focus-visible:border-blue-bright focus-visible:ring-4 focus-visible:ring-blue-bright/20 focus-visible:outline-hidden " +
  "disabled:cursor-not-allowed disabled:bg-mist/70 disabled:text-slate-text";

const controlState = (error?: string) =>
  error ? "border-red-700 bg-red-50/40" : "border-line hover:border-navy/30";

type ShellProps = {
  id: string;
  label: string;
  required?: boolean;
  requiredMark: string;
  optionalMark: string;
  help?: string;
  error?: string;
  className?: string;
  children: ReactNode;
};

export function describedBy(id: string, help?: string, error?: string) {
  return [help ? `${id}-help` : null, error ? `${id}-error` : null].filter(Boolean).join(" ") || undefined;
}

export function FieldShell({ id, label, required, requiredMark, optionalMark, help, error, className, children }: ShellProps) {
  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      <label htmlFor={id} className="flex flex-wrap items-baseline gap-x-2 text-sm font-semibold text-navy">
        {label}
        {required ? (
          <span className="text-xs font-semibold text-gold-dark">{requiredMark}</span>
        ) : (
          <span className="text-xs font-normal text-slate-text">({optionalMark})</span>
        )}
      </label>
      {children}
      {help && (
        <p id={`${id}-help`} className="text-xs text-slate-text">
          {help}
        </p>
      )}
      {error && <FieldError id={`${id}-error`}>{error}</FieldError>}
    </div>
  );
}

export function FieldError({ id, children }: { id: string; children: ReactNode }) {
  return (
    <p id={id} className="animate-fade-in flex items-start gap-1.5 text-sm font-medium text-red-700">
      <svg aria-hidden="true" viewBox="0 0 20 20" className="mt-0.5 size-4 shrink-0" fill="currentColor">
        <path d="M10 2a8 8 0 1 0 0 16 8 8 0 0 0 0-16Zm-.9 4h1.8v5.2H9.1V6Zm0 6.6h1.8v1.8H9.1v-1.8Z" />
      </svg>
      {children}
    </p>
  );
}

type ControlProps = {
  id: string;
  name: string;
  value: string;
  onChange: (value: string) => void;
  required?: boolean;
  help?: string;
  error?: string;
};

export function TextInput({
  id,
  name,
  value,
  onChange,
  required,
  help,
  error,
  type = "text",
  autoComplete,
  inputMode,
  placeholder,
  maxLength,
}: ControlProps & {
  type?: "text" | "email" | "tel";
  autoComplete?: string;
  inputMode?: "text" | "email" | "tel" | "numeric";
  placeholder?: string;
  maxLength?: number;
}) {
  return (
    <input
      id={id}
      name={name}
      type={type}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      required={required}
      aria-required={required || undefined}
      aria-invalid={error ? true : undefined}
      aria-describedby={describedBy(id, help, error)}
      autoComplete={autoComplete}
      inputMode={inputMode}
      placeholder={placeholder}
      maxLength={maxLength}
      className={cn(controlBase, controlState(error))}
    />
  );
}

export function TextArea({
  id,
  name,
  value,
  onChange,
  required,
  help,
  error,
  maxLength,
  rows = 4,
}: ControlProps & { maxLength?: number; rows?: number }) {
  return (
    <textarea
      id={id}
      name={name}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      required={required}
      aria-required={required || undefined}
      aria-invalid={error ? true : undefined}
      aria-describedby={describedBy(id, help, error)}
      maxLength={maxLength}
      rows={rows}
      className={cn(controlBase, "min-h-28 resize-y", controlState(error))}
    />
  );
}

export function SelectInput({
  id,
  name,
  value,
  onChange,
  required,
  help,
  error,
  options,
  placeholder,
  disabled,
}: ControlProps & { options: readonly FormOption[]; placeholder: string; disabled?: boolean }) {
  return (
    <div className="relative">
      <select
        id={id}
        name={name}
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        required={required}
        aria-required={required || undefined}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(id, help, error)}
        className={cn(controlBase, "appearance-none pr-11", controlState(error), !value && "text-slate-text/80")}
      >
        <option value="">{placeholder}</option>
        {visible(options).map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        className="pointer-events-none absolute top-1/2 right-4 size-4 -translate-y-1/2 text-navy/60"
        fill="none"
        stroke="currentColor"
        strokeWidth={2}
      >
        <path d="m6 9 6 6 6-6" />
      </svg>
    </div>
  );
}

/** Radio group with a fieldset/legend (one tab stop; arrow keys move between options). */
export function RadioGroup({
  id,
  name,
  legend,
  value,
  onChange,
  options,
  error,
  requiredMark,
}: {
  id: string;
  name: string;
  legend: string;
  value: string;
  onChange: (value: string) => void;
  options: readonly FormOption[];
  error?: string;
  requiredMark: string;
}) {
  return (
    <fieldset
      id={id}
      tabIndex={-1}
      aria-describedby={error ? `${id}-error` : undefined}
      className="flex flex-col gap-2 rounded-xl outline-none"
    >
      <legend className="mb-1.5 flex items-baseline gap-2 text-sm font-semibold text-navy">
        {legend}
        <span className="text-xs font-semibold text-gold-dark">{requiredMark}</span>
      </legend>
      <div className="flex flex-wrap gap-2">
        {visible(options).map((option) => {
          const checked = value === option.value;
          return (
            <label
              key={option.value}
              className={cn(
                "inline-flex cursor-pointer items-center gap-2.5 rounded-full border px-4 py-2.5 text-sm font-medium transition-colors duration-[var(--motion-base)] has-[input:focus-visible]:ring-2 has-[input:focus-visible]:ring-blue-bright has-[input:disabled]:cursor-not-allowed has-[input:disabled]:opacity-70",
                checked ? "border-navy bg-navy text-white" : "border-line bg-white text-navy hover:border-navy/40",
                error && !checked && "border-red-700",
              )}
            >
              <input
                type="radio"
                name={name}
                value={option.value}
                checked={checked}
                onChange={() => onChange(option.value)}
                className="size-4 accent-gold"
              />
              {option.label}
            </label>
          );
        })}
      </div>
      {error && <FieldError id={`${id}-error`}>{error}</FieldError>}
    </fieldset>
  );
}

export function Checkbox({
  id,
  name,
  checked,
  onChange,
  error,
  children,
}: {
  id: string;
  name: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
  error?: string;
  children: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <div
        className={cn(
          "flex items-start gap-3 rounded-xl border p-4 transition-colors duration-[var(--motion-base)]",
          error ? "border-red-700 bg-red-50/40" : "border-line bg-mist/50",
        )}
      >
        <input
          id={id}
          name={name}
          type="checkbox"
          checked={checked}
          onChange={(event) => onChange(event.target.checked)}
          required
          aria-required
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${id}-error` : undefined}
          className="mt-0.5 size-5 shrink-0 accent-navy"
        />
        <label htmlFor={id} className="text-sm leading-relaxed text-navy">
          {children}
        </label>
      </div>
      {error && <FieldError id={`${id}-error`}>{error}</FieldError>}
    </div>
  );
}

/** Anti-spam field: hidden from people and assistive technology; bots tend to fill it. */
export function Honeypot({ value, onChange, label }: { value: string; onChange: (v: string) => void; label: string }) {
  return (
    <div aria-hidden="true" className="absolute -left-[9999px] h-px w-px overflow-hidden">
      <label>
        {label}
        <input
          type="text"
          name="website"
          tabIndex={-1}
          autoComplete="off"
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      </label>
    </div>
  );
}

/** A numbered group of fields in a premium card (fieldset + legend). */
export function FormGroup({
  step,
  legend,
  description,
  children,
  className,
}: {
  step: number;
  legend: string;
  description?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <fieldset
      className={cn(
        "relative min-w-0 overflow-hidden rounded-panel border border-line bg-white p-5 pt-6 shadow-soft transition-shadow duration-[var(--motion-smooth)] focus-within:shadow-raised sm:p-6 sm:pt-7",
        className,
      )}
    >
      <span aria-hidden="true" className="absolute inset-x-0 top-0 h-1 bg-linear-to-r from-navy via-blue-bright to-gold" />
      <legend className="float-left mb-4 flex w-full items-center gap-3">
        <span
          aria-hidden="true"
          className="grid size-8 shrink-0 place-items-center rounded-full bg-navy font-display text-sm font-semibold text-gold-light shadow-raised"
        >
          {step}
        </span>
        <span>
          <span className="block font-display text-lg leading-tight font-semibold text-navy">{legend}</span>
          {description && <span className="block text-xs text-slate-text">{description}</span>}
        </span>
      </legend>
      <div className="clear-left">{children}</div>
    </fieldset>
  );
}
