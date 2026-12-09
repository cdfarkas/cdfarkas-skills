# data-architecture-review — reference

The checks themselves (id, tier, technology, name, primary sources with their section, why
a late decision costs more, search patterns) are in [`checks.tsv`](checks.tsv), the one file
the script reads; `bash scripts/data-architecture-review.sh catalog` validates and lists it.
This file explains the format, the output and the rules for growing the list. Sources were
read on 2026-12-09; each has a verbatim quote in [`sources.json`](sources.json).

## Tiers

| Tier | Meaning | Statuses | Blocker |
|---|---|---|---|
| `1` | baseline, holds before any user touches the system, even an alpha on fake data | `in place`, `partial`, `missing`, `n/a` | `partial` or `missing`, once the repo serves users or `--real-data`; `not yet` before |
| `2` | decide now, costly to change once real data exists | `decided`, `partly decided`, `not decided`, `n/a` | never |
| `2+` | tier 2 while data is fake, tier 1 with `--real-data` (breach response) | as its effective tier | as its effective tier |
| `3` | cheap later; listed, never a table row | none | never |

## Inventory output

| Line | Meaning |
|---|---|
| `pack <stack> (<file:line>): read references/<stack>.md` | a stack with a pack was detected; its checks are active |
| `stack <name> (<file:line>): no pack, generic checks only` | a stack was detected that has no pack yet |
| `stack none detected: ...` | no stack of `references/stacks.tsv` was found |
| `serves users: yes (<file:line>)` | an HTTP entry point, a login route or a user table: a tier 1 gap is a blocker |
| `serves users: no entry point ...` | none found and no `--real-data`: a tier 1 gap is `not yet` |
| `real data:` | whether `--real-data` was passed |
| `decision docs` | Markdown, AsciiDoc, text or reST files under a path containing `adr`, `adrs`, `decision(s)`, `architecture`, `rfc(s)` or `design`, under `docs/`, or named `ARCHITECTURE*`, `DESIGN*`, `SECURITY*`, `PRIVACY*`, `DATA*` `.md`. `README.md` is not one. |
| `--- <id> \| <tier> \| <name>` | one active check; `pack:` names its technology |
| `why:` / `source:` | from `checks.tsv` |
| `doc` / `code` | keyword hits in decision docs / in every other file, six at most each |
| `fact` | derived by the script (below) |
| `client` | a tenant, organisation, workspace, company or team id read from a header, query, body or params |
| `log-pii` | a log call whose line names a personal field, or error reporting with default PII on |
| `retention` / `purge` | a documented period ("kept 90 days") / a purge mechanism (cron, schedule, TTL, purge, lifecycle) |
| `analytics` | a product-analytics call: usage analytics, not an access audit |
| `handoff` | `fr-dpia` when sensitive-data markers exist (D08); `dpa-review` when a provider is named (D07) |
| `signal:` | `doc+code`, `doc only`, `code only` or `none`, then the counts; a tier 1 check with doc hits only says `no code or config evidence; doc prose only supports` |

Facts: the connection user of `postgres://` URLs and whether it is `postgres`; roles created
with `BYPASSRLS` that the application uses; tables created, with row security enabled and
forced; the policy column; tables without row security; tables enabled but not forced and
owned by the application role (B02); migration files (B07); backup and restore lines, and
"no restore step and no restore test found" (B08); Renovate or Dependabot config (B10);
migrations without a down step (B11); a documented retention without a purge mechanism, or
the reverse (D05); personal fields of the schema that no decision doc names (D10).
Skipped files: `.git`, `node_modules`, `vendor`, `dist`, `build`, `.next`, `target`,
`coverage`, `.venv`, lock files, binaries, and `.env` files other than `.env.example`,
`.sample`, `.template`, `.dist`.

## Table

`| Check | Tier | Name | Status | Blocker | Evidence in the repo | Note |`, one row per active
check, then `Blockers: <roots> (<rows> rows; ...): <ids>`, where a pack check whose `refines`
generic check is also a gap is listed as `B02 (with P01, P07)` and counted once; or
`Blockers: none yet` and a `Not yet:` line when nothing serves users and no real data is
stored; or `Blockers: none`. Then the stacks and the tier 3 list.

Stacks are detected only in manifests (`package.json`, `requirements*.txt`, `pyproject.toml`,
`go.mod`...), `.prisma` and `.sql` files, migrations, compose files, Dockerfiles, CI
workflows and `.env.example`. Ignore files and docs name tools a project does not use, and
lockfiles list transitive dependencies, so neither counts. Doc hits are ranked ADR and
decision folders first, six at most.
Failure lines, on stderr, exit 2:

