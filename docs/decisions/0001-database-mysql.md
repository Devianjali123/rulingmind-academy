# 0001 — Use MySQL as the Academy database

| | |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-18 |
| Supersedes | The earlier PostgreSQL proposal in the Phase 1 foundation plan |

## Context

The Phase 1 foundation plan proposed PostgreSQL. Before anything was
installed, the project owner asked to use the MySQL server that is already
installed on the development laptop.

Facts found during a read-only inspection (no connection was made to MySQL):

- MySQL Community Server **8.0.44** is installed, running as the Windows
  service `MySQL80` on port 3306, with the MySQL command-line client available.
- InnoDB is the default engine and strict SQL mode is enabled.
- PostgreSQL is not installed.
- The laptop has about **4 GB of RAM**, so avoiding an extra database service
  matters.
- MySQL 8.0 has reached end of life; MySQL 8.4 is the current LTS release.

The Academy's planned features (enquiries, catalog, content pages, site
settings, users and later Moodle SSO) need no PostgreSQL-specific features.

## Decision

Use **MySQL** for RULINGMIND Academy:

| Item | Value |
|---|---|
| Local development | MySQL 8.0.44 (already installed) |
| Production target | MySQL 8.4 LTS, subject to hosting compatibility |
| Backend | Django 5.2 LTS + Django REST Framework |
| Python driver | `mysqlclient` |
| Development database | `rulingmind_academy_dev` |
| Test database | `test_rulingmind_academy_dev` (automatic) |
| Application user | `academy_user`, restricted to Academy databases only |
| Character set | `utf8mb4` |

## Why MySQL

1. **Already installed and running**: no new database service and no extra
   memory use on a 4 GB laptop.
2. **Fully supported by Django**: Django 5.2 LTS officially supports MySQL
   8.0.11+ including 8.4, and `mysqlclient` is the driver Django recommends.
3. **Covers all planned features**: JSON fields, unique constraints,
   transactions and full Unicode (`utf8mb4`) are all available.
4. **Widely available hosting**: MySQL is offered by almost every hosting and
   cloud provider.
5. **No effect on Moodle**: Moodle runs on its own server with its own
   database, so this choice does not constrain it.

## Isolation rules

- The Academy uses **its own databases** (`rulingmind_academy_*`) and **its own
  restricted user** (`academy_user`).
- `academy_user` has privileges only on `rulingmind_academy_dev.*` and
  `test_rulingmind_academy_dev.*`; no global privileges.
- The application never connects as `root`. The root password is never stored
  in project files.
- **RULINGMIND Academy and RULINGMIND Skills (and RULINGMIND Technologies) must
  never share databases or credentials**: no shared databases, users,
  passwords, `.env` files, cross-database queries or combined backups.
- Databases are created without `IF NOT EXISTS`, so an existing database is
  never silently reused.
- Production uses a separate MySQL user and, preferably, a separate MySQL
  server or managed instance.

## Consequences and precautions

**Positive**

- Simpler local setup and lower memory use.
- No new software to install for the database.

**Negative, and how we handle it**

| Concern | Precaution |
|---|---|
| MySQL cannot roll back schema changes (DDL) in a transaction; a failed migration can be left half-applied. | Small migrations (one logical change each); schema and data migrations kept separate; review with `sqlmigrate`; tests build a fresh database from all migrations first; back up before migrating real data; never edit applied migrations. |
| MySQL 8.0 is end of life. | Use 8.0.44 for local development only; production runs 8.4 LTS; avoid behaviour that differs between 8.0 and 8.4. |
| Default collation compares text case-insensitively. | Good for emails; store normalised lowercase values for slugs and codes. |
| Index key-length limit with `utf8mb4`. | Keep unique / indexed `CharField`s at `max_length=255` or less. |
| No PostgreSQL-only features (array fields, PostgreSQL full-text search, partial unique constraints). | Use portable Django fields only. |
| Local MySQL server may also host other projects' databases. | Separate database and restricted user per project; tooling never connects to other databases; MySQL server settings are not modified. |
| `lower_case_table_names` differs between Windows (1) and Linux (0). | Django uses lowercase table names; noted for production server setup. |

**Testing**

- Tests run against MySQL, not SQLite, to match production.
- The test runner uses only `test_rulingmind_academy_dev`, which it creates
  and drops itself.
- Test settings refuse to run against any database whose name does not start
  with `test_rulingmind_academy_`.

## Alternatives considered

- **PostgreSQL** (original plan): stronger transactional migrations, but
  requires installing and running another database service on a low-memory
  laptop. Rejected in favour of the already-installed MySQL.
- **SQLite for development**: lightest option, but behaves differently from
  the production database and would hide MySQL-specific issues. Rejected.
