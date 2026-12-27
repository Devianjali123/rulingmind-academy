# RULINGMIND Academy: MySQL setup scripts

These scripts set up the **local development** database only. They are run
manually by the project owner as a MySQL administrator (e.g. `root`). The
application itself never uses `root`.

| Order | Script | Changes anything? | Purpose |
|---|---|---|---|
| 1 | `00_precheck.sql` | **No**: read-only `SELECT`s | Shows whether `rulingmind_academy_dev` or any `academy_user` account (on any host) already exists |
| 2 | `01_create_dev_database_and_user.sql` | **Yes**: run once | Creates `rulingmind_academy_dev` (utf8mb4), creates `'academy_user'@'localhost'` with a MySQL-generated password, grants privileges on `rulingmind_academy_dev.*` only |
| 3 | `02_grant_test_database.sql` | **Yes**: run once (Step 3) | Grants the same privileges on the exact name `` `test\_rulingmind\_academy\_dev`.* `` so automated tests can create and remove their temporary database |

> **Status:** all three scripts have been run successfully by the project
> owner. Do not run them again.

Rules:

- No real password and no password placeholder is stored in these files.
- Neither file executes `DROP`, `DELETE`, `TRUNCATE`, `ALTER` or `RENAME`.
  `DROP`, `DELETE` and `ALTER` appear in `01` only as **privilege names**
  inside the `GRANT` statement.
- The Academy never shares databases or credentials with RULINGMIND Skills,
  RULINGMIND Technologies or any other project.

---

## Two-step procedure

### Step A: run the pre-check (`00_precheck.sql`)

Command line (PowerShell):

```powershell
cd "C:\Users\LENOVO\Downloads\New folder\rulingmind-academy"
cmd /c "mysql -u root -p -t < database\mysql\00_precheck.sql"
```

MySQL Workbench: connect to **Local instance MySQL80** as `root`, open
`database\mysql\00_precheck.sql` (**File → Open SQL Script…**) and run it with
**Execute All** (lightning bolt, `Ctrl+Shift+Enter`).

**Proceed to Step B only if all of these are true:**

| Query | Required result |
|---|---|
| 1 `academy_database_exists` | `0` |
| 2 `academy_user_accounts_on_any_host` | `0` |
| 3 existing host values | no rows (`Empty set`) |
| 4 `precheck_result` | `OK - safe to run 01_create_dev_database_and_user.sql` |

If anything else appears, **stop** and report the results. Do not run `01`.

> The pre-check only **displays** information. It cannot stop or control
> `01`; the decision to continue is yours.

### Step B: run the creation script (`01_create_dev_database_and_user.sql`)

Run it **once**, and only immediately after a clean pre-check.

Command line (recommended):

```powershell
cmd /c "mysql -u root -p -t < database\mysql\01_create_dev_database_and_user.sql"
```

MySQL Workbench:

1. **Edit → Preferences → SQL Editor** → make sure
   **"Continue on SQL Script Error"** is **unchecked**.
2. Open `database\mysql\01_create_dev_database_and_user.sql` and run
   **Execute All**.

Notes:

- `-p` makes MySQL **prompt** for the root password; it is not saved.
- `-t` prints results as tables.
- `cmd /c "... < file"` feeds the file to MySQL unchanged; PowerShell's own
  pipe can alter text encoding.
- In this batch mode the client **stops at the first error**. Do **not** use
  `source` inside an interactive `mysql>` session: it continues after errors.

### Reading the results of Step B

1. **`CREATE USER` result**: one row `user | host | generated password |
   auth_factor`. **Copy the generated password immediately** into a password
   manager. MySQL shows it only once. Make sure your screen is not being
   shared. Never paste it into chat, documents or code.
2. **Verification queries** (Part 4 of the script) should match the
   "Expected" comments.

### If Step B fails part-way

`CREATE DATABASE`, `CREATE USER` and `GRANT` take effect permanently as soon as
each completes. **Statements that already completed are not rolled back** when
a later statement fails. For example, if the database is created and the user
creation then fails, the new empty database remains. Do not try to repair it
yourself; report the exact error message and the pre-check results.

---

## Changing to a password you choose (optional)

The MySQL-generated password is the safest option because it is never typed
or stored anywhere. To replace it with your own, use `mysqladmin`, which
**prompts** for the new password so it never appears in a command, a file or
any history:

```powershell
mysqladmin -u academy_user -p password
```

1. First prompt `Enter password:` → the **current** (generated) password.
2. Then `New password:` and `Confirm new password:` → your new password.

Guidelines:

- At least 16 characters, unique to this project. Never reuse the
  RULINGMIND Skills password or the MySQL root password.
- Store it only in a password manager and, later, in `backend/.env`
  (excluded by `.gitignore`).
- Avoid typing passwords in MySQL Workbench's SQL editor: its SQL history
  can save statements.
- If the generated password is lost, a MySQL administrator can issue a new
  random one with `ALTER USER ... IDENTIFIED BY RANDOM PASSWORD` for the
  `'academy_user'@'localhost'` account.

---

## Testing the restricted login

```powershell
mysql -u academy_user -p
```

```sql
SHOW DATABASES;
-- Expected: information_schema, performance_schema, rulingmind_academy_dev
-- (no other project databases visible)

SELECT CURRENT_USER();
-- Expected: academy_user@localhost

exit
```

If any other project's database appears in `SHOW DATABASES`, stop. The grants
are wrong.