- `table: line N: '<id>' is not an active tier 1 or tier 2 check (run inventory)`
- `table: line N: <id> appears twice` / `table: check <id> has no row`
- `table: line N: <id> status '<s>' is not in place, partial, missing or n/a` (tier 1)
- `table: line N: <id> status '<s>' is not decided, partly decided, not decided or n/a` (tier 2)
- `table: line N: <id> cites <file>, which is not in the repository`
- `table: line N: <id> cites <file>:<line>, past the end of the file`
- `table: line N: <id> is 'decided' but cites no decision doc line (...)`
- `table: line N: <id> is 'in place' but cites no code or config line (a doc saying it exists is not evidence it does)` (tier 1)
- `table: line N: <id> is '<status>' but cites no file:line`
- `table: line N: <id> is 'n/a' but the note gives no reason`

An invalid catalog stops every command: `checks.tsv line N (<id>): <problem>`, then
`data-architecture-review: invalid catalog`, exit 2.

## Trade-offs

Choices a repository may make differently. Report what is recorded; never call these
conflicts.

- D01: pool, silo or bridge isolation (AWS 2020 whitepaper, historical, "Core Isolation
  Concepts"). Neither is a defect.
- B02: isolation in the application layer instead of row security, when recorded. Which
  role runs migrations (the owner, a dedicated role, a privileged one) is the repo's call:
  OWASP's Multi-Tenant cheat sheet reserves privileged connections for migrations and admin
  jobs, it does not require them. Never state "run migrations as superuser or BYPASSRLS" as
  a rule. A request-path role with BYPASSRLS is a conflict with that cheat sheet's §2 even
  when recorded: report it as a question, keep the status.
- D02: one organisation per account, when recorded with its reason.
- D03: the controller / processor qualification belongs to the owners and their DPO.
- D06: per-owner keys cost key management; disk encryption plus a documented backup expiry
  can be the recorded answer.
- D07: a provider outside the EEA is a transfer-mechanism question, not a defect; the
  qualification goes to the DPO.

## Adding a check

The list is meant to grow; its base stays sound by these rules.

1. One line in `checks.tsv`: an id (a capital letter and two digits; `B` baseline, `D`
   decide now, `L` cheap later, a pack's own letter), a tier (`1`, `2`, `2+`, `3`), `any` or
   a stack of `references/stacks.tsv`, a name, the primary sources with their section, why a
   late decision costs more, the doc and code search patterns (empty when only reading can
   tell), and `refines`: the tier 1 generic check a pack check details, or `-`. A doc pattern
   names the control, never a word the product's domain may use (`session`, `recovery`,
   `transaction`, `review` collide with business vocabulary); the code pattern carries the
   evidence. `catalog` refuses a line without a source that names its section (a number,
   `§` or a parenthesised section): no source, no check.
2. A primary source is the text itself: the GDPR (EUR-Lex or the CNIL's publication of it),
   CNIL guides, OWASP ASVS and cheat sheets, the official docs of the technology. A blog, a
   vendor page or another skill is not one. Add the quote to `sources.json`.
3. A synthetic fixture under `evals/fixtures/` that exercises the check (a new one or an
   existing one extended), and the check's id with its expected statuses in that case's
   `expected_status` in `evals/evals.json`. `evals/grade.py` refuses to load when a tier 1
   or 2 check of the catalog has no expected status in any case, and tier 3 checks are
   expected in the printed list (`later`). The assertion fails without the check: no row,
   no pass.
4. A derived fact, when keywords are not enough, goes in `facts_for` in the script, keyed by
   the check's id.
5. A check is never removed or moved to a lower tier silently: the commit body says why.

## Adding a technology pack

1. A line in `references/stacks.tsv`: the stack, the pack file (`-` while there is none,
   which makes the inventory say "no pack, generic checks only"), and the detection pattern
   (dependencies, connection strings, migration or schema syntax).
2. `references/<stack>.md`: how to verify each generic check in that technology, then its
   traps, each citing the technology's official documentation with its section.
3. Its checks in `checks.tsv` with the stack as their technology, under the rules above,
   with a fixture in that technology.

Only `postgresql` ships a pack. MySQL, MongoDB, SQLite, GraphQL and Redis are detected and
reported as "no pack"; their packs wait for the owner's go.

## Sources

Listed with a verbatim quote each in [`sources.json`](sources.json) and checked with
`python3 scripts/check-sources.py data-architecture-review`. The CNIL developer guide is read
from its source repository (LINCnil/Guide-RGPD-du-developpeur), whose sheet numbers differ by
one from the web index after sheet 4; the numbers here are the repository's. The CNIL
security guide is the 2024 edition (PDF). The GDPR text on EUR-Lex was not read (it answers
202 with an empty body to automated clients); the articles cited come from the CNIL
publication of the regulation. Two baseline sources are indirect and say so in
`checks.tsv`: rollback (B11) rests on the CNIL security guide's recovery and pre-release
testing sheets, which do not name rollback, and translations (L02) are not a data-protection
control.
