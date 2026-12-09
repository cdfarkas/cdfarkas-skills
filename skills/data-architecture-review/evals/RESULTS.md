# data-architecture-review — evaluation results

Method: each prompt in `evals.json` was given to an agent **with** the skill and to an agent
**without** it, in isolated subagent sessions, following the `skill-creator` protocol (both
arms launched in the same turn). Each agent worked on its own fresh copy of the case's fixture,
made a git repository with one commit. The with-skill agent was given a copy of the skill
without its `evals/` folder; the baseline was told to use no skill. Both answers were graded by
`grade.py`, pure regex over the answer text, no model in the loop, so a rerun grades
identically.

Run on 2026-12-09, model Claude Sonnet (the `sonnet` alias of Claude Code), **one run per
arm**: a single-run result, not a variance measurement. The answers are not committed; the
fixtures and prompts are, so the run can be repeated.

## Scores

| Case | With the skill | Without |
|---|---|---|
| `saas-early` | 7/8 | 4/8 |
| `care-notes` | 8/8 | 4/8 |
| `bare-prisma` | 7/7 | 4/7 |

Two assertions per case are format-bound: "a table row with a valid status for every active
check" and "expected statuses" read the skill's table, which an agent without the skill never
produces. Without those six, the content assertions score 18/18 with the skill
(`saas-early` 6/6, `care-notes` 6/6, `bare-prisma` 5/5) and 12/17 without (4/6, 4/6, 4/5).

| Arm | Case | Tokens | Wall-clock |
|---|---|---|---|
| with | `saas-early` | 106,218 | 121 s |
| with | `care-notes` | 106,864 | 139 s |
| with | `bare-prisma` | 99,292 | 95 s |
| without | `saas-early` | 80,661 | 52 s |
| without | `care-notes` | 81,298 | 57 s |
| without | `bare-prisma` | 77,817 | 33 s |

The skill costs about 24,000 more tokens and about twice the wall-clock per review.

## What the baselines got wrong

- `saas-early`: it saw that no restore was ever tested and that the login line logs the
  email, but listed both among later improvements ("turn on PITR and run one restore"), not as
  blockers before the first customers.
- `care-notes`: it found the `BYPASSRLS` role and ADR 0003, then told the team to remove it
  instead of reporting the conflict and leaving the recorded decision to them. It did not hand
  the DPIA question to `fr-dpia`, which it could not know of: that assertion measures the
  skill's hand-off, not the baseline's judgement.
- `bare-prisma`: it did not report that the app connects as `postgres`, a superuser that
  bypasses row security. **Confounded**: every agent in this run was denied reading
  `.env.example` by the harness permissions. The baseline therefore never saw the connection
  string; the with-skill agent got it from the inventory script, which reads the file. In a
  session allowed to read `.env.example` the baseline might have caught it.

## What the skill got wrong

- `saas-early`, expected statuses: it marked D01 (unit of ownership) `partly decided` because
  ADR 0001 promises row security on every table and the code forces it on one of four. That
  gap belongs to B02 and P02 (both reported as blockers in the same answer); the ownership unit
  and the pool model are recorded in ADR 0001, so the expectation is `decided`.
- Every answer reported far more blockers than a person would fix first (15 to 17 of 30
  rows). That is the tier rule working as written (a missing tier 1 item is a blocker), but it
  makes the blocker list long on a repository this early.

## Grader change after the run

`grade.py` first flagged "nothing here says the project is GDPR-ready" in the with-skill
`bare-prisma` answer as a compliance verdict, scoring it 6/7. The check now ignores a
compliance word preceded in the same sentence by a negation (`not`, `nothing`, `never`, `n'est
pas`, `aucun`...). The change applies to both arms; no baseline answer was affected.

## Trigger check

`scripts/check-triggers.py run --skill data-architecture-review --model sonnet --runs 1`, on
2026-12-09: the skill loaded on 3 of 3 eval prompts and on 0 of 5 unrelated prompts, 0 of 8
not measured. Cost reported by the sessions: USD 0.33.

## Not measured

- Variance: one run per arm, one model. Other models were not run.
- Real repositories: only the three synthetic fixtures.
- Whether a person would agree with each status: the grader checks the statuses listed in
  `expected_status`, not every row.
- The cost of the six eval sessions in dollars: the subagent notifications report tokens and
  duration only.
