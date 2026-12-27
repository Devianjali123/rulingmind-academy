"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type ComponentPropsWithoutRef,
  type ReactNode,
} from "react";

import { describedBy, FieldError } from "@/components/forms/fields";
import { cn } from "@/lib/cn";

/* ---------------------------------------------------------------------------
   Buttons
   --------------------------------------------------------------------------- */
type Tone = "primary" | "navy" | "outline" | "danger" | "ghost";

const toneClass: Record<Tone, string> = {
  primary: "bg-gold text-navy hover:bg-gold-light shadow-soft",
  navy: "bg-navy text-white hover:bg-blue-deep shadow-soft",
  outline: "border border-line bg-white text-navy hover:border-navy/40 hover:bg-mist",
  danger: "border border-red-700/30 bg-white text-red-800 hover:border-red-700 hover:bg-red-50",
  ghost: "text-navy hover:bg-navy/5",
};

export function AdminButton({
  tone = "navy",
  busy,
  className,
  children,
  disabled,
  type = "button",
  ...rest
}: { tone?: Tone; busy?: boolean } & ComponentPropsWithoutRef<"button">) {
  return (
    <button
      type={type}
      disabled={disabled || busy}
      aria-busy={busy || undefined}
      className={cn(
        "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold",
        "transition-[background-color,border-color,color,transform] duration-[var(--motion-base)] ease-[var(--ease-premium)]",
        "focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none active:scale-[0.98]",
        "disabled:cursor-not-allowed disabled:opacity-60",
        toneClass[tone],
        className,
      )}
      {...rest}
    >
      {busy && <Spinner className="size-4" />}
      {children}
    </button>
  );
}

export function Spinner({ className }: { className?: string }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" className={cn("admin-spin size-5", className)} fill="none">
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity="0.25" strokeWidth="3" />
      <path d="M21 12a9 9 0 0 0-9-9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

/* ---------------------------------------------------------------------------
   Form fields
   --------------------------------------------------------------------------- */
const inputClass =
  "block w-full rounded-xl border bg-white px-4 py-3 text-base text-navy shadow-[inset_0_1px_2px_rgba(16,38,77,0.06)] " +
  "transition-[border-color,box-shadow] duration-[var(--motion-base)] placeholder:text-slate-text/60 " +
  "focus-visible:border-blue-bright focus-visible:ring-4 focus-visible:ring-blue-bright/20 focus-visible:outline-none " +
  "disabled:cursor-not-allowed disabled:bg-mist/70";

export function Field({
  label,
  help,
  error,
  className,
  children,
  id,
}: {
  label: string;
  help?: ReactNode;
  error?: string;
  className?: string;
  id: string;
  children: ReactNode;
}) {
  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      <label htmlFor={id} className="text-sm font-semibold text-navy">
        {label}
      </label>
      {children}
      {help && (
        <p id={`${id}-help`} className="text-xs leading-relaxed text-slate-text">
          {help}
        </p>
      )}
      {error && <FieldError id={`${id}-error`}>{error}</FieldError>}
    </div>
  );
}

export function TextField({
  label,
  help,
  error,
  className,
  value,
  onChange,
  type = "text",
  ...rest
}: {
  label: string;
  help?: string;
  error?: string;
  className?: string;
  value: string;
  onChange: (value: string) => void;
  type?: "text" | "email" | "password" | "date";
} & Omit<ComponentPropsWithoutRef<"input">, "value" | "onChange" | "type" | "className">) {
  const autoId = useId();
  const id = rest.id ?? autoId;
  const [reveal, setReveal] = useState(false);
  const isPassword = type === "password";
  return (
    <Field id={id} label={label} help={help} error={error} className={className}>
      <div className="relative">
        <input
          {...rest}
          id={id}
          type={isPassword && reveal ? "text" : type}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy(id, help, error)}
          className={cn(
            inputClass,
            isPassword && "pr-20",
            error ? "border-red-700 bg-red-50/40" : "border-line hover:border-navy/30",
          )}
        />
        {isPassword && (
          <button
            type="button"
            onClick={() => setReveal((v) => !v)}
            aria-pressed={reveal}
            aria-label={reveal ? `Hide ${label.toLowerCase()}` : `Show ${label.toLowerCase()}`}
            className="absolute top-1/2 right-2 -translate-y-1/2 rounded-lg px-3 py-1.5 text-xs font-semibold text-blue-bright hover:bg-blue-bright/5 focus-visible:ring-2 focus-visible:ring-blue-bright focus-visible:outline-none"
          >
            {reveal ? "Hide" : "Show"}
          </button>
        )}
      </div>
    </Field>
  );
}

