# cdfarkas-skills

Agent skills that ship with their own with/without benchmark.

[![ci](https://github.com/cdfarkas/cdfarkas-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/cdfarkas/cdfarkas-skills/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue?style=flat)](LICENSE)
[![Agent Skills standard](https://img.shields.io/badge/Agent%20Skills-standard-green?style=flat)](https://agentskills.io/)
[![Runs on macOS, Linux and Windows](https://img.shields.io/badge/runs%20on-macOS%20%7C%20Linux%20%7C%20Windows-lightgrey?style=flat)](.github/workflows/ci.yml)

## Why

Most published skills are prose an agent interprets, and two agents reading the same
sentence produce different output. Here the behaviour is a script; `SKILL.md` only says
when to run it and how to relay its output. Each skill is then run against an agent that
does not have it, on the same prompts, graded by regex rather than by a model. The
evaluation is published as it happened, including the runs that failed or did not complete.

## Skills

| Skill | What it does | Needs |
|---|---|---|
| [`pr-todo`](skills/pr-todo/) | Every open pull request you have to act on in a GitHub organization, as one raw table with links, status and blockers | `gh`, `jq` |
| [`sentry-triage`](skills/sentry-triage/) | The unresolved issues of a Sentry project ranked by impact, then what to fix first by severity and complexity | Sentry token, `curl`, `jq` |
| [`pr-guardian`](skills/pr-guardian/) | A background agent that keeps a pushed branch mergeable until its pull request is green, merged or blocked: rebase, CI fixes, review triage, with `--dry-run`; checks its prerequisites and proposes the fix for what is missing | `gh`, `jq`, `git`, `timeout` |
| [`dead-code-audit`](skills/dead-code-audit/) | Dead code in a JS/TS repo, found with Knip zero-install — unused files, exports, types and dependencies, categorized and flagged for likely false positives, with a before/after removable-LOC score | `node`, `jq` |
| [`front-review`](skills/front-review/) | A front-end code review for any React/TS/CSS stack, tuned per repo by a `REVIEW.md` overlay read from the base branch: mechanical candidates that cannot be dropped, judgement rules on top, every finding verified, a fix list with a verdict | `git`; `gh` for a PR |
| [`intake`](skills/intake/) | A front door for any new need before designing: project facts from a script, an interview on what the code cannot answer, a ledger that verifies every load-bearing claim, then a one-screen brief attacked by a devil's advocate and gated on your yes | `bash`; `git`, `node` optional |
| [`a11y-runtime-audit`](skills/a11y-runtime-audit/) | An accessibility audit of the rendered page (dev server or Storybook story) in headless Chromium: axe-core for WCAG 2.2 A/AA plus a keyboard Tab walk, popups closed with Escape, reflow at 320 px, text spacing and reduced motion, each finding with its success criterion, severity and repro step | `node`, `npm` |
| [`dpa-review`](skills/dpa-review/) | A review of a data processing agreement (GDPR art. 28), French or English, yours or a provider's: each art. 28(3) item present, weak or missing with the clause it rests on, risk points such as transfers or training use, bracket placeholders left, and questions for a lawyer; never a compliance verdict | `bash`, `awk`; `unzip` or `pdftotext` for .docx/.pdf |
| [`fr-privacy-triage`](skills/fr-privacy-triage/) | Triage a French data-protection question (CNIL, RGPD, HDS, DPIA, providers, a new data flow) without a legal answer: each point SETTLED from the project's log of validated decisions, OFFICIAL from a cited official page, or OPEN and filed once for a lawyer or DPO, ending with a classification table | `bash`, `awk` |
| [`fr-dpia`](skills/fr-dpia/) | Whether a French AIPD / GDPR DPIA is required (nine EDPB WP248 criteria, CNIL list), then a draft in the CNIL PIA structure with the risks on the CNIL four-level scales; unknown facts stay TODO questions, every verdict goes to the DPO, nothing is presented as validated | `bash` |
| [`data-architecture-review`](skills/data-architecture-review/) | A review of a repo's data and access architecture before real personal data exists, in three tiers: baseline checks that are blockers until they hold, decisions to take now because they cost more once data is stored (ownership, roles under the GDPR, audit log, erasure, keys, location, breach response), and what is cheap later; a PostgreSQL pack for row security traps; every status cites the repo's file:line | `bash`, `grep`, `awk` |

Each folder has its own README with usage, output and evaluation results.

## Scores at a glance

| Skill | With the skill | Without | Time and tokens, mean | Details |
|---|---|---|---|---|
| `pr-todo` | 7/7, 6/6, 3/3 | not measured, 2/6, 0/3 | not measured | [RESULTS.md](skills/pr-todo/evals/RESULTS.md) |
| `sentry-triage` | 8/8, 4/4, 3/3 | 2/8, 2/4, 1/3 | 129 s and 85k with, 334 s and 117k without | [RESULTS.md](skills/sentry-triage/evals/RESULTS.md) |
| `pr-guardian` | 5/5, 5/5, 4/4 | 2/5, 2/5, 1/4 | 22 s with, 308 s without; tokens not measured | [RESULTS.md](skills/pr-guardian/evals/RESULTS.md) |
| `dead-code-audit` | 7/7, 4/4, 4/4 | 0/7, 0/4, 0/4 | ~2.5 s with (script, Knip cached) | [RESULTS.md](skills/dead-code-audit/evals/RESULTS.md) |
| `front-review` | 7/7, 6/6, 7/7 (3 runs, identical) | 3/7, 5/6, 3/7 to 6/7 (3 runs) | 287 s and 138k with, 152 s and 112k without | [RESULTS.md](skills/front-review/evals/RESULTS.md) |
| `intake` | 8/9, 10/10, 9/9, 6/6 | 6/9, 3/10, 7/9, 3/6 | 149 s and 524k with, 94 s and 420k without | [RESULTS.md](skills/intake/evals/RESULTS.md) |
| `a11y-runtime-audit` | 8/8, 5/5, 5/5 | 4/8, 2/5, 5/5 | 40 s and 77k with, 71 s and 76k without | [RESULTS.md](skills/a11y-runtime-audit/evals/RESULTS.md) |
| `dpa-review` | 8/8, 7/7, 8/8 (run 2; run 1: 8/8, 7/7, 7/8) | 2/8, 1/7, 1/8 (run 2; run 1: 2/8, 1/7, 0/8) | not measured; one run per case, skill and grader changed between runs | [RESULTS.md](skills/dpa-review/evals/RESULTS.md) |
| `fr-privacy-triage` | 7/7, 7/7, 7/7, 6/6, 7/7 (run 2; run 1: 6/7, 7/7, 7/7, 6/6, 7/7) | 3/7, 3/7, 3/7, 4/6, 4/7 (run 2; run 1: 3/7, 2/7, 3/7, 3/6, 4/7) | not measured; one run per case, skill and grader changed between runs, both arms loaded the author's user configuration | [RESULTS.md](skills/fr-privacy-triage/evals/RESULTS.md) |
| `fr-dpia` | 7/7, 8/8, 4/5 | 5/7, 1/8, 3/5 | not measured | [RESULTS.md](skills/fr-dpia/evals/RESULTS.md) |
| `data-architecture-review` | 8/8, 8/8, 7/7, 7/7 (run 2; run 1: 7/8, 8/8, 7/7) | 4/8, 4/8, 4/7, 2/7 | 141 s and 103k with (run 2), 47 s and 80k without; one run per arm | [RESULTS.md](skills/data-architecture-review/evals/RESULTS.md) |

Three prompts per skill, each run once with the skill and once without, in isolated
sessions (`front-review`: 3 runs per arm; `intake`: four multi-turn prompts; `data-architecture-review`: four prompts). `not measured` means the run aborted (an API rate
limit, in the `pr-todo` case) or the harness did not report the figure; it is reported as such,
never as a zero.

## Agent trials

[`agents/`](agents/) compares an agent's role file with the generalist on the same invented
task, graded by a script, and holds the loop that improves an agent or a skill without growing
its file. Profession knowledge goes in skills; an agent exists only for a mechanical reason it
states, such as a check by an agent that did not see the work, restricted tools or a fixed model
([ADR 0003](docs/adr/0003-skills-over-role-agents.md)), and only after a trial against the
generalist ([ADR 0001](docs/adr/0001-start-from-existing-agents.md)).
First result, on an earlier version of the data trial: 32/32 for both, so no gain was shown.
The published version has not been run yet. Details:
[RESULTS.md](agents/trials/data/RESULTS.md). No agent is shipped from there.

## What the output looks like

`pr-todo`, as the agent relays it, unchanged:

```
PR to-do · @you · your-org · 2026-09-10 · 12

| PR | Role | Status | Blockers | Age | Title |
|---|---|---|---|---|---|
| [api#1420](https://github.com/your-org/api/pull/1420) | assignee | conflict | conflicts | 6d | fix(auth): refresh the token before… |
| [web#88](https://github.com/your-org/web/pull/88) | reviewer | ci-failing | ci: build, lint; 2 unresolved threads | 2d | feat(search): rank by recency |
| [infra#12](https://github.com/your-org/infra/pull/12) | author | blocked | needs approval | 1d | chore(ci): pin the runner image |
```

## Install

```
/plugin marketplace add cdfarkas/cdfarkas-skills
/plugin install pr-todo@cdfarkas-skills
/plugin install sentry-triage@cdfarkas-skills
/plugin install pr-guardian@cdfarkas-skills
/plugin install dead-code-audit@cdfarkas-skills
/plugin install front-review@cdfarkas-skills
/plugin install intake@cdfarkas-skills
/plugin install a11y-runtime-audit@cdfarkas-skills
/plugin install dpa-review@cdfarkas-skills
/plugin install fr-privacy-triage@cdfarkas-skills
/plugin install fr-dpia@cdfarkas-skills
```

Or copy a skill folder into `~/.claude/skills/` (or your agent's equivalent).
[Agent Skills](https://agentskills.io/) is an open standard implemented by Claude
Code, Codex, Cursor, Gemini CLI, Copilot and others; only the install command above
is Claude Code specific.

## How a skill gets in

1. **Script over prose.** If two agents could read a sentence and produce different
   output, it is code, not a sentence. The script carries the behaviour; `SKILL.md`
   says when to run it.
2. **Evaluated with versus without.** Every prompt in `evals/evals.json` runs with an
   agent that has the skill and one that does not, graded by the skill's own
   `evals/grade.py`. A skill that scores the same as the baseline does not ship. New runs
   repeat each arm, on more than one model when possible, and check that the skill
   triggers on its prompts and not on unrelated ones
   ([ADR 0003](docs/adr/0003-skills-over-role-agents.md)).
3. **Results published, failures included.** `evals/RESULTS.md` carries the method, the
   run date, the scores table, what the baselines got wrong, and every run that did not
   complete, reported as not measured. The evidence rule, for agents too, is in
   [`AGENTS.md`](AGENTS.md).
4. **CI on Linux and Windows Git Bash.** Scripts are bash 3.2 compatible, parse under
   both, and the repo is grepped for personal paths on every push.

The reasoning behind the rules, and what each one caught:
[`docs/how-these-skills-are-built.md`](docs/how-these-skills-are-built.md).

## Next

`pr-guardian` is evaluated on its setup path only. The watch loop (rebase, CI fixes, review triage) needs a live pull request with real checks and reviewers to be measured; no harness for it yet.

## Author

[Clément Farkas](https://github.com/cdfarkas), front-end tech lead.

## License

Apache 2.0. See [LICENSE](LICENSE).
