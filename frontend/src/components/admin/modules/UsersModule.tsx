"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import {
  AdminButton,
  Alert,
  Badge,
  ConfirmDialog,
  EmptyState,
  OneTimeSecret,
  PageTitle,
  Panel,
  SelectField,
  Spinner,
  TextField,
  useToast,
} from "@/components/admin/ui";
import {
  adminApi,
  AdminApiError,
  displayName,
  formatDateTime,
  type ManagedUser,
  type RoleKey,
  type RoleOption,
} from "@/lib/admin/api";
import { useAdminSession } from "@/lib/admin/session";

type ListResponse = { results: ManagedUser[]; roles: RoleOption[] };
type Secret = { email: string; password: string };

export function UsersModule() {
  const { session } = useAdminSession();
  const me = session.state === "authenticated" ? session.user : null;
  const [data, setData] = useState<ListResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [selected, setSelected] = useState<number | null>(null);
  const [secret, setSecret] = useState<Secret | null>(null);

  const load = useCallback(async () => {
    try {
      setData(await adminApi<ListResponse>("users"));
      setError(null);
    } catch (err) {
      setError(err instanceof AdminApiError ? err.message : "Could not load users.");
    }
  }, []);

  useEffect(() => {
    // Load the user list once when the module opens.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  if (!me?.permissions.manageUsers) {
    return <Alert tone="error">Only a Super Admin can manage users and roles.</Alert>;
  }

  const replace = (user: ManagedUser) =>
    setData((current) => current && { ...current, results: current.results.map((u) => (u.id === user.id ? user : u)) });
  const selectedUser = data?.results.find((u) => u.id === selected) ?? null;

  return (
    <>
      <PageTitle
        title="Users and roles"
        description="Admin accounts, their roles and sign-in security. Only Super Admins see this page."
        actions={
          <AdminButton
            tone="primary"
            onClick={() => {
              setCreating(true);
              setSelected(null);
              setSecret(null);
            }}
          >
            Add admin user
          </AdminButton>
        }
      />

      {secret && (
        <OneTimeSecret title={`Temporary password for ${secret.email}`} value={secret.password}>
          Give it to the person privately (not by public chat or email). It is shown only now. They must choose their
          own password when they sign in.{" "}
          <button type="button" className="font-semibold text-blue-bright underline" onClick={() => setSecret(null)}>
            I have passed it on
          </button>
        </OneTimeSecret>
      )}

      {creating && data && (
        <CreateUserPanel
          roles={data.roles}
          onCancel={() => setCreating(false)}
          onCreated={(user, password) => {
            setCreating(false);
            setSecret({ email: user.email, password });
            setData(
              (current) =>
                current && {
                  ...current,
                  results: [...current.results, user].sort((a, b) => a.email.localeCompare(b.email)),
                },
            );
          }}
        />
      )}

      {error && <Alert tone="error">{error}</Alert>}

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_24rem]">
        <Panel title="Admin accounts" actions={!data ? <Spinner className="text-gold" /> : undefined}>
          {data && data.results.length === 0 && <EmptyState title="No admin accounts" />}
          {data && data.results.length > 0 && (
            <ul className="-mx-5 divide-y divide-line sm:-mx-6">
              {data.results.map((user) => (
                <li key={user.id}>
                  <button
                    type="button"
                    onClick={() => {
                      setSelected(user.id);
                      setCreating(false);
                    }}
                    aria-pressed={selected === user.id}
                    className="admin-row flex w-full flex-wrap items-center gap-x-4 gap-y-2 px-5 py-3.5 text-left sm:px-6"
                  >
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-semibold text-navy">
                        {displayName(user)}{" "}
                        {user.id === me.id && <span className="text-xs font-medium text-slate-text">(you)</span>}
                      </span>
                      <span className="block truncate text-sm text-slate-text">{user.email}</span>
                    </span>
                    <span className="flex flex-wrap gap-1.5">
                      <Badge tone="navy">{user.role?.name ?? "No role"}</Badge>
                      {!user.isActive && <Badge tone="slate">Inactive</Badge>}
                      {user.mfaEnabled ? <Badge tone="green">MFA on</Badge> : <Badge tone="gold">MFA off</Badge>}
                      {user.lockedOut && <Badge tone="red">Locked</Badge>}
                      {user.mustChangePassword && <Badge tone="gold">Temporary password</Badge>}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        {selectedUser && data ? (
          <UserDetailPanel
            key={selectedUser.id}
            user={selectedUser}
            roles={data.roles}
            isSelf={selectedUser.id === me.id}
            onChange={replace}
            onSecret={(password) => setSecret({ email: selectedUser.email, password })}
            onClose={() => setSelected(null)}
          />
        ) : (
          <div className="hidden xl:block">
            <EmptyState title="Select an account">Choose an admin account to see its details and actions.</EmptyState>
          </div>
        )}
      </div>
    </>
  );
}

function CreateUserPanel({
  roles,
  onCreated,
  onCancel,
}: {
  roles: RoleOption[];
  onCreated: (user: ManagedUser, temporaryPassword: string) => void;
  onCancel: () => void;
}) {
  const [email, setEmail] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [role, setRole] = useState<RoleKey | "">("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const toast = useToast();

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      const result = await adminApi<{ user: ManagedUser; temporaryPassword: string }>("users", {
        method: "POST",
        body: { email, firstName, lastName, role },
      });
      toast(`${result.user.email} was added.`);
      onCreated(result.user, result.temporaryPassword);
    } catch (err) {
      if (err instanceof AdminApiError && Object.keys(err.fields).length) {
        setErrors(Object.fromEntries(Object.entries(err.fields).map(([k, v]) => [k, v.join(" ")])));
      } else toast(err instanceof AdminApiError ? err.message : "Could not add the user.", "error");
    } finally {
      setBusy(false);
    }
  }

  const chosen = roles.find((r) => r.key === role);
  return (
    <Panel
      title="Add admin user"
      description="A temporary password is created. The person must change it at first sign-in."
    >
      <form onSubmit={submit} className="grid gap-4 md:grid-cols-2" noValidate>
        <TextField
          label="Email address"
          type="email"
          value={email}
          onChange={setEmail}
          error={errors.email}
          autoComplete="off"
          maxLength={254}
          required
          className="md:col-span-2"
        />
        <TextField
          label="First name"
          value={firstName}
          onChange={setFirstName}
          error={errors.firstName}
          maxLength={150}
          autoComplete="off"
        />
        <TextField
          label="Last name"
          value={lastName}
          onChange={setLastName}
          error={errors.lastName}
          maxLength={150}
          autoComplete="off"
        />
        <SelectField
          label="Role"
          value={role}
          onChange={(v) => setRole(v as RoleKey)}
          error={errors.role}
          options={[{ value: "", label: "Choose a role" }, ...roles.map((r) => ({ value: r.key, label: r.name }))]}
          help={
            chosen
              ? chosen.mfaRequired
                ? "MFA is required for this role."
                : "MFA is optional for this role."
              : undefined
          }
          className="md:col-span-2"
        />
        <div className="flex flex-wrap gap-2 md:col-span-2">
          <AdminButton type="submit" tone="primary" busy={busy}>
            Add user
          </AdminButton>
          <AdminButton tone="outline" onClick={onCancel} disabled={busy}>
            Cancel
          </AdminButton>
        </div>
      </form>
    </Panel>
  );
}

type Pending = { kind: "role" | "deactivate" | "reactivate" | "reset-password" | "reset-mfa"; role?: RoleKey };

function UserDetailPanel({
  user,
  roles,
  isSelf,
  onChange,
  onSecret,
  onClose,
}: {
  user: ManagedUser;
  roles: RoleOption[];
  isSelf: boolean;
  onChange: (user: ManagedUser) => void;
  onSecret: (password: string) => void;
  onClose: () => void;
}) {
  const [role, setRole] = useState<RoleKey | "">(user.role?.key ?? "");
  const [firstName, setFirstName] = useState(user.firstName);
  const [lastName, setLastName] = useState(user.lastName);
  const [pending, setPending] = useState<Pending | null>(null);
  const [busy, setBusy] = useState(false);
  const toast = useToast();

  async function run(label: string, call: () => Promise<{ user: ManagedUser; temporaryPassword?: string }>) {
    setBusy(true);
    try {
      const result = await call();
      onChange(result.user);
      if (result.temporaryPassword) onSecret(result.temporaryPassword);
      toast(label);
    } catch (err) {
      toast(err instanceof AdminApiError ? err.message : "That did not work. Please try again.", "error");
    } finally {
      setBusy(false);
      setPending(null);
    }
  }

  const patch = (body: Record<string, unknown>) => () =>
    adminApi<{ user: ManagedUser }>(`users/${user.id}`, { method: "PATCH", body });
  const post = (action: string) => () =>
    adminApi<{ user: ManagedUser; temporaryPassword?: string }>(`users/${user.id}/${action}`, { method: "POST" });

  const confirmText: Record<Pending["kind"], { title: string; body: string; label: string; tone: "navy" | "danger" }> =
    {
      role: {
        title: "Change role?",
        body: `${user.email} will become ${roles.find((r) => r.key === pending?.role)?.name ?? ""}. They will be signed out everywhere.`,
        label: "Change role",
        tone: "navy",
      },
      deactivate: {
        title: "Deactivate account?",
        body: `${user.email} will be signed out and unable to sign in until reactivated.`,
        label: "Deactivate",
        tone: "danger",
      },
      reactivate: {
        title: "Reactivate account?",
        body: `${user.email} will be able to sign in again.`,
        label: "Reactivate",
        tone: "navy",
      },
      "reset-password": {
        title: "Set a temporary password?",
        body: `${user.email} will be signed out, their current password will stop working, and they must choose a new one at next sign-in. The temporary password is shown once.`,
        label: "Set temporary password",
        tone: "danger",
      },
      "reset-mfa": {
        title: "Reset MFA?",
        body: `${user.email}'s authenticator and recovery codes will be removed and they will be signed out. Their role decides whether they must set MFA up again.`,
        label: "Reset MFA",
        tone: "danger",
      },
    };

  const confirm = () => {
    if (!pending) return;
    if (pending.kind === "role") void run("Role changed.", patch({ role: pending.role }));
    if (pending.kind === "deactivate") void run("Account deactivated.", patch({ isActive: false }));
    if (pending.kind === "reactivate") void run("Account reactivated.", patch({ isActive: true }));
    if (pending.kind === "reset-password") void run("Temporary password set.", post("reset-password"));
    if (pending.kind === "reset-mfa") void run("MFA reset.", post("reset-mfa"));
  };

  const dialog = pending ? confirmText[pending.kind] : null;
  const namesChanged = firstName.trim() !== user.firstName || lastName.trim() !== user.lastName;

  return (
    <Panel
      title={displayName(user)}
      description={user.email}
      className="xl:sticky xl:top-24 xl:self-start"
      actions={
        <AdminButton tone="ghost" onClick={onClose} aria-label="Close details">
          Close
        </AdminButton>
      }
    >
      <dl className="grid grid-cols-2 gap-3 text-sm">
        <Detail label="Status" value={user.isActive ? "Active" : "Inactive"} />
        <Detail label="MFA" value={user.mfaEnabled ? "On" : "Off"} />
        <Detail label="Last sign-in" value={formatDateTime(user.lastLogin)} />
        <Detail label="Added" value={formatDateTime(user.dateJoined)} />
      </dl>

      {isSelf && (
        <div className="mt-4">
          <Alert tone="info">
            This is your account. Change your own password and MFA in My account. Another Super Admin must change your
            role or status.
          </Alert>
        </div>
      )}

      <div className="mt-5 flex flex-col gap-4 border-t border-line pt-5">
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-1">
          <TextField label="First name" value={firstName} onChange={setFirstName} maxLength={150} />
          <TextField label="Last name" value={lastName} onChange={setLastName} maxLength={150} />
        </div>
        <AdminButton
          tone="outline"
          disabled={!namesChanged}
          busy={busy && !pending}
          onClick={() => void run("Name saved.", patch({ firstName, lastName }))}
        >
          Save name
        </AdminButton>
      </div>

      {!isSelf && (
        <div className="mt-5 flex flex-col gap-4 border-t border-line pt-5">
          <SelectField
            label="Role"
            value={role}
            onChange={(v) => setRole(v as RoleKey)}
            options={[
              ...(user.role ? [] : [{ value: "", label: "No role" }]),
              ...roles.map((r) => ({ value: r.key, label: r.name })),
            ]}
          />
          <AdminButton
            tone="navy"
            disabled={!role || role === user.role?.key}
            onClick={() => setPending({ kind: "role", role: role as RoleKey })}
          >
            Change role
          </AdminButton>
          <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-1">
            <AdminButton tone="outline" onClick={() => setPending({ kind: "reset-password" })}>
              Set temporary password
            </AdminButton>
            <AdminButton tone="outline" disabled={!user.mfaEnabled} onClick={() => setPending({ kind: "reset-mfa" })}>
              Reset MFA
            </AdminButton>
            {user.lockedOut && (
              <AdminButton
                tone="outline"
                busy={busy}
                onClick={() => void run("Lockout cleared.", post("clear-lockout"))}
              >
                Clear sign-in lockout
              </AdminButton>
            )}
            {user.isActive ? (
              <AdminButton tone="danger" onClick={() => setPending({ kind: "deactivate" })}>
                Deactivate account
              </AdminButton>
            ) : (
              <AdminButton tone="navy" onClick={() => setPending({ kind: "reactivate" })}>
                Reactivate account
              </AdminButton>
            )}
          </div>
        </div>
      )}

      <ConfirmDialog
        open={!!dialog}
        title={dialog?.title ?? ""}
        confirmLabel={dialog?.label ?? "Confirm"}
        tone={dialog?.tone}
        busy={busy}
        onConfirm={confirm}
        onCancel={() => setPending(null)}
      >
        {dialog?.body}
      </ConfirmDialog>
    </Panel>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-mist px-3 py-2">
      <dt className="text-xs font-semibold text-slate-text">{label}</dt>
      <dd className="mt-0.5 font-semibold text-navy">{value}</dd>
    </div>
  );
}