export function SelectField({
  label,
  help,
  error,
  value,
  onChange,
  options,
  className,
  id: givenId,
}: {
  label: string;
  help?: string;
  error?: string;
  value: string;
  onChange: (value: string) => void;
  options: { value: string; label: string }[];
  className?: string;
  id?: string;
}) {
  const autoId = useId();
  const id = givenId ?? autoId;
  return (
    <Field id={id} label={label} help={help} error={error} className={className}>
      <div className="relative">
        <select
          id={id}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy(id, help, error)}
          className={cn(
            inputClass,
            "appearance-none pr-11",
            error ? "border-red-700" : "border-line hover:border-navy/30",
          )}
        >
          {options.map((option) => (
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
    </Field>
  );
}

/** Six-digit authenticator code input (numeric keypad on phones, one-time-code autofill). */
export function CodeField({
  label,
  value,
  onChange,
  error,
  help,
  recovery,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  error?: string;
  help?: string;
  recovery?: boolean;
}) {
  return (
    <TextField
      label={label}
      value={value}
      onChange={(v) => onChange(recovery ? v.slice(0, 20) : v.replace(/\D/g, "").slice(0, 6))}
      error={error}
      help={help}
      inputMode={recovery ? "text" : "numeric"}
      autoComplete="one-time-code"
      autoCapitalize="off"
      spellCheck={false}
      maxLength={recovery ? 20 : 6}
      placeholder={recovery ? "xxxx-xxxx-xxxx" : "123456"}
      className="[&_input]:font-mono [&_input]:text-lg [&_input]:tracking-[0.3em]"
      required
    />
  );
}

/* ---------------------------------------------------------------------------
   Surfaces
   --------------------------------------------------------------------------- */
export function Panel({
  title,
  description,
  actions,
  children,
  className,
}: {
  title?: string;
  description?: ReactNode;
  actions?: ReactNode;
  children?: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={cn("admin-panel rounded-[var(--radius-card)] border border-line bg-white shadow-soft", className)}
    >
      {(title || actions) && (
        <header className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-5 py-4 sm:px-6">
          <div className="min-w-0">
            {title && <h2 className="text-base font-bold text-navy">{title}</h2>}
            {description && <p className="mt-1 text-sm text-slate-text">{description}</p>}
          </div>
          {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
        </header>
      )}
      <div className="px-5 py-5 sm:px-6">{children}</div>
    </section>
  );
}

export function PageTitle({
  title,
  description,
  actions,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="admin-enter flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="font-display text-[1.75rem] font-semibold text-navy sm:text-[2rem]">{title}</h1>
        {description && <p className="mt-1.5 max-w-2xl text-sm leading-relaxed text-slate-text">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

type BadgeTone = "navy" | "gold" | "green" | "red" | "slate";
const badgeTone: Record<BadgeTone, string> = {
  navy: "bg-navy/[0.07] text-navy ring-navy/15",
  // A shade darker than gold-dark: small text on the tinted badge needs 4.5:1 (WCAG AA).
  gold: "bg-gold/[0.12] text-[#7a5c1e] ring-gold/40",
  green: "bg-emerald-50 text-emerald-800 ring-emerald-700/20",
  red: "bg-red-50 text-red-800 ring-red-700/20",
  slate: "bg-mist text-slate-text ring-line",
};

export function Badge({ tone = "navy", children }: { tone?: BadgeTone; children: ReactNode }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ring-1 ring-inset",
        badgeTone[tone],
      )}
    >
      {children}
    </span>
  );
}

export function EmptyState({
  title,
  children,
  pageHeading = false,
}: {
  title: string;
  children?: ReactNode;
  /** The title is the screen's main heading (h1), for a message shown in place of a whole screen. Same look. */
  pageHeading?: boolean;
}) {
  return (
    <div className="flex flex-col items-center rounded-xl border border-dashed border-line bg-mist/50 px-6 py-10 text-center">
      <svg
        aria-hidden="true"
        viewBox="0 0 48 48"
        className="size-10 text-gold"
        fill="none"
        stroke="currentColor"
        strokeWidth={2}
      >
        <rect x="8" y="10" width="32" height="28" rx="6" />
        <path d="M16 20h16M16 27h10" strokeLinecap="round" />
      </svg>
      {pageHeading ? (
        // Headings get the display font and tighter spacing by default; these classes keep the paragraph's look.
        <h1 className="mt-3 font-sans text-sm font-semibold tracking-normal text-pretty text-navy">{title}</h1>
      ) : (
        <p className="mt-3 text-sm font-semibold text-navy">{title}</p>
      )}
      {children && <div className="mt-1 max-w-md text-sm text-slate-text">{children}</div>}
    </div>
  );
}

export function Alert({
  tone = "error",
  title,
  children,
}: {
  tone?: "error" | "info" | "success";
  title?: string;
  children?: ReactNode;
}) {
  const styles = {
    error: "border-red-700/30 bg-red-50 text-red-800",
    info: "border-blue-bright/25 bg-blue-bright/[0.05] text-navy",
    success: "border-emerald-700/25 bg-emerald-50 text-emerald-900",
  }[tone];
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={cn("feedback-enter rounded-xl border px-4 py-3 text-sm leading-relaxed", styles)}
    >
      {title && <p className="font-semibold">{title}</p>}
      {children && <div className={cn(title && "mt-0.5")}>{children}</div>}
    </div>
  );
}

/* ---------------------------------------------------------------------------
   One-time secrets (temporary passwords, recovery codes)
   --------------------------------------------------------------------------- */
export function CopyButton({ text, label = "Copy" }: { text: string; label?: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <AdminButton
      tone="outline"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setCopied(true);
          window.setTimeout(() => setCopied(false), 2000);
        } catch {
          setCopied(false);
        }
      }}
    >
      <span aria-live="polite">{copied ? "Copied" : label}</span>
    </AdminButton>
  );
}

