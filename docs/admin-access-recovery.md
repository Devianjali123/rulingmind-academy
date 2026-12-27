# Admin Console: access and recovery

How Admin Console accounts are created, how lost access is recovered, and how
to avoid being locked out permanently. Email is not configured, so there is
no "forgot password" email. Recovery is always done by a Super Admin, or from
the server shell as a last resort.

## Rules that prevent permanent lockout

1. **Keep at least two active Super Admins.** The console refuses to demote
   or deactivate the last active Super Admin, but one person losing their
   phone and recovery codes would still need the break-glass procedure.
2. **Every admin saves their recovery codes** when they set up MFA (password
   manager or printed and locked away). Create new ones in *My account* when
   three or fewer are left.
3. **Shell access to the server is the final key.** Whoever can run
   `manage.py` on the server can always recover access. Protect that access.

## Creating the first Super Admin (once)

Run on the machine that hosts the backend (the development laptop for now):

```powershell
cd "C:\Users\LENOVO\Downloads\New folder\rulingmind-academy\backend"
.\.venv\Scripts\python.exe manage.py create_super_admin
```

The command asks for the email address, an optional name and the password
(typed twice, nothing appears on screen). It checks the password rules, never
prints the password, and gives the account staff access and the Super Admin
role. Then sign in at `/admin/login` and set up the authenticator app.

Add further admins from **Users and roles** in the console, not with this
command.

## Situation → what to do

| Situation | Fix |
|---|---|
| Forgot password | Another Super Admin: *Users and roles* → the account → **Set temporary password**. Give the temporary password privately; it must be changed at next sign-in. |
| Lost phone, still has recovery codes | Sign in, choose *Lost your phone? Use a recovery code*. Then in *My account* create new codes. For a new phone, ask a Super Admin to **Reset MFA** and set it up again at next sign-in. |
| Lost phone AND recovery codes | Another Super Admin: **Reset MFA** for the account. |
| Locked after 5 wrong passwords | Wait 15 minutes, or a Super Admin uses **Clear sign-in lockout** (or sets a temporary password, which also clears it). |
| Account deactivated by mistake | Another Super Admin: **Reactivate account**. |
| **No Super Admin can sign in at all** | Break-glass procedure below. |

## Break-glass procedure (server shell)

Use only when no Super Admin can sign in. It needs shell access to the server
and is recorded in the audit log.

```powershell
cd "C:\Users\LENOVO\Downloads\New folder\rulingmind-academy\backend"
.\.venv\Scripts\python.exe manage.py reset_admin_access --email owner@example.com --reset-mfa
```

Options (add only what is needed):

| Option | Effect |
|---|---|
| *(always)* | Sets a temporary password **you type** (hidden), forces a new password at next sign-in, clears the lockout, signs the account out everywhere |
| `--reset-mfa` | Removes the authenticator and recovery codes; MFA is set up again at next sign-in |
| `--reactivate` | Reactivates a deactivated account |
| `--grant-super-admin` | Gives the account the Super Admin role |

The command lists what it will do and asks you to type `RESET`. It only works
for existing admin (staff) accounts and never prints or logs the password.

On a Linux server the command is the same with the server's paths, for
example `python manage.py reset_admin_access --email …`.

## After any recovery

- Check the **Audit log** for anything unexpected around the time access was
  lost (filter by *Sign-in failed*, *Sign-in blocked*, *Role changed*).
- If you suspect the password or phone was stolen, also reset MFA and review
  every admin account's role and status.
