# How these skills are built

Five rules, each of which came from something going wrong.

## 1. Behaviour goes in a script, not in prose

A skill can tell an agent what to do in markdown, and the agent will improvise the
rest. That improvisation is where skills diverge between models and between runs.

`pr-todo` puts every decision in bash and jq: which GitHub queries to run, how to
batch them, what counts as a blocker, how to render a row. `SKILL.md` says when to
run it and to relay its output unchanged. The result behaves identically under any
agent with a shell, and a bug in it is a bug you can reproduce without an agent at
all.

The test for whether a rule belongs in the script: could two reasonable agents
read this sentence and produce different output? If yes, it is not a sentence, it
is code.

## 2. Evaluate before publishing, and publish the evaluation

The method, per skill:

1. Write 3 prompts a real person would actually type, in the words they would use.
2. Run each one with an agent **with** the skill and an agent **without** it, in
   isolated sessions, more than once per arm and on more than one model when possible.
   A result from a single run says so. Check that the skill triggers on these prompts
   and not on unrelated ones: a skill that is never loaded brings nothing.
3. Grade both with a script, not by reading. Assertions are regex over the answer
   text, so a rerun grades identically and a disagreement is a bug in the
   assertion rather than noise.
4. Fix what the run exposes. Rerun.
5. Commit the prompts, the assertions, the grader and the scores.