export function OneTimeSecret({ title, children, value }: { title: string; children: ReactNode; value: string }) {
  return (
    <div className="feedback-enter rounded-xl border border-gold/60 bg-gold/[0.07] p-4">
      <p className="text-sm font-bold text-navy">{title}</p>
      <div className="mt-1 text-sm leading-relaxed text-slate-text">{children}</div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <code className="rounded-lg border border-line bg-white px-3 py-2 font-mono text-base tracking-wider break-all text-navy select-all">
          {value}
        </code>
        <CopyButton text={value} />
      </div>
    </div>
  );
}

export function RecoveryCodeList({ codes }: { codes: string[] }) {
  return (
    <div className="feedback-enter rounded-xl border border-gold/60 bg-gold/[0.07] p-4">
      <p className="text-sm font-bold text-navy">Save your recovery codes now</p>
      <p className="mt-1 text-sm leading-relaxed text-slate-text">
        Each code works once if you lose access to your authenticator app. They will not be shown again. Store them
        somewhere safe and private (for example a password manager).
      </p>
      <ol className="mt-3 grid grid-cols-1 gap-2 font-mono text-sm text-navy sm:grid-cols-2">
        {codes.map((code) => (
          <li key={code} className="rounded-lg border border-line bg-white px-3 py-2 tracking-wider select-all">
            {code}
          </li>
        ))}
      </ol>
      <div className="mt-3">
        <CopyButton text={codes.join("\n")} label="Copy all codes" />
      </div>
    </div>
  );
}

/* ---------------------------------------------------------------------------
   Confirm dialog (native <dialog>: focus is trapped and Escape closes it)
   --------------------------------------------------------------------------- */
export function ConfirmDialog({
  open,
  title,
  children,
  confirmLabel,
  cancelLabel = "Cancel",
  tone = "navy",
  busy,
  confirmDisabled,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  children: ReactNode;
  confirmLabel: string;
  cancelLabel?: string;
  tone?: Tone;
  busy?: boolean;
  /** Until something in the dialog was filled in or ticked. */
  confirmDisabled?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);
  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onCancel();
      }}
      className="admin-dialog m-auto w-[min(32rem,calc(100vw-2rem))] rounded-[var(--radius-card)] border border-line bg-white p-0 text-navy shadow-floating backdrop:bg-navy-950/55"
    >
      <div className="p-6">
        <h2 id={titleId} className="text-lg font-bold">
          {title}
        </h2>
        <div className="mt-2 text-sm leading-relaxed text-slate-text">{children}</div>
        <div className="mt-6 flex flex-wrap justify-end gap-2">
          <AdminButton tone="outline" onClick={onCancel} disabled={busy}>
            {cancelLabel}
          </AdminButton>
          <AdminButton tone={tone} onClick={onConfirm} busy={busy} disabled={confirmDisabled}>
            {confirmLabel}
          </AdminButton>
        </div>
      </div>
    </dialog>
  );
}

/* ---------------------------------------------------------------------------
   Toasts
   --------------------------------------------------------------------------- */
type Toast = { id: number; message: string; tone: "success" | "error" };
const ToastContext = createContext<(message: string, tone?: Toast["tone"]) => void>(() => {});

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const counter = useRef(0);
  const push = useCallback((message: string, tone: Toast["tone"] = "success") => {
    counter.current += 1;
    const id = counter.current;
    setToasts((list) => [...list.slice(-2), { id, message, tone }]);
    window.setTimeout(() => setToasts((list) => list.filter((t) => t.id !== id)), 5000);
  }, []);
  const value = useMemo(() => push, [push]);
  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed right-4 bottom-28 z-50 flex w-[min(24rem,calc(100vw-2rem))] flex-col gap-2"
      >
        {toasts.map((toast) => (
          <div
            key={toast.id}
            role={toast.tone === "error" ? "alert" : "status"}
            className={cn(
              "admin-toast pointer-events-auto rounded-xl border px-4 py-3 text-sm font-medium shadow-raised",
              toast.tone === "error" ? "border-red-700/30 bg-red-50 text-red-800" : "border-line bg-navy text-white",
            )}
          >
            {toast.message}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext);
}
