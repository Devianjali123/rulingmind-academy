-- =====================================================================
-- RULINGMIND Academy - Step 3
-- Grant academy_user privileges on the AUTOMATED TEST database only
-- ---------------------------------------------------------------------
-- File:     database/mysql/02_grant_test_database.sql
-- Target:   LOCAL MySQL 8.0.44 (development only)
-- Run as:   a MySQL administrative account (e.g. root), ONCE,
--           only after this file has been reviewed and approved.
--
-- Why: pytest-django creates a temporary database named exactly
-- test_rulingmind_academy_dev, applies all migrations to it, runs the
-- tests and then removes it. academy_user needs privileges on that one
-- database name to do this. The development database is not affected.
--
-- What this file does:
--   PART 1  read-only checks (current grants; whether the test database
--           already exists)
--   PART 2  ONE GRANT statement on `test\_rulingmind\_academy\_dev`.*
--   PART 3  read-only verification
--
-- SQL COMMANDS vs PRIVILEGE NAMES:
--   * SQL commands executed: SELECT, SHOW, GRANT.
--   * This file does NOT execute any CREATE, DROP, DELETE, TRUNCATE,
--     ALTER or RENAME command, and does not create or change any user
--     or database.
--   * DROP, DELETE, CREATE and ALTER appear only as PRIVILEGE NAMES in the
--     GRANT. On this database-level grant, CREATE and DROP also allow the
--     test runner to create and remove the test database itself.
--
-- WHY THE NAME IS WRITTEN AS `test\_rulingmind\_academy\_dev`:
--   In database-level GRANT statements MySQL treats "_" as a wildcard
--   matching any single character. Escaping each "_" as "\_" (inside
--   backticks) makes the grant match ONLY the exact name
--   test_rulingmind_academy_dev.
--
-- NO ROLLBACK: a completed GRANT takes effect immediately and is not
-- undone if a later statement fails.
--
-- Not granted: no global (*.*) privileges, no GRANT OPTION, no access to
-- rulingmind_academy_dev beyond what already exists, no access to any
-- other database. No password appears in this file.
-- =====================================================================


-- ---------------------------------------------------------------------
-- PART 1 - Read-only checks (run first; review the results)
-- ---------------------------------------------------------------------

-- 1.1 Exactly one academy_user account must exist, on host localhost.
--     Expected: one row, academy_user | localhost
SELECT User AS existing_user, Host AS existing_host
FROM mysql.user
WHERE User = 'academy_user';

-- 1.2 Current grants BEFORE this script. Expected (from Step 2):
--   GRANT USAGE ON *.* TO `academy_user`@`localhost`
--   GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, REFERENCES,
--         INDEX, ALTER ON `rulingmind_academy_dev`.* TO `academy_user`@`localhost`
SHOW GRANTS FOR 'academy_user'@'localhost';

-- 1.3 The test database should NOT exist yet (the test runner creates it).
--     Expected: 0
SELECT COUNT(*) AS test_database_exists
FROM information_schema.SCHEMATA
WHERE SCHEMA_NAME = 'test_rulingmind_academy_dev';


-- ---------------------------------------------------------------------
-- PART 2 - Grant privileges ONLY on the test database name
--
-- Privilege names granted (each applies ONLY to test_rulingmind_academy_dev):
--   SELECT, INSERT, UPDATE, DELETE   read/write rows during tests
--   CREATE                           create the test database and its tables
--   ALTER, INDEX, REFERENCES         apply migrations (columns, indexes, FKs)
--   DROP                             remove the test database after tests
-- ---------------------------------------------------------------------
GRANT SELECT, INSERT, UPDATE, DELETE,
      CREATE, ALTER, INDEX, REFERENCES, DROP
  ON `test\_rulingmind\_academy\_dev`.*
  TO 'academy_user'@'localhost';


-- ---------------------------------------------------------------------
-- PART 3 - Verification (read-only)
-- ---------------------------------------------------------------------

-- 3.1 Full grant list. Expected exactly three lines:
--   GRANT USAGE ON *.* TO `academy_user`@`localhost`
--   GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, REFERENCES,
--         INDEX, ALTER ON `rulingmind_academy_dev`.* TO `academy_user`@`localhost`
--   GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, REFERENCES,
--         INDEX, ALTER ON `test\_rulingmind\_academy\_dev`.* TO `academy_user`@`localhost`
SHOW GRANTS FOR 'academy_user'@'localhost';

-- 3.2 Database-level privilege rows. Expected exactly two rows:
--   rulingmind_academy_dev  and  test\_rulingmind\_academy\_dev
--   (all listed privileges 'Y', Grant_priv 'N')
SELECT Db, Select_priv, Insert_priv, Update_priv, Delete_priv,
       Create_priv, Alter_priv, Index_priv, References_priv, Drop_priv,
       Grant_priv
FROM mysql.db
WHERE User = 'academy_user' AND Host = 'localhost'
ORDER BY Db;

-- 3.3 Still NO global privileges. Expected: every column = 'N'
SELECT Select_priv, Insert_priv, Update_priv, Delete_priv,
       Create_priv, Drop_priv, Grant_priv, Super_priv,
       File_priv, Process_priv, Shutdown_priv, Create_user_priv
FROM mysql.user
WHERE User = 'academy_user' AND Host = 'localhost';

-- End of script.