The trigger check is `scripts/check-triggers.py`. For one skill, it runs each prompt of
`evals/evals.json`, which should load the skill, and each invented prompt of
`scripts/unrelated-prompts.txt`, which should not, several times. Every session starts in a
new folder that holds the skills of this repository as project skills, with `Skill`, `Read`,
`Glob` and `Grep` as its only tools, so no command runs. `--setting-sources project` is meant to
leave your own skills and plugins out: no live run has checked it yet. The grading reads the
transcript, with no model: the skill is loaded when a `Skill` tool use names it. A run with no
init event, with the skill missing from the init event's skills, or without a successful
result is not measured. Without `--yes` it prints the sessions it would launch and runs
nothing; CI runs only its self-test, on invented transcripts. It sends the first prompt of a
case only, without the case's fixtures. It refuses Haiku models, which understate skill
triggering ([evidence](https://github.com/cdfarkas/cdfarkas-skills/issues/40#issuecomment-7525545496)).

`grade DIR --json` prints the same totals as one JSON object: skill, model, runs per prompt, the
digest of the prompts run (the eval prompts and the unrelated ones, from the run's `plan.json`),
loaded and measured runs for each kind of prompt, and the runs not measured. `compare --before
A.json --after B.json` judges a change of the skill's description from two such files. It refuses
to compare (exit 2) unless both name the same skill, model, prompts and runs per prompt and every
run was measured; it accepts (exit 0) only when more should-load runs loaded the skill and no more
should-not-load runs did, else refuses (exit 1). It prints a one-line verdict, then the counts as
JSON. Counts, not rates: with the same prompts, runs and no run left out, both sides have the same
number of runs. An accepted change is still decided by a person (ADR 0003).

The baseline matters more than the score. A skill that scores 7/7 where an agent
without it also scores 7/7 is decoration. What justifies a skill is the gap. Keep
each skill small and focused: in SkillsBench (arXiv 2602.12670), focused skills with
at most three modules beat large bundles ([ADR 0003](adr/0003-skills-over-role-agents.md)).

For `pr-todo`, the run found three defects that no amount of code review would
have surfaced, because all three were about what the output *said*, not what the
code did. The worst: a GitHub login that does not exist produced `nothing to do` —
a typo in a flag reading as good news. They are listed in
[`../skills/pr-todo/evals/RESULTS.md`](../skills/pr-todo/evals/RESULTS.md).

## 3. Report what happened, including the run that failed

One baseline in the `pr-todo` evaluation aborted on an API rate limit before
producing an answer. The grader scored the missing file 0/7, which would have
looked like a crushing win for the skill.

It is reported as **not measured**. A published evaluation is only worth
something if the inconvenient runs are in it, and the temptation to keep a
flattering artefact is exactly why the rule has to be written down.

## 4. A skill that changes state ships `--dry-run`

The first three skills only read. `pr-guardian` is the first one that writes: it
rebases, amends, force-pushes and edits pull requests, from a background agent the
person is not watching. An agent that pushes must be inspectable before it acts.

So every script under `skills/*/scripts/` that can push, open, edit, merge or close
a pull request, or call a write endpoint of the API, takes `--dry-run`: it prints
every action it would take, one `dry-run: would …` line each, and executes none.
Read-only skills (`pr-todo`, `sentry-triage`) do not carry the flag.

`scripts/validate-skills.py` enforces it with a coarse grep, on purpose: a false
positive is fixed by adding the flag, a false negative would be a push nobody could
preview.

## 5. Docs follow the code, and CI checks that you looked

The `pr-guardian` pull request merged 1,400 lines of scripts, hooks and an agent with
no `README.md` for the skill, no row in the root table, and a "Next" section still
calling it in progress. Nothing in CI cared, because every check read the code and
none read the documentation.

`scripts/check-docs-sync.py` now runs on every PR. It always checks the structure —
every skill has `README.md`, `SKILL.md` and `reference.md`, a row in the root table,
and names its `agents/` and `hooks/` when it ships them — and on a PR it checks the
diff: a change to a skill's scripts, hooks, agent or `SKILL.md` must touch that skill's
`README.md` or `reference.md` (a Renovate bump of `package-lock.json` or of a
`package.json`'s dependency maps alone excepted); a change to the repo tooling must touch `AGENTS.md` or
this file (a bump of an action's version alone excepted); a plugin added or removed in
the marketplace manifest must change the root `README.md`.

The diff rule is a "did you look" gate, not a proof of quality: a one-word edit to the
README passes it. Its job is to make forgetting the docs a CI failure instead of a
follow-up nobody opens. Run against the tree that PR #7 left behind, it fails on five
lines, which is what it should have done at the time.

CI also runs `validate-skills.py`, `validate-evals.py` and `check-docs-sync.py` on Windows; that
checkout is shallow, so the docs check applies only its structural rules there.

## Agents are tried against the generalist

The same rule holds for an agent: the evidence rule in [`../AGENTS.md`](../AGENTS.md)
applies, and the baseline is the generalist, with no role file, on the same task. The
first trial, [`../agents/trials/data/`](../agents/trials/data/RESULTS.md), gave both arms
full marks, so it showed no gain and has to be made harder. Where the agents come from and how a
trial decides are recorded in [ADR 0001](adr/0001-start-from-existing-agents.md).

What an agent file is for is recorded in [ADR 0003](adr/0003-skills-over-role-agents.md).
Profession knowledge goes in a skill. An agent file exists only for a mechanical reason it
states: a check by an agent that did not see the work, parallel work in fresh contexts,
restricted tools, a fixed model, an output contract read by a script, or a conflicting
behaviour mode. The studies read found no accuracy gain from a persona and a gain from
curated skills, and a skill's `model` and tool fields hold for one turn where an agent
file's apply on every call. Work is split by context, not by type of work. Before anyone
changes these rules, they read the latest primary sources, and the superseding ADR lists
them with the date read. The 32/32 data trial is not evidence either way: one run per arm,
both arms full.

CI runs the self-tests of the trial and of the loop on Linux and Windows. The trial must
give the reference solution full marks, fail a naive one where planned and give an empty
one zero; the loop must reject one case per gate rule and take an invented failure of an
invented skill from the ledger to the gate. `loop.py size` caps the length of agents and
skills, and refuses a ledger in this repository: the record of errors stays outside it
([ADR 0002](adr/0002-record-of-errors-stays-outside.md)). No model runs in CI.

The same loop can judge a change to a skill from the answers already graded by its
`evals/grade.py`: limits and steps in [`../agents/README.md`](../agents/README.md).

The shared `check-adr.py` of [cdfarkas/repo-checks](https://github.com/cdfarkas/repo-checks), called by
`.github/workflows/adr.yml`, checks in CI the shape and status of every ADR and that the living docs cite
exactly the accepted ones; on a PR, also that an ADR accepted on the base only ever becomes
superseded. It cannot see a decision nobody recorded, nor whether a citing sentence matches its ADR.

## On the tooling

Anthropic ships the evaluation machinery first-party in the `skill-creator` skill
(`run_eval.py`, `run_loop.py`, `aggregate_benchmark.py`), including with-skill
versus without-skill benchmarks. It is worth using directly. One caveat found the
hard way: its description-optimization loop produces very long descriptions for
gains inside the noise. Treat it as a diagnostic for a skill that fails to
trigger, not as a source of descriptions.
