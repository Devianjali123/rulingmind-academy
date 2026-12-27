-- =====================================================================
-- RULINGMIND Academy - Step 2, file 2 of 2
-- Create the local development database and restricted application user
-- ---------------------------------------------------------------------
-- File:     database/mysql/01_create_dev_database_and_user.sql
-- Target:   LOCAL MySQL 8.0.44 (development only)
-- Run as:   a MySQL administrative account (e.g. root), ONCE.
--
-- >>> PREREQUISITE: run 00_precheck.sql FIRST. <<<
-- Run this file ONLY if 00_precheck.sql reported:
--   database does not exist (0), no academy_user account on any host (0),
--   and "OK - safe to run 01_create_dev_database_and_user.sql".
-- The pre-check file does NOT stop or control this file. It only displays
-- information; you decide whether to continue.
--
-- What this file does (3 statements that change something, then
-- read-only verification):
--   1. CREATE DATABASE rulingmind_academy_dev   (utf8mb4)
--   2. CREATE USER 'academy_user'@'localhost'  (MySQL-generated password)
--   3. GRANT privileges ON rulingmind_academy_dev.* ONLY
--   4. Read-only SELECT / SHOW verification queries
--
-- SQL COMMANDS vs PRIVILEGE NAMES:
--   * SQL commands executed by this file: SELECT, SHOW, CREATE DATABASE,
--     CREATE USER, GRANT.
--   * This file does NOT execute any DROP, DELETE, TRUNCATE, ALTER or
--     RENAME command.
--   * The words DROP, DELETE and ALTER appear in the GRANT statement only
--     as PRIVILEGE NAMES: permissions given to academy_user inside
--     rulingmind_academy_dev. Granting a privilege does not run it.
--
-- STOPPING ON ERRORS:
--   * No IF NOT EXISTS is used: if the database or account already
--     exists, the CREATE command fails with an error instead of reusing
--     or changing the existing object.
--   * The script stops at the first error ONLY when run with the mysql
--     command-line client in batch mode (input redirected from this
--     file), or in MySQL Workbench with "Continue on SQL Script Error"
--     switched OFF. The interactive "source" command does NOT stop.
--
-- NO ROLLBACK:
--   * CREATE DATABASE, CREATE USER and GRANT take effect permanently the
--     moment each one completes. If a later statement fails, statements
--     that already completed are NOT undone. Example: if CREATE DATABASE
--     succeeds and CREATE USER then fails, the new empty database remains.
--     This is why 00_precheck.sql must be run and checked first.
--
-- PASSWORDS:
--   * No password and no password placeholder appears in this file.
--     MySQL generates the password itself (Part 2).
--
-- RULINGMIND Academy must NEVER share databases or credentials with
-- RULINGMIND Skills, RULINGMIND Technologies or any other project.
-- =====================================================================


-- ---------------------------------------------------------------------
-- PART 1 - Create the Academy development database
-- Fails with ERROR 1007 if the database already exists (nothing changed).
-- ---------------------------------------------------------------------
CREATE DATABASE rulingmind_academy_dev
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;


-- ---------------------------------------------------------------------
-- PART 2 - Create the restricted application account
--
-- IDENTIFIED BY RANDOM PASSWORD: the MySQL server generates a strong
-- 20-character password and returns it ONCE, as a result row with the
-- columns  user | host | generated password | auth_factor.
-- >>> Copy the generated password immediately into a password manager. <<<
-- MySQL stores only a hash and can never show it again. Never paste it
-- into chat, documents or code; it will later go only into backend/.env,
-- which is excluded from Git.
--
-- 'localhost' means this account can connect only from this computer.
-- Fails with ERROR 1396 if 'academy_user'@'localhost' already exists
-- (the existing account and its password are not changed).
-- ---------------------------------------------------------------------
CREATE USER 'academy_user'@'localhost'
  IDENTIFIED BY RANDOM PASSWORD;


-- ---------------------------------------------------------------------
-- PART 3 - Grant privileges ONLY on rulingmind_academy_dev.*
--
-- Privilege names granted (each applies ONLY inside rulingmind_academy_dev):
--   SELECT      read rows
--   INSERT      add rows
--   UPDATE      change rows
--   DELETE      remove rows (e.g. an admin deleting an enquiry)
--   CREATE      create tables (Django migrations)
--   ALTER       change table structure (Django migrations)
--   INDEX       create / remove indexes
--   REFERENCES  create foreign keys
--   DROP        remove a table when a Django migration deletes a model
--
-- NOT granted: no global (*.*) privileges, no GRANT OPTION, no
-- administrative privileges, no access to any other database.
-- ---------------------------------------------------------------------
GRANT SELECT, INSERT, UPDATE, DELETE,
      CREATE, ALTER, INDEX, REFERENCES, DROP
  ON rulingmind_academy_dev.*
  TO 'academy_user'@'localhost';

-- NOT ACTIVE - test database grant (to be reviewed and approved in Step 3).
-- pytest-django creates and removes test_rulingmind_academy_dev itself and
-- will need the same privileges on that database. This is a comment only;
-- it is not executed. Do NOT uncomment unless approved.
--
-- GRANT SELECT, INSERT, UPDATE, DELETE,
--       CREATE, ALTER, INDEX, REFERENCES, DROP
--   ON test_rulingmind_academy_dev.*
--   TO 'academy_user'@'localhost';


-- ---------------------------------------------------------------------
-- PART 4 - Verification (read-only)
-- ---------------------------------------------------------------------

-- 4.1 Database exists with utf8mb4.
--     Expected: rulingmind_academy_dev | utf8mb4 | utf8mb4_0900_ai_ci
SELECT SCHEMA_NAME                AS database_name,
       DEFAULT_CHARACTER_SET_NAME AS character_set,
       DEFAULT_COLLATION_NAME     AS collation_name
FROM information_schema.SCHEMATA
WHERE SCHEMA_NAME = 'rulingmind_academy_dev';

-- 4.2 Exactly one academy_user account exists, on host localhost, unlocked.
--     Expected: one row, academy_user | localhost | caching_sha2_password | N
SELECT User, Host, plugin AS auth_plugin, account_locked
FROM mysql.user
WHERE User = 'academy_user';

-- 4.3 The account has NO global privileges.
--     Expected: every column = 'N'
SELECT Select_priv, Insert_priv, Update_priv, Delete_priv,
       Create_priv, Drop_priv, Grant_priv, Super_priv,
       File_priv, Process_priv, Shutdown_priv, Create_user_priv
FROM mysql.user
WHERE User = 'academy_user' AND Host = 'localhost';

-- 4.4 Database-level privileges.
--     Expected: exactly one row, Db = rulingmind_academy_dev,
--     all listed privileges 'Y' except Grant_priv = 'N'
SELECT Db, Select_priv, Insert_priv, Update_priv, Delete_priv,
       Create_priv, Alter_priv, Index_priv, References_priv, Drop_priv,
       Grant_priv
FROM mysql.db
WHERE User = 'academy_user' AND Host = 'localhost';

-- 4.5 Full grant list. Expected exactly two lines:
--   GRANT USAGE ON *.* TO `academy_user`@`localhost`
--   GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, REFERENCES,
--         INDEX, ALTER ON `rulingmind_academy_dev`.* TO `academy_user`@`localhost`
-- "USAGE ON *.*" means "may log in, no privileges"; it grants nothing.
SHOW GRANTS FOR 'academy_user'@'localhost';

-- End of script.
