"use client";

import { useState, type FormEvent } from "react";

import { AdminButton, Alert, TextField } from "@/components/admin/ui";
import { adminApi, AdminApiError, type SessionResponse } from "@/lib/admin/api";

export const PASSWORD_RULES =
  "At least 12 characters. Not a common password, not only numbers, and not similar to your name or email.";

/** Change password (current + new + confirm). Server rules are authoritative. */
export function PasswordForm({
  currentLabel = "Current password",
  submitLabel = "Change password",
  onChanged,
}: {
  currentLabel?: string;
  submitLabel?: string;
  onChanged: (session: SessionResponse) => void;
}) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setFormError(null);
    if (next !== confirm) {
      setErrors({ confirm: "The two new passwords do not match." });
      return;
    }
    setErrors({});
    setBusy(true);
    try {
      const session = await adminApi<SessionResponse>("auth/password", {
        method: "POST",
        body: { currentPassword: current, newPassword: next },
      });
      setCurrent("");
      setNext("");
      setConfirm("");
      onChanged(session);
    } catch (err) {
      if (err instanceof AdminApiError && Object.keys(err.fields).length) {
        setErrors(Object.fromEntries(Object.entries(err.fields).map(([k, v]) => [k, v.join(" ")])));
      } else {
        setFormError(err instanceof AdminApiError ? err.message : "Could not change the password.");
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
      {formError && <Alert tone="error">{formError}</Alert>}
      <TextField
        label={currentLabel}
        type="password"
        value={current}
        onChange={setCurrent}
        error={errors.currentPassword}
        autoComplete="current-password"
        maxLength={1024}
        required
      />
      <TextField
        label="New password"
        type="password"
        value={next}
        onChange={setNext}
        error={errors.newPassword}
        help={PASSWORD_RULES}
        autoComplete="new-password"
        maxLength={1024}
        required
      />
      <TextField
        label="Confirm new password"
        type="password"
        value={confirm}
        onChange={setConfirm}
        error={errors.confirm}
        autoComplete="new-password"
        maxLength={1024}
        required
      />
      <AdminButton type="submit" tone="primary" busy={busy} disabled={!current || !next || !confirm}>
        {submitLabel}
      </AdminButton>
    </form>
  );
}
