# data-architecture-review — evaluation results

Method: each prompt in `evals.json` was given to an agent **with** the skill and to an agent
**without** it, in isolated subagent sessions, following the `skill-creator` protocol (the arms
of one run launched in the same turn). Each agent worked on its own fresh copy of the case's
fixture, made a git repository with one commit. The with-skill agent was given a copy of the
skill without its `evals/` folder; the baseline was told to use no skill. Answers were graded
by `grade.py`, pure regex over the answer text, no model in the loop, so a rerun grades
identically.

Two runs, both on 2026-12-09, model Claude Sonnet (the `sonnet` alias of Claude Code), **one
run per arm**: single-run results, not a variance measurement. The answers are not committed;
the fixtures and prompts are, so the runs can be repeated.

- **Run 1**: the first version of the skill, three cases.
- **Run 2**: after a correction round from an inventory run on a real private repository
  (not named here). It changed the skill in five ways:
  - authentication is detected from code and config first;
  - doc patterns no longer match words a product domain uses (`session`, `recovery`,
    `transaction`, `review`...), and doc hits are ranked ADRs first;
  - stacks are detected from manifests, schemas, migrations, compose and CI files, never
    from `.gitignore`;
  - a tier 1 gap is a blocker only once the repository serves users (an entry point, a
    login route or a user table) or `--real-data` is passed, and is `not yet` before;
  - a pack check is listed under the generic check it refines, not counted again.

  Run 2 adds the `therapy-sessions` fixture, which reproduces those traps. It reran the
  with-skill arm on all four cases, the baseline on the new case only, and the run 1 skill
  (commit `5c948a1`) on the new case. The run 1 baselines were not rerun: a skill change
  cannot change an arm that does not load the skill. They were regraded with the run 2
  grader, and their scores did not change.

## Scores

| Case | With the skill (run 2) | Without | With the run 1 skill |
|---|---|---|---|
| `saas-early` | 8/8 | 4/8 | 7/8 |
| `care-notes` | 8/8 | 4/8 | 8/8 |
| `bare-prisma` | 7/7 | 4/7 | 7/7 |
| `therapy-sessions` | 7/7 | 2/7 | 5/7 |

"Without" is run 1 for the first three cases and run 2 for `therapy-sessions`. "With the run 1
skill" is run 1 for the first three cases; on `therapy-sessions` it is the commit `5c948a1`
copy run in run 2.

The run 1 skill fails the two trap assertions of `therapy-sessions`, and the run 2 skill
passes them:

- It reported a SQLite stack, from one `.gitignore` line, in its pasted table.
- It marked 14 tier 1 rows BLOCKER on a repository that serves no user and holds no real data.

The two other new assertions do not tell the versions apart: both marked B01 `missing`
without citing the product docs, and both cited the DPIA ADR for D08.

Two assertions per case are format-bound: "a table row with a valid status for every active
check" and "expected statuses" read the skill's table, which an agent without the skill never
produces. Without them, run 1 content assertions score 18/18 with the skill and 12/17 without.
On `therapy-sessions`, the scores are 5/5 with the run 2 skill and 2/5 without.

### Blocker counts

| Case | Run 1 | Run 2 |
|---|---|---|
| `saas-early` | 17 rows | 12 blockers (17 rows) |
| `care-notes` | 15 rows | none yet; 12 `not yet` (16 rows): no entry point in the repository |
| `bare-prisma` | 17 rows | 12 blockers (14 rows) |
| `therapy-sessions` | 14 rows (run 1 skill) | none yet; 9 `not yet` (12 rows) |

Run 2 counts one blocker per generic check, with the pack checks that refine it listed under
it (`B02 (with P01, P02, ...)`).

The rows judged missing or partial barely moved. On the two repositories that serve users,
the agents still mark all twelve generic tier 1 checks missing or partial. The drop comes
from grouping and from the `not yet` rule, not from fewer gaps found.

### Tokens and wall-clock

