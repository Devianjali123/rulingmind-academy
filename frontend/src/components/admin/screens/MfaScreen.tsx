"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { AuthFrame, AuthLoading } from "@/components/admin/AuthFrame";
import { MfaEnrolment } from "@/components/admin/MfaEnrolment";
import { AdminButton, Alert, CodeField } from "@/components/admin/ui";
import { adminApi, AdminApiError, type SessionResponse } from "@/lib/admin/api";
import { homeFor, useAdminSession, useSessionRoute } from "@/lib/admin/session";

const ALLOWED = ["/admin/mfa"];

export function MfaScreen() {
  const { ok, session } = useSessionRoute(ALLOWED);
  const { apply, setNotice, refresh, signOut } = useAdminSession();
  const router = useRouter();
  const [method, setMethod] = useState<"totp" | "recovery">("totp");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!ok || session.state === "anonymous" || session.state === "authenticated") return <AuthLoading />;

  const restart = async (message: string) => {
    setNotice(message);
    await refresh();
  };

  const finish = (next: SessionResponse) => {
    apply(next);
    router.replace(homeFor(next));
  };

  if (session.state === "mfa_setup_required") {
    return (
      <AuthFrame
        step="Step 2 of 2"
        title="Set up multi-factor authentication"
        intro={
          <>
            Your role requires a second step at sign-in. Signing in as{" "}
            <strong className="text-navy">{session.pending.email}</strong>.
          </>
        }
      >
        <MfaEnrolment
          onComplete={(next) => finish(next)}
          onAttemptsExceeded={() => void restart("Too many incorrect codes. Please sign in again.")}
        />
        <AdminButton tone="ghost" className="mt-3 w-full" onClick={() => void signOut()}>
          Cancel and sign out
        </AdminButton>
      </AuthFrame>
    );
  }

  async function verify(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      finish(await adminApi<SessionResponse>("auth/mfa/verify", { method: "POST", body: { code, method } }));
    } catch (err) {
      setCode("");
      if (err instanceof AdminApiError && (err.code === "mfa_attempts_exceeded" || err.code === "login_expired")) {
        await restart(err.message);
        return;
      }
      setError(
        err instanceof AdminApiError
          ? `${err.message}${err.attemptsLeft ? ` Attempts left: ${err.attemptsLeft}.` : ""}`
          : "Could not check the code.",
      );
    } finally {
      setBusy(false);
    }
  }

  const recovery = method === "recovery";
  return (
    <AuthFrame
      step="Step 2 of 2"
      title={recovery ? "Use a recovery code" : "Enter your code"}
      intro={
        recovery
          ? "Enter one of the recovery codes you saved when you set up MFA. Each code works once."
          : "Open your authenticator app and enter the 6-digit code for RULINGMIND Academy."
      }
    >
      <form onSubmit={verify} className="flex flex-col gap-4" noValidate>
        {error && <Alert tone="error">{error}</Alert>}
        <CodeField
          key={method}
          label={recovery ? "Recovery code" : "6-digit code"}
          value={code}
          onChange={setCode}
          recovery={recovery}
        />
        <AdminButton
          type="submit"
          tone="primary"
          busy={busy}
          disabled={recovery ? code.length < 12 : code.length !== 6}
        >
          Verify and sign in
        </AdminButton>
        <button
          type="button"
          onClick={() => {
            setMethod(recovery ? "totp" : "recovery");
            setCode("");
            setError(null);
          }}
          className="text-sm font-semibold text-blue-bright hover:underline focus-visible:underline focus-visible:outline-none"
        >
          {recovery ? "Use my authenticator app instead" : "Lost your phone? Use a recovery code"}
        </button>
        <AdminButton tone="ghost" onClick={() => void signOut()}>
          Cancel and sign out
        </AdminButton>
      </form>
    </AuthFrame>
  );
}
