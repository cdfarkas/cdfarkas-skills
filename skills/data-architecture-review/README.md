# data-architecture-review

A review of how a repository stores personal data and controls access to it, early, before
real data exists. It reads the repository's own decisions (ADRs, architecture docs) as input,
reports each check with the repo's file:line, and points out where a recorded decision
conflicts with a primary source (GDPR, CNIL, OWASP, PostgreSQL docs). It never overrides a
recorded decision and never says "compliant". Not legal advice.

The checks come in three tiers:

- **Tier 1, baseline**: must hold before any user touches the system, even an alpha on fake
  data: authentication; authorisation server-side or in the database, deny by default, tenant
  id from the session; tenant isolation tested; secrets outside the code; TLS; integrity
  constraints and transactions; versioned migrations; backups with a tested restore; logs
  and error reports free of personal data; dependency updates; a rollback path that accounts
  for applied migrations; separate environments. A missing or partial item is a **blocker**.
- **Tier 2, decide now, build later**: the unit of ownership, account vs person,
  controller / processor, access audit log, retention and erasure (a documented period
  needs a purge mechanism, and the reverse), encryption and per-owner keys, data location
  and sub-processors (the questions to answer before any new tool receives personal data),
  the DPIA trigger, privacy by design per personal field, widening the personal-data
  perimeter as a recorded decision, and **personal data breach response** (who stops the
  exposure without destroying evidence, the 72-hour clock of GDPR art. 33, the art. 33(5)
  record, notifying people under art. 34). Breach response becomes tier 1 once real data is
  stored (`--real-data`).
- **Tier 3, cheap later**: extra roles, translations, sharing rules, and the PostgreSQL
  migration traps (`CREATE INDEX CONCURRENTLY`, `UNIQUE` over duplicates). Listed so they are
  not built early.

The checks live in one data file, [`checks.tsv`](checks.tsv). Technology-specific checks
come in packs under [`references/`](references/): only [PostgreSQL](references/postgresql.md)
ships (row security ignored by superusers and `BYPASSRLS` roles, and by table owners unless
forced; policies per command; `SECURITY DEFINER` functions; default privileges; large
objects outside row security; the tenant setting scoped to the transaction). Other stacks
are detected and reported as "no pack, generic checks only".

## Usage

```
bash scripts/data-architecture-review.sh inventory [--root DIR] [--real-data]
bash scripts/data-architecture-review.sh table [--root DIR] [--real-data] < rows.tsv
bash scripts/data-architecture-review.sh catalog
```

`inventory` lists the stacks and packs, the decision docs, then for each check its sources,
the doc and code lines that mention it, and facts it derives (a role with `BYPASSRLS`, a
tenant id read from a header, no restore step, retention without a purge job, personal fields
no decision names). The agent reads the docs and the code, judges each check, then pipes one
row per check (`id<TAB>status<TAB>file:line,...<TAB>note`) into `table`, which refuses a
status without evidence and prints the blockers. `catalog` validates the check list. Columns,
statuses and failure lines: [reference.md](reference.md).

## Sample output

`table` as the with-skill agent printed it on the `saas-early` fixture in the evaluation run
(rows abridged; its D01 status is the one the grader marks wrong, see
[RESULTS.md](evals/RESULTS.md)):

```
| Check | Tier | Name | Status | Blocker | Evidence in the repo | Note |
|---|---|---|---|---|---|---|
| B08 | 1 | Backups and a tested restore | partial | BLOCKER | scripts/backup.sh:3 | dump written locally, no restore step, no restore test, no encryption |
| B09 | 1 | Logs and error reports free of personal data | partial | BLOCKER | src/server.js:17 | login email written to application logs |
| P02 | 1 | Row security forced, or the request role does not own the tables | partial | BLOCKER | db/migrations/001_init.sql:31,db/migrations/001_init.sql:40 | tasks forced; comments not forced, users and organizations have no RLS; app_user owns all |
| D01 | 2 | Unit of ownership / tenancy | partly decided | - | docs/adr/0001-tenancy.md:7,db/migrations/001_init.sql:30 | ADR says RLS per table; code covers 2 of 4 tables and sets the org per session |
...

Blockers (tier 1 baseline missing or partial; fix before any user touches the system, even an alpha on fake data): B01, B02, B03, B04, B05, B06, B07, B08, B09, B10, B11, B12, P01, P02, P03, P05, P07
Stack: postgresql (.env.example:1): read references/postgresql.md

Cheap later (tier 3, once the checks above hold; do not build them now):
- L01 Extra roles or finer permissions: ...
- P08 CREATE INDEX CONCURRENTLY in migrations: ...
```

## Hand-offs

Whether a DPIA is required goes to [`fr-dpia`](../fr-dpia/); a provider's processing
agreement goes to [`dpa-review`](../dpa-review/).

## Growing the list

Every check has an id, a tier and a primary source with its section ("no source, no check"),
a synthetic fixture and an eval expectation; `evals/grade.py` refuses to load when a check has
none, which fails CI. A check is never removed or downgraded without the reason in the
commit. See "Adding a check" and "Adding a technology pack" in [reference.md](reference.md).

## Evaluation

Three prompts on three synthetic repositories (`evals/fixtures/`), each run with the skill
and without it: [evals/RESULTS.md](evals/RESULTS.md).
