import type { ReactNode } from "react";

import { Wordmark } from "@/components/site/Wordmark";

/** Full-screen navy backdrop with a centred card for the sign-in steps. */
export function AuthFrame({
  step,
  title,
  intro,
  children,
}: {
  step?: string;
  title: string;
  intro?: ReactNode;
  children: ReactNode;
}) {
  return (
    <main
      id="main-content"
      tabIndex={-1}
      className="admin-auth relative isolate flex min-h-dvh items-center justify-center overflow-hidden px-4 py-10 outline-none"
    >
      <div aria-hidden="true" className="admin-auth-glow" />
      <div className="admin-enter relative w-full max-w-[28rem]">
        <div className="mb-6 flex items-center justify-between text-white">
          <Wordmark />
          <span className="rounded-full border border-white/20 px-3 py-1 text-[0.7rem] font-semibold tracking-[0.18em] text-gold-light uppercase">
            Admin Console
          </span>
        </div>
        <div className="rounded-[var(--radius-panel)] border border-white/10 bg-white p-6 shadow-floating sm:p-8">
          {step && <p className="text-xs font-bold tracking-[0.16em] text-gold-dark uppercase">{step}</p>}
          <h1 className="mt-1 font-display text-[1.625rem] font-semibold text-navy">{title}</h1>
          {intro && <div className="mt-2 text-sm leading-relaxed text-slate-text">{intro}</div>}
          <div className="mt-6">{children}</div>
        </div>
        <p className="mt-6 text-center text-xs leading-relaxed text-white/60">
          For authorised RULINGMIND Academy staff only. Activity is recorded in the audit log.
        </p>
      </div>
    </main>
  );
}

export function AuthLoading() {
  return (
    <main id="main-content" className="admin-auth flex min-h-dvh items-center justify-center">
      <p role="status" className="text-sm font-medium text-white/80">
        Checking your session…
      </p>
    </main>
  );
}
