"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { AuthFrame, AuthLoading } from "@/components/admin/AuthFrame";
import { AdminButton, Alert, TextField } from "@/components/admin/ui";
import { adminApi, AdminApiError, type SessionResponse } from "@/lib/admin/api";
import { homeFor, useAdminSession, useSessionRoute } from "@/lib/admin/session";

const ALLOWED = ["/admin/login"];

export function LoginScreen() {
  const { ok, status } = useSessionRoute(ALLOWED);
  const { apply, notice, setNotice, refresh } = useAdminSession();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (status === "error") {
    return (
      <AuthFrame title="Admin Console unavailable">
        <Alert tone="error" title="The server could not be reached.">
          Please try again in a moment.
        </Alert>
        <AdminButton className="mt-4 w-full" onClick={() => void refresh()}>
          Try again
        </AdminButton>
      </AuthFrame>
    );
  }
  if (!ok) return <AuthLoading />;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const next = await adminApi<SessionResponse>("auth/login", { method: "POST", body: { email, password } });
      setPassword("");
      apply(next);
      router.replace(homeFor(next));
    } catch (err) {
      setPassword("");
      setError(err instanceof AdminApiError ? err.message : "Sign-in failed. Please try again.");
      if (err instanceof AdminApiError && err.code === "csrf_failed") await refresh();
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthFrame step="Step 1 of 2" title="Sign in" intro="Use your RULINGMIND Academy admin account.">
      <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
        {notice && <Alert tone="info">{notice}</Alert>}
        {error && <Alert tone="error">{error}</Alert>}
        <TextField
          label="Email address"
          type="email"
          value={email}
          onChange={setEmail}
          autoComplete="username"
          inputMode="email"
          autoCapitalize="off"
          spellCheck={false}
          maxLength={254}
          required
          autoFocus
        />
        <TextField
          label="Password"
          type="password"
          value={password}
          onChange={setPassword}
          autoComplete="current-password"
          maxLength={1024}
          required
        />
        <AdminButton type="submit" tone="primary" busy={busy} className="mt-2 w-full" disabled={!email || !password}>
          Continue
        </AdminButton>
        <p className="text-xs leading-relaxed text-slate-text">
          Forgotten your password? Ask a Super Admin to set a temporary one for you. Five failed attempts lock the
          account for 15 minutes.
        </p>
      </form>
    </AuthFrame>
  );
}
