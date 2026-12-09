# PostgreSQL pack

Applies when the inventory prints `pack postgresql`. It adds the checks `P01` to `P09` of
`checks.tsv` and says how to verify the generic checks in PostgreSQL. Every item cites the
PostgreSQL documentation (current version, read 2026-12-09); quotes are in
[`../sources.json`](../sources.json).

## Verifying the generic checks

| Check | In PostgreSQL |
|---|---|
| B02 | `ENABLE ROW LEVEL SECURITY` and a policy on every owned table, or an application-layer rule the repo records; with row security on and no policy, nothing is visible (default deny, 5.10). |
| B03 | a test that sets tenant A's context and reads tenant B's rows through the real request role, over a reused connection. |
| B06 | `NOT NULL`, `UNIQUE`, `CHECK`, foreign keys (5.5); multi-step writes inside one transaction (3.4). |
| B07 | migration files in the repo, applied by a tool, reviewed like code. |
| B08 | `pg_dump` / `pg_restore` or base backups with WAL archiving (25); a restore run into a separate database on a schedule. |
| B11 | a down migration, or an expand/contract sequence so the previous release still runs on the new schema; `ALTER TABLE ... ADD CONSTRAINT ... NOT VALID` then `VALIDATE CONSTRAINT` splits a constraint over existing rows into two steps. |
| D05 | the purge is a scheduled `DELETE` (a job or an extension such as `pg_cron`); `deleted_at` alone is not erasure. |
| D06 | column encryption in the application or `pgcrypto`; keys outside the database. |

## Traps

- **P01 Superuser and BYPASSRLS** (5.10): "Superusers and roles with the BYPASSRLS
  attribute always bypass the row security system". Check the deployed request role's
  `rolsuper` and `rolbypassrls` in `pg_roles`, not only the config.
- **P02 Table owners** (5.10): owners bypass row security unless `ALTER TABLE ... FORCE ROW
  LEVEL SECURITY`. A request role that owns the tables reads every tenant.
- **P03 Policies per command** (CREATE POLICY): a policy applies to `ALL` or to one of
  `SELECT`, `INSERT`, `UPDATE`, `DELETE`; `USING` filters existing rows, `WITH CHECK` the
  rows written. A `SELECT`-only policy leaves the other commands to other policies or to
  default deny.
- **P04 SECURITY DEFINER functions** (CREATE FUNCTION, Writing SECURITY DEFINER Functions
  Safely): they run with the owner's privileges; set `search_path` to trusted schemas with
  `pg_temp` last, because the temporary schema is searched first by default and is writable
  by anyone.
- **P05 Default privileges** (5.8 Privileges; ALTER DEFAULT PRIVILEGES): PUBLIC gets
  `EXECUTE` on new functions and `TEMPORARY` on databases by default; revoke them where the
  request role should not have them, and set default privileges for objects created later.
- **P06 Large objects** (33.2): they have an owner and per-object `GRANT` / `REVOKE`, not the
  table policies. Files stored as large objects need their own access rule.
- **P07 Tenant context per transaction** (9.28, `set_config`): with `is_local` true the
  setting lasts for the current transaction; with false it lasts for the session and
  survives on a pooled connection into the next request. Same for `SET LOCAL` vs `SET`.
- **P08 `CREATE INDEX CONCURRENTLY`** (CREATE INDEX, Building Indexes Concurrently): it
  cannot run inside a transaction block, which many migration tools open by default; a
  failed build leaves an invalid index, to drop before running it again. Tier 3: matters
  once tables are large.
- **P09 UNIQUE over existing rows** (CREATE INDEX, `UNIQUE`; 5.5.3): the uniqueness check
  runs on the data already there, so adding it over duplicates fails; deduplicate first.
  Tier 3.
- Referential integrity checks (unique, primary and foreign keys) always bypass row
  security (5.10); a constraint error can reveal that another tenant's row exists. Design
  keys so that this does not leak (a covert channel).