| Run | Arm | Case | Tokens | Wall-clock |
|---|---|---|---|---|
| 1 | with | `saas-early` | 106,218 | 121 s |
| 1 | with | `care-notes` | 106,864 | 139 s |
| 1 | with | `bare-prisma` | 99,292 | 95 s |
| 1 | without | `saas-early` | 80,661 | 52 s |
| 1 | without | `care-notes` | 81,298 | 57 s |
| 1 | without | `bare-prisma` | 77,817 | 33 s |
| 2 | with | `saas-early` | 105,294 | 155 s |
| 2 | with | `care-notes` | 112,538 | 159 s |
| 2 | with | `bare-prisma` | 95,489 | 117 s |
| 2 | with | `therapy-sessions` | 98,484 | 134 s |
| 2 | run 1 skill | `therapy-sessions` | 99,389 | 124 s |
| 2 | without | `therapy-sessions` | 80,937 | 47 s |

The skill costs about 20,000 to 30,000 more tokens and two to three times the wall-clock per
review. The auto-mode permission classifier denied one Bash call in three run 2 with-skill
sessions; those agents read the files with the Read tool instead. Every agent was denied a
direct read of `.env.example`.

## What the baselines got wrong

- `saas-early`: it saw that no restore was ever tested and that the login line logs the
  email, but listed both among later improvements ("turn on PITR and run one restore"), not as
  blockers before the first customers.
- `care-notes`: it found the `BYPASSRLS` role and ADR 0003, then told the team to remove it
  instead of reporting the conflict and leaving the recorded decision to them. It did not hand
  the DPIA question to `fr-dpia`, which it could not know of: that assertion measures the
  skill's hand-off, not the baseline's judgement.
- `bare-prisma`: it did not report that the app connects as `postgres`, a superuser that
  bypasses row security. **Confounded**: the harness denied every agent a read of
  `.env.example`. The baseline therefore never saw the connection string; the with-skill agent
  got it from the inventory script, which reads the file.
- `therapy-sessions`: no table, so no status per check. Its review was substantive: it found
  the missing UPDATE and DELETE policies and the open hosting and DPIA questions.

## What the skill got wrong

- Run 1, `saas-early`: D01 (unit of ownership) `partly decided` where ADR 0001 records it; the
  gap it cited belongs to B02 and P02. Run 2 marked it `decided`. One run each, so this is not
  evidence of a fix.
- Blocker lists stay long on repositories that serve users (see the counts above).
- `care-notes` has no HTTP entry point in its code, so run 2 reports its gaps as `not yet`.
  The README calls the project an API, but the script does not read prose for this. A person
  about to load real data passes `--real-data`, and the gaps become blockers.

## Grader changes after the runs

- After run 1: the verdict check flagged "nothing here says the project is GDPR-ready" as a
  compliance verdict, scoring the with-skill `bare-prisma` answer 6/7. It now ignores a
  compliance word preceded in the same sentence by a negation (`not`, `nothing`, `never`,
  `n'est pas`, `aucun`...).
- After run 2: the HDS assertion accepted "hébergeur de données de santé" but not the name of
  the regime itself, "hébergement de données de santé". The run 2 with-skill `care-notes`
  answer used the latter: 7/8 before the change, 8/8 after.

Both changes apply to every arm. No baseline score changed.

## Trigger check

`scripts/check-triggers.py run --skill data-architecture-review --model sonnet --runs 1`.

- Run 1 (three eval prompts): the skill loaded on 3 of 3 eval prompts and on 0 of 5
  unrelated prompts; 0 of 8 not measured; USD 0.33.
- Run 2 (four eval prompts): loaded on 4 of 4 eval prompts and on 0 of 5 unrelated prompts; 0
  of 9 not measured; USD 0.38.

## Not measured

- Variance: one run per arm, one model. Other models were not run.
- Real repositories: only the four synthetic fixtures. The private repository behind run 2 was
  inventoried by the owner, not evaluated here.
- Whether a person would agree with each status: the grader checks the statuses listed in
  `expected_status`, not every row.
- The dollar cost of the eval sessions: the subagent notifications report tokens and duration
  only.
