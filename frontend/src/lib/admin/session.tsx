"use client";

import { usePathname, useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import { adminApi, lastActivity, UNAUTHORIZED_EVENT, type SessionResponse, type SessionState } from "./api";

/**
 * Admin session context. The server decides everything (Django checks the
 * session, role and MFA on every request); this context only mirrors the
 * state so the right screen is shown, and sends people to the right page.
 */

type Status = "loading" | "ready" | "error";

type SessionContextValue = {
  status: Status;
  session: SessionState;
  /** Message shown on the sign-in page (e.g. "Your session ended"). */
  notice: string | null;
  setNotice: (message: string | null) => void;
  refresh: () => Promise<SessionState>;
  apply: (next: SessionResponse | SessionState) => void;
  signOut: () => Promise<void>;
};

const SessionContext = createContext<SessionContextValue | null>(null);

const ENDED = "Your session ended. Please sign in again.";
const MFA_NOW = "Your role now requires multi-factor authentication. Please sign in again and set it up.";

function strip(next: SessionResponse | SessionState): SessionState {
  if ("csrfToken" in next) {
    const { csrfToken: _token, ...rest } = next;
    void _token;
    return rest as SessionState;
  }
  return next;
}

export function AdminSessionProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status>("loading");
  const [session, setSession] = useState<SessionState>({ state: "anonymous" });
  const [notice, setNotice] = useState<string | null>(null);
  const sessionRef = useRef(session);

  const apply = useCallback((next: SessionResponse | SessionState) => {
    const value = strip(next);
    sessionRef.current = value;
    setSession(value);
    setStatus("ready");
  }, []);

  const refresh = useCallback(async () => {
    try {
      const next = await adminApi<SessionResponse>("auth/session");
      apply(next);
      return strip(next);
    } catch {
      setStatus("error");
      return sessionRef.current;
    }
  }, [apply]);

  const signOut = useCallback(async () => {
    try {
      apply(await adminApi<SessionResponse>("auth/logout", { method: "POST" }));
    } catch {
      await refresh();
    }
  }, [apply, refresh]);

  useEffect(() => {
    // Initial load: fetch the session state from the server once on mount.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refresh();
  }, [refresh]);

  // The server ended the session (timeout, sign-out elsewhere, role change).
  useEffect(() => {
    const onUnauthorized = (event: Event) => {
      const reason = (event as CustomEvent<string | null>).detail;
      if (sessionRef.current.state === "authenticated") setNotice(reason === "mfa_now_required" ? MFA_NOW : ENDED);
      void refresh();
    };
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, [refresh]);

  // Don't leave admin data on screen after the server's idle timeout: once the
  // idle time has passed with no requests, ask the server (the check itself
  // happens after expiry, so it never extends the session).
  useEffect(() => {
    if (session.state !== "authenticated") return;
    const idleMs = session.user.session.idleTimeoutSeconds * 1000;
    const timer = window.setInterval(() => {
      const expiresAt = session.user.session.expiresAt;
      const overIdle = Date.now() - lastActivity() > idleMs + 5_000;
      const overAbsolute = expiresAt !== null && Date.now() > expiresAt * 1000 + 5_000;
      if (overIdle || overAbsolute) {
        setNotice(ENDED);
        void refresh();
      }
    }, 30_000);
    return () => window.clearInterval(timer);
  }, [session, refresh]);

  const value = useMemo(
    () => ({ status, session, notice, setNotice, refresh, apply, signOut }),
    [status, session, notice, refresh, apply, signOut],
  );
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useAdminSession() {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useAdminSession must be used inside AdminSessionProvider");
  return value;
}

/** Where a session in this state belongs. */
export function homeFor(session: SessionState): string {
  if (session.state === "anonymous") return "/admin/login";
  if (session.state !== "authenticated") return "/admin/mfa";
  return session.user.mustChangePassword ? "/admin/password" : "/admin";
}

/**
 * Keep the visitor on a page that matches their session state.
 * `allowed` lists the destinations from `homeFor` that may stay on this page.
 */
export function useSessionRoute(allowed: string[]) {
  const { status, session } = useAdminSession();
  const router = useRouter();
  const pathname = usePathname();
  const target = homeFor(session);
  const ok = status === "ready" && allowed.includes(target);

  useEffect(() => {
    if (status === "ready" && !allowed.includes(target) && pathname !== target) router.replace(target);
  }, [status, target, allowed, pathname, router]);

  return { ok, status, session };
}
