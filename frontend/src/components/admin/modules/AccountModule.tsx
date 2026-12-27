"use client";

import { useState, type FormEvent } from "react";

import { MfaEnrolment } from "@/components/admin/MfaEnrolment";
import { PasswordForm } from "@/components/admin/PasswordForm";
import {
  AdminButton,
  Alert,
  Badge,
  CodeField,
  PageTitle,
  Panel,
  RecoveryCodeList,
  TextField,
  useToast,
} from "@/components/admin/ui";
import { adminApi, AdminApiError, formatDateTime, type SessionResponse } from "@/lib/admin/api";
import { useAdminSession } from "@/lib/admin/session";

export function AccountModule() {
  const { session, apply } = useAdminSession();
  const toast = useToast();
  if (session.state !== "authenticated") return null;
  const user = session.user;

  return (
    <>
      <PageTitle title="My account" description="Your profile, password and sign-in security." />
      <div className="grid gap-6 lg:grid-cols-2">
        <ProfilePanel
          key={`${user.firstName}|${user.lastName}`}
          firstName={user.firstName}
          lastName={user.lastName}
          email={user.email}
          onSaved={(next) => {
            apply(next);
            toast("Profile saved.");
          }}
        />
        <Panel
          title="Session"
          description="Sessions end after 30 minutes without activity, and always 8 hours after sign-in."
        >
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            <div className="rounded-xl bg-mist px-3 py-2">
              <dt className="text-xs font-semibold text-slate-text">Role</dt>
              <dd className="mt-0.5 font-semibold text-navy">{user.role?.name}</dd>
            </div>
            <div className="rounded-xl bg-mist px-3 py-2">
              <dt className="text-xs font-semibold text-slate-text">This session ends by</dt>
              <dd className="mt-0.5 font-semibold text-navy">{formatDateTime(user.session.expiresAt)}</dd>
            </div>
            <div className="rounded-xl bg-mist px-3 py-2 sm:col-span-2">
              <dt className="text-xs font-semibold text-slate-text">Password last changed</dt>
              <dd className="mt-0.5 font-semibold text-navy">{formatDateTime(user.passwordChangedAt)}</dd>
            </div>
          </dl>
        </Panel>
        <Panel title="Change password" description="Your other sessions will be signed out.">
          <PasswordForm
            onChanged={(next) => {
              apply(next);
              toast("Password changed.");
            }}
          />
        </Panel>
        <MfaPanel />
      </div>
    </>
  );
}

function ProfilePanel({
  firstName: initialFirst,
  lastName: initialLast,
  email,
  onSaved,
}: {
  firstName: string;
  lastName: string;
  email: string;
  onSaved: (s: SessionResponse) => void;
}) {
  const [firstName, setFirstName] = useState(initialFirst);
  const [lastName, setLastName] = useState(initialLast);
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      onSaved(await adminApi<SessionResponse>("account/profile", { method: "PATCH", body: { firstName, lastName } }));
    } catch (err) {
      if (err instanceof AdminApiError)
        setErrors(Object.fromEntries(Object.entries(err.fields).map(([k, v]) => [k, v.join(" ")])));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Panel title="Profile" description={`Signed in as ${email}. Only a Super Admin can change the email address.`}>
      <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
        <TextField
          label="First name"
          value={firstName}
          onChange={setFirstName}
          error={errors.firstName}
          maxLength={150}
          autoComplete="given-name"
        />
        <TextField
          label="Last name"
          value={lastName}
          onChange={setLastName}
          error={errors.lastName}
          maxLength={150}
          autoComplete="family-name"
        />
        <AdminButton
          type="submit"
          tone="navy"
          busy={busy}
          disabled={firstName === initialFirst && lastName === initialLast}
        >
          Save profile
        </AdminButton>
      </form>
    </Panel>
  );
}

