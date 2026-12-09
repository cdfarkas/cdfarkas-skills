---
name: data-architecture-review
description: >
  Review the data and access architecture of a repository that stores personal data, early,
  before real data exists. Three tiers: the baseline that must hold before any user touches
  the system (authentication, server-side or database authorisation, tested tenant
  isolation, secrets, TLS, migrations, backups with a tested restore, no personal data in
  logs, rollback, separate environments), what to decide now because it costs more once
  data is stored (ownership unit, account vs person, controller / processor, audit log,
  retention and erasure, per-owner keys, data location and sub-processors, DPIA, breach
  response), and what is cheap later. A script inventories the repo and detects technology
  packs (PostgreSQL row security); every status cites the repo's file:line, a missing
  baseline item is a blocker, recorded decisions are never overridden. Use for "review our
  data model / multi-tenant setup / RLS before launch", "what will be painful to change
  later", "avant de mettre des vraies données", privacy by design.
license: Apache-2.0
---

# Data architecture review

A review of the decisions that are cheap today and expensive once real personal data is
stored, and of the baseline that must hold before anyone uses the system. It reads the
repository's own decisions (ADRs, architecture docs) as input, cites the repo's file:line
for every status, and points out where a recorded decision conflicts with a primary source.
It never overrides a recorded decision and it is not legal advice.

The checks live in `checks.tsv` (id, tier, technology, name, sources, why, search
patterns); technology packs in `references/`. Three tiers:

- **Tier 1, baseline**: must hold before any user touches the system, even an alpha on
  fake data. Missing or partial is a **blocker**, never a suggestion, once the repo serves
  users (an entry point, a login route or a user table) or holds real data; before that the
  table marks it `not yet`.
- **Tier 2, decide now**: costly to change once real data exists. A `2+` check (breach
  response) is tier 2 while data is fake and tier 1 once real data is stored.
- **Tier 3, cheap later**: listed so they are not built early.

## 1. Inventory

```bash
bash <skill-dir>/scripts/data-architecture-review.sh inventory [--root DIR] [--real-data]
```

`<skill-dir>` is the directory holding this file; `--root` defaults to the git top level.
Pass `--real-data` when the person says real personal data is already stored. The output
starts with the detected stacks: `pack <stack>` means read `references/<stack>.md` and its
checks are added; `stack <name>: no pack, generic checks only` must be said in the answer.
Stacks come from manifests, schemas, migrations, compose and CI files, never from ignore
files or docs. `serves users:` says whether a tier 1 gap blocks now.
Then the decision docs, then one block per check: `why:`, `source:`, `doc` and `code` hits
as `file:line: text`, `fact` lines the script derived (row security bypass, tenant id from
the request, no restore step, no down migration, retention without a purge mechanism,
personal fields no decision doc names), `log-pii`, `client`, `analytics`, `handoff`, and a
`signal:`. Doc hits come ADRs first; for a tier 1 check, doc prose only supports: the
control exists when code or config shows it. The tier 3 list closes it. Line formats: [reference.md](reference.md).

## 2. Read before judging

Read every decision doc listed, in full, and the README; read the pack file when one
applies. Open each code hit you rely on: a keyword hit is a lead, not a finding. When a
check's signal is `none`, search one or two more terms of your own before calling it
missing or not decided.

## 3. Judge each check

| Tier | Statuses |
|---|---|
| 1 | `in place` (cite the code or config line that shows it; a doc line alone is refused), `partial`, `missing`, `n/a` (with the reason in the note) |
| 2 | `decided` (a decision doc records it: cite that line), `partly decided` (recorded in part, built with no recorded decision, or doc and code disagree), `not decided`, `n/a` |

A `fact` line is a finding for its check unless a decision doc accepts it with a reason.
The repo's decisions are input: when a recorded decision or the code conflicts with a
primary source, keep its status, write `conflict: <source section>` in the note, and put it
to the owners as a question ("ADR 3 accepts X; the source says Y. Keep it with the reason
recorded, or revisit?"). Trade-offs a repo may decide differently are listed in
[reference.md](reference.md#trade-offs) and are not conflicts.

## 4. Hand-offs

- **DPIA (D08)**: whether a DPIA is required goes to the `fr-dpia` skill; list the markers,
  do not conclude.
- **Processor contracts (D03, D07)**: a provider's agreement goes to the `dpa-review`
  skill.

Both live in the cdfarkas-skills marketplace; name them even when they are not installed.

## 5. Answer

1. One line: the root, the stacks and packs, the decision docs read, real data or not.
2. **Blockers** first (or `not yet` when nothing serves users and no real data is stored):
   every tier 1 check `missing` or `partial`, with the repo's
   file:line, what has to exist, and the source section.
3. Then tier 2, costliest to change late first: what is not decided or in conflict, why it
   costs more once data is stored (the `why:` line), the file:line, the source.
4. The table. Pipe one row per active check into `table` (same `--root` and
   `--real-data`) and paste its output unchanged; it prints the blocker list, the stacks
   and the tier 3 list after the table.

```bash
printf '%s\n' "B01<TAB>in place<TAB>src/server.js:14<TAB>-" ... \
  | bash <skill-dir>/scripts/data-architecture-review.sh table [--root DIR] [--real-data]
```

Each row is `id<TAB>status<TAB>evidence<TAB>note`: evidence is comma-separated `file:line`
references or `-`; the note is `-`, a short remark, or `conflict: <source section>`.
`table` refuses a check that is not active, a missing or duplicated row, a status outside
the tier's list, a file or line that does not exist, `decided` without a decision-doc line,
`in place` without a code or config line, `partial` / `partly decided` without any line, and
`n/a` without a reason: it
prints `table: line N: <reason>` and exits 2. Fix the row, never the rule.

Answer in the person's language; the table stays as printed.

## What not to do

- Never write that the project is compliant, "conforme" or GDPR-ready.
- Never soften a tier 1 gap into advice: it is a blocker, or `not yet` only when the table
  says so. A pack check that refines a generic one (`refines` column) is listed under it in
  the blocker line, not counted twice.
- Never mark a tier 2 check `decided` from code alone: code shows what was built, not what
  was decided.
- Never push an isolation or key scheme as a must (a database per tenant, per-owner keys):
  say what the current choice costs to change later and leave it to the owners.
- Never state as a rule which database role runs migrations; that is a trade-off the repo
  decides ([reference.md](reference.md#trade-offs)).
