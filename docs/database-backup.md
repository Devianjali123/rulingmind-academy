# Database backup and restore (MySQL, development)

This procedure backs up the development database `rulingmind_academy_dev`
before a migration phase, and restores it if needed. You type the database
password yourself when asked. It is never written into a file, a command or
this document, and nobody else needs to see it.

The project backups (`rulingmind-academy-backups\pre-phase…`) contain source
code only. They contain no database data and no `.env` file. The database
backup below is separate.

## 1. Before you start

- Close anything that is writing to the database. Stop the Django
  development server.
- Choose a folder for database backups **outside** the project folder, for
  example `C:\Users\LENOVO\Downloads\New folder\rulingmind-academy-db-backups\`.
  Never put a database backup inside the project. Never upload a backup or
  commit it to Git: it contains account emails, password hashes and MFA
  secrets.

## 2. Make a backup

Open **Command Prompt** (not PowerShell; its `>` would re-encode the file) and run:

```bat
mkdir "C:\Users\LENOVO\Downloads\New folder\rulingmind-academy-db-backups"
cd /d "C:\Users\LENOVO\Downloads\New folder\rulingmind-academy-db-backups"

"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe" -u YOUR_DB_USER -p ^
  --single-transaction --no-tablespaces --routines --triggers ^
  --set-gtid-purged=OFF --default-character-set=utf8mb4 ^
  --result-file=rulingmind_academy_dev-BEFORE-PHASE.sql rulingmind_academy_dev
```

- Replace `YOUR_DB_USER` with `root`. The website's own account (`academy_user`)
  is restricted and not meant for backups.
  `-p` with no value makes MySQL **ask** for the password.
- Replace `BEFORE-PHASE` with a label, for example `2026-12-19-pre-phase2a`.
- `--single-transaction` takes a consistent copy without locking tables.

## 3. Check the backup

```bat
dir rulingmind_academy_dev-*.sql
findstr /c:"CREATE TABLE `accounts_user`" rulingmind_academy_dev-2026-12-19-pre-phase2a.sql
findstr /c:"Dump completed" rulingmind_academy_dev-2026-12-19-pre-phase2a.sql
certutil -hashfile rulingmind_academy_dev-2026-12-19-pre-phase2a.sql SHA256 > rulingmind_academy_dev-2026-12-19-pre-phase2a.sql.sha256
```

The file must not be empty. It must contain `CREATE TABLE` lines, and its last
line must contain `Dump completed`. Keep the `.sha256` file next to the backup.

## 4. Restore (only if needed)

A restore **replaces** the current contents of the database.

1. Stop the Django development server.
2. Check the backup has not changed:
   `certutil -hashfile <file>.sql SHA256` must match the saved `.sha256`.
3. Restore into the same database:

```bat
"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u YOUR_DB_USER -p ^
  --default-character-set=utf8mb4 rulingmind_academy_dev < rulingmind_academy_dev-2026-12-19-pre-phase2a.sql
```

4. Check the result from the `backend` folder:
   `.venv\Scripts\python.exe manage.py showmigrations --settings=config.settings.dev`.
   It must match the `showmigrations-before.txt` saved for that phase.

## 5. Undoing only Phase 2A (no restore needed)

Phase 2A only **adds** tables, and they start empty. It also gives the five
role groups their new permissions. It can be undone with migrations alone, in
this order:

```bat
cd /d "C:\Users\LENOVO\Downloads\New folder\rulingmind-academy\backend"
.venv\Scripts\python.exe manage.py migrate cms zero --settings=config.settings.dev
.venv\Scripts\python.exe manage.py migrate academics zero --settings=config.settings.dev
```

Then remove `apps.academics` and `apps.cms` from `INSTALLED_APPS`, and restore
the changed files from `rulingmind-academy-backups\pre-phase2a-2026-12-19\project\`.
The automated test `apps/cms/tests/test_migrations.py` rehearses this rollback
in the test database. **This deletes any CMS content entered after Phase 2A.**
Take a backup (section 2) first if anything has been entered.

## 5a. Undoing Stage 4A-2 (form submissions table)

Stage 4A-2 replaces the two empty tables `enquiries_enquiry` and
`enquiries_contactmessage` with `enquiries_submission`. Undo it with
migrations, **only while `enquiries_submission` holds no rows** (the
migration refuses otherwise, and changes nothing):

```bat
cd /d "C:\Users\LENOVO\Downloads\New folder\rulingmind-academy\backend"
.venv\Scripts\python.exe manage.py migrate enquiries 0001 --settings=config.settings.dev
```

Then restore the changed files from
`rulingmind-academy-backups\pre-stage4a2-2026-12-21\project\`. If the table
does hold rows, do not force it: restore the database backup
`pre-stage4a2-2026-12-21` (section 4) only after deciding what to do with
those rows. The test `apps/enquiries/tests/test_database_rules.py` rehearses
this in the test database.

## 6. Rules

- Automated tests use only the protected test database
  (`test_rulingmind_academy_*`). They never touch this database.
- Never paste the database password into a chat, a file or a command line.
- Delete old backups you no longer need. They contain personal data.