function MfaPanel() {
  const { session, apply } = useAdminSession();
  const toast = useToast();
  const [mode, setMode] = useState<"idle" | "enrol" | "codes" | "disable">("idle");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [codes, setCodes] = useState<string[] | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  if (session.state !== "authenticated") return null;
  const user = session.user;

  const reset = () => {
    setMode("idle");
    setPassword("");
    setCode("");
    setErrors({});
  };

  async function regenerate(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      const result = await adminApi<SessionResponse & { recoveryCodes: string[] }>("account/recovery-codes", {
        method: "POST",
        body: { password },
      });
      setCodes(result.recoveryCodes);
      apply(result);
      reset();
      toast("New recovery codes created. The old ones no longer work.");
    } catch (err) {
      if (err instanceof AdminApiError)
        setErrors(Object.fromEntries(Object.entries(err.fields).map(([k, v]) => [k, v.join(" ")])));
    } finally {
      setBusy(false);
    }
  }

  async function disable(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      apply(await adminApi<SessionResponse>("account/mfa/disable", { method: "POST", body: { password, code } }));
      reset();
      setCodes(null);
      toast("MFA turned off.");
    } catch (err) {
      if (err instanceof AdminApiError) {
        const fields = Object.fromEntries(Object.entries(err.fields).map(([k, v]) => [k, v.join(" ")]));
        setErrors(Object.keys(fields).length ? fields : { form: err.message });
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <Panel
      title="Multi-factor authentication"
      description={user.mfaRequired ? "Required for your role." : "Optional for your role, but strongly recommended."}
      actions={user.mfaEnabled ? <Badge tone="green">On</Badge> : <Badge tone="gold">Off</Badge>}
    >
      <div className="flex flex-col gap-4">
        {codes && <RecoveryCodeList codes={codes} />}

        {!user.mfaEnabled && mode !== "enrol" && (
          <AdminButton tone="primary" onClick={() => setMode("enrol")}>
            Set up authenticator app
          </AdminButton>
        )}
        {!user.mfaEnabled && mode === "enrol" && (
          <MfaEnrolment
            onComplete={(next) => {
              apply(next);
              reset();
              toast("MFA is on. Your other sessions were signed out.");
            }}
          />
        )}

        {user.mfaEnabled && mode === "idle" && (
          <>
            <p className="text-sm text-slate-text">
              {user.recoveryCodesRemaining} unused recovery code{user.recoveryCodesRemaining === 1 ? "" : "s"}.
            </p>
            <div className="flex flex-wrap gap-2">
              <AdminButton tone="outline" onClick={() => setMode("codes")}>
                Create new recovery codes
              </AdminButton>
              {!user.mfaRequired && (
                <AdminButton tone="danger" onClick={() => setMode("disable")}>
                  Turn off MFA
                </AdminButton>
              )}
            </div>
          </>
        )}

        {mode === "codes" && (
          <form onSubmit={regenerate} className="flex flex-col gap-4" noValidate>
            <p className="text-sm text-slate-text">
              Your current recovery codes will stop working. Confirm with your password.
            </p>
            <TextField
              label="Password"
              type="password"
              value={password}
              onChange={setPassword}
              error={errors.password}
              autoComplete="current-password"
              required
            />
            <div className="flex flex-wrap gap-2">
              <AdminButton type="submit" tone="navy" busy={busy} disabled={!password}>
                Create new codes
              </AdminButton>
              <AdminButton tone="outline" onClick={reset}>
                Cancel
              </AdminButton>
            </div>
          </form>
        )}

        {mode === "disable" && (
          <form onSubmit={disable} className="flex flex-col gap-4" noValidate>
            {errors.form && <Alert tone="error">{errors.form}</Alert>}
            <TextField
              label="Password"
              type="password"
              value={password}
              onChange={setPassword}
              error={errors.password}
              autoComplete="current-password"
              required
            />
            <CodeField label="6-digit code from your app" value={code} onChange={setCode} error={errors.code} />
            <div className="flex flex-wrap gap-2">
              <AdminButton type="submit" tone="danger" busy={busy} disabled={!password || code.length !== 6}>
                Turn off MFA
              </AdminButton>
              <AdminButton tone="outline" onClick={reset}>
                Cancel
              </AdminButton>
            </div>
          </form>
        )}
      </div>
    </Panel>
  );
}
