"use client";

import Link from "next/link";
import { useEffect, useRef, type ReactNode } from "react";

import { Icon } from "@/components/illustrations/Icons";
import type { FormText } from "@/content/forms";
import { cn } from "@/lib/cn";

import type { FormPhase } from "./useFormSubmission";

type Tone = "info" | "warning" | "error";

const toneClasses: Record<Tone, string> = {
  info: "border-blue-bright/25 bg-blue-bright/[0.05] text-navy",
  warning: "border-gold/60 bg-gold/[0.08] text-navy",
  error: "border-red-700/40 bg-red-50 text-red-800",
};

/** A bordered notice. `live` makes it a polite live region. */
export function Notice({
  tone = "info",
  title,
  children,
  id,
  live,
  className,
}: {
  tone?: Tone;
  title?: string;
  children?: ReactNode;
  id?: string;
  live?: boolean;
  className?: string;
}) {
  return (
    <div
      id={id}
      role={live ? (tone === "error" ? "alert" : "status") : undefined}
      className={cn(
        "feedback-enter flex items-start gap-3 rounded-xl border p-4 text-sm leading-relaxed",
        toneClasses[tone],
        className,
      )}
    >
      <Icon
        name={tone === "error" ? "help" : tone === "warning" ? "shield" : "help"}
        className={cn("mt-0.5 size-5 shrink-0", tone === "error" ? "text-red-700" : "text-gold-dark")}
      />
      <div className="min-w-0">
        {title && <p className="font-semibold">{title}</p>}
        {children && <div className={cn(title && "mt-0.5")}>{children}</div>}
      </div>
    </div>
  );
}

/** Availability banner for the loading / disabled / unavailable phases. */
export function AvailabilityNotice({ phase, states }: { phase: FormPhase; states: FormText["states"] }) {
  if (phase !== "loading" && phase !== "disabled" && phase !== "unavailable") return null;
  const state = states[phase];
  return (
    <Notice tone={phase === "loading" ? "info" : "warning"} title={state.title} live>
      {state.text || null}
    </Notice>
  );
}

/** Shown only after the backend confirmed the submission (HTTP 201). */
export function SuccessPanel({
  title,
  text,
  reference,
  againLabel,
  onAgain,
}: {
  title: string;
  text: string;
  reference: string;
  againLabel: string;
  onAgain: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  const [before, after] = text.split("{reference}");
  return (
    <div
      role="status"
      className="flex flex-col items-start gap-4 rounded-panel border border-gold/50 bg-white p-6 shadow-soft sm:p-8"
    >
      <span className="animate-entrance grid size-12 place-items-center rounded-full bg-navy text-gold-light shadow-raised ring-4 ring-gold/30">
        <Icon name="check" className="size-6" />
      </span>
      <h3 ref={heading} tabIndex={-1} className="text-2xl font-semibold outline-none">
        {title}
      </h3>
      <p className="text-slate-text">
        {before}
        <strong className="font-mono text-navy">{reference}</strong>
        {after}
      </p>
      <button
        type="button"
        onClick={onAgain}
        className="rounded-full border border-navy/20 px-5 py-2.5 text-sm font-semibold text-navy transition-colors hover:border-navy hover:bg-navy hover:text-white"
      >
        {againLabel}
      </button>
    </div>
  );
}

export function PrivacyLinkText({ privacy }: { privacy: FormText["privacy"] }) {
  return (
    <>
      {privacy.label}{" "}
      <Link href={privacy.href} className="font-semibold text-blue-bright underline underline-offset-2 hover:text-navy">
        {privacy.linkLabel}
      </Link>
      .
    </>
  );
}

export function SubmitButton({ phase, label, busyLabel }: { phase: FormPhase; label: string; busyLabel: string }) {
  const busy = phase === "submitting";
  return (
    <button
      type="submit"
      disabled={phase !== "ready" && !busy}
      aria-disabled={busy || undefined}
      className={cn(
        "inline-flex min-h-12 items-center justify-center gap-2 rounded-full bg-gold px-7 py-3 font-semibold text-navy shadow-glow-gold",
        "transition-[transform,background-color] duration-[var(--motion-base)] hover:-translate-y-0.5 hover:bg-gold-light",
        "disabled:translate-y-0 disabled:cursor-not-allowed disabled:bg-navy/10 disabled:text-slate-text disabled:shadow-none",
        busy && "cursor-wait",
      )}
    >
      {busy ? busyLabel : label}
      {!busy && <Icon name="arrow-right" className="size-4" />}
    </button>
  );
}
