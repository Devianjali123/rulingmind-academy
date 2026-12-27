-- =====================================================================
-- RULINGMIND Academy - Step 2, file 1 of 2
-- PRE-CHECK (read-only)
-- ---------------------------------------------------------------------
-- File:     database/mysql/00_precheck.sql
-- Target:   LOCAL MySQL 8.0.44 (development only)
-- Run as:   a MySQL administrative account (e.g. root)
--
-- >>> RUN THIS FILE FIRST. <<<
--
-- It contains ONLY SELECT queries. It creates, changes and removes
-- nothing, and it is safe to run as many times as you like.
--
-- Proceed to 01_create_dev_database_and_user.sql ONLY IF:
--   * Query 1 returns  0   (the database rulingmind_academy_dev does not exist)
--   * Query 2 returns  0   (no account named academy_user exists on ANY host)
--   * Query 3 returns  no rows
--   * Query 4 returns  OK - safe to run 01_create_dev_database_and_user.sql
--
-- If any result differs: STOP. Do not run the creation script. Report the
-- results first.
--
-- IMPORTANT: these queries only DISPLAY information. They cannot stop or
-- control any other script. The decision to continue is yours, made by
-- reading the results.
-- =====================================================================


-- ---------------------------------------------------------------------
-- Query 1 - Does the Academy development database already exist?
-- Expected: 0
-- ---------------------------------------------------------------------
SELECT COUNT(*) AS academy_database_exists
FROM information_schema.SCHEMATA
WHERE SCHEMA_NAME = 'rulingmind_academy_dev';


-- ---------------------------------------------------------------------
-- Query 2 - Does ANY account named academy_user exist, on ANY host?
-- (MySQL accounts are user@host pairs, e.g. academy_user@localhost and
-- academy_user@% are two different accounts. This counts all of them.)
-- Expected: 0
-- ---------------------------------------------------------------------
SELECT COUNT(*) AS academy_user_accounts_on_any_host
FROM mysql.user
WHERE User = 'academy_user';


-- ---------------------------------------------------------------------
-- Query 3 - Exact host value(s) of any existing academy_user account.
-- Expected: no rows ("Empty set").
-- If rows appear, they show exactly which academy_user@host accounts
-- already exist and whether they are locked.
-- ---------------------------------------------------------------------
SELECT User           AS existing_user,
       Host           AS existing_host,
       account_locked AS is_locked
FROM mysql.user
WHERE User = 'academy_user'
ORDER BY Host;


-- ---------------------------------------------------------------------
-- Query 4 - Overall result.
-- Expected: OK - safe to run 01_create_dev_database_and_user.sql
-- ---------------------------------------------------------------------
SELECT CASE
         WHEN (SELECT COUNT(*) FROM information_schema.SCHEMATA
               WHERE SCHEMA_NAME = 'rulingmind_academy_dev') = 0
          AND (SELECT COUNT(*) FROM mysql.user
               WHERE User = 'academy_user') = 0
         THEN 'OK - safe to run 01_create_dev_database_and_user.sql'
         ELSE 'STOP - database or academy_user already exists - do NOT run 01'
       END AS precheck_result;

-- End of pre-check. Nothing was changed.
