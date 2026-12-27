"use client";

import { useRouter } from "next/navigation";

import { AuthFrame, AuthLoading } from "@/components/admin/AuthFrame";
import { PasswordForm } from "@/components/admin/PasswordForm";
import { AdminButton } from "@/components/admin/ui";
import { homeFor, useAdminSession, useSessionRoute } from "@/lib/admin/session";

const ALLOWED = ["/admin/password"];

/** Forced password change after a temporary password was set. */
export function PasswordScreen() {
  const { ok } = useSessionRoute(ALLOWED);
  const { apply, signOut } = useAdminSession();
  const router = useRouter();
  if (!ok) return <AuthLoading />;

  return (
    <AuthFrame
      step="Before you continue"
      title="Choose a new password"
      intro="You signed in with a temporary password. Choose your own password to continue. Your other sessions will be signed out."
    >
      <PasswordForm
        currentLabel="Temporary password"
        submitLabel="Save password and continue"
        onChanged={(next) => {
          apply(next);
          router.replace(homeFor(next));
        }}
      />
      <AdminButton tone="ghost" className="mt-3 w-full" onClick={() => void signOut()}>
        Sign out
      </AdminButton>
    </AuthFrame>
  );
}
