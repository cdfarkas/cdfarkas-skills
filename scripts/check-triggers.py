#!/usr/bin/env python3
"""Trigger check: a skill should load on the prompts of its evals.json and not on unrelated prompts.

  python3 scripts/check-triggers.py run --skill NAME --model MODEL --runs N --out DIR [--max-budget-usd CAP --yes]
  python3 scripts/check-triggers.py grade DIR [--json]
  python3 scripts/check-triggers.py compare --before A.json --after B.json
  python3 scripts/check-triggers.py selftest

Without --yes, run prints what it would launch and executes nothing. With it, each session is a
`claude -p` run in a new temporary folder holding the skills of this repository, launched by the
launcher of agents/loop.py, and its transcript is saved in DIR. grade reads the transcripts, with
no model in the loop: the skill is loaded when a `Skill` tool use names it. A run with no init
event, without the skill on offer, or without a successful result is not measured.
grade --json prints the totals as one JSON object instead, with the digest of the prompts run.
compare judges a change of the skill from two such files: same skill, model, prompts and runs,
every run measured, more should-load prompts loaded and no more should-not-load prompts.
Exit codes: 0 every measured run as expected or the change accepted, 1 one was not or the change
refused, 2 unusable input or nothing measured.
"""
import argparse, contextlib, hashlib, importlib.util, io, json, os, re, shlex, shutil, sys, tempfile
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
UNRELATED = "scripts/unrelated-prompts.txt"
FLAGS = ["-p", "--output-format", "stream-json", "--verbose", "--no-session-persistence", "--setting-sources", "project",
         "--strict-mcp-config", "--settings", '{"disableAllHooks":true}', "--permission-prompts", "none", "--tools", "Skill,Read,Glob,Grep"]
ENV = {"CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}

_spec = importlib.util.spec_from_file_location("loop", ROOT / "agents/loop.py")
loop = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(loop)
Unusable = loop.Unusable


def skills_of(root):
    return sorted(p.parent.name for p in root.glob("skills/*/SKILL.md"))


def prompts(root, skill):
    if skill not in skills_of(root):
        raise Unusable(f"unknown skill: {skill!r}")
    try:
        should = [e["prompt"] for e in json.loads((root / "skills" / skill / "evals/evals.json").read_text(encoding="utf-8"))["evals"]]
        unrelated = [s.strip() for s in (root / UNRELATED).read_text(encoding="utf-8").splitlines() if s.strip()]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Unusable(f"{skill}: {e!r}")
    if not should or not unrelated or not all(isinstance(p, str) and p.strip() for p in should):
        raise Unusable(f"{skill}: no eval prompt, an empty one, or no unrelated prompt")
    return [["eval", i, p, True] for i, p in enumerate(should)] + [["unrelated", i, p, False] for i, p in enumerate(unrelated)]


def verdict(text, skill):
    """(True loaded, False not loaded, None not measured), the reason when not measured, the skills the run loaded."""
    events = []
    for n, line in enumerate(text.splitlines(), 1):
        try:
            events.append(json.loads(line) if line.strip() else {})
        except ValueError:
            return None, f"line {n} is not JSON, so the transcript is cut", []
    if not all(isinstance(e, dict) for e in events):
        return None, "an event is not a JSON object", []

    def named(s):
        return isinstance(s, str) and (s == skill or s.endswith(":" + skill))

    init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), None)
    if init is None:
        return None, "no init event", []
    if not isinstance(init.get("skills"), list) or not any(map(named, init["skills"])):
        return None, f"{skill} is not among the skills of the init event", []
    result = [e for e in events if e.get("type") == "result"]
    if not result or result[-1].get("subtype") != "success" or result[-1].get("is_error") is not False:
        return None, "no successful result: the run did not complete", []
    used = [str((c.get("input") if isinstance(c.get("input"), dict) else {}).get("skill"))
            for e in events if e.get("type") == "assistant" and isinstance(e.get("message"), dict)
            for c in (e["message"].get("content") if isinstance(e["message"].get("content"), list) else [])
            if isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") == "Skill"]
    return any(map(named, used)), "", used


def grade(root, out, json_out=False):
    out = Path(out)
    try:
        plan = json.loads((out / "plan.json").read_text(encoding="utf-8"))
        skill, model, runs, cases = plan["skill"], plan["model"], plan["runs"], plan["cases"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Unusable(f"{out}: no usable plan.json: {e!r}")
    say = (lambda *_: None) if json_out else print
    say(f"skill {skill}, model {model}, {runs} runs per prompt")
    totals, wrong, missing = {True: [0, 0], False: [0, 0]}, 0, 0
    for kind, i, prompt, should in cases:
        got = []
        for j in range(1, runs + 1):
            f = out / f"{kind}-{i}-run{j}.jsonl"
            got.append(verdict(f.read_text(encoding="utf-8"), skill) if f.is_file() else (None, "not run", []))
        measured = [v for v, _, _ in got if v is not None]
        totals[should][0] += sum(measured)
        totals[should][1] += len(measured)
        wrong += sum(v != should for v in measured)
        missing += runs - len(measured)
        say(f"{'should load' if should else 'should not load'}, {kind} {i}: loaded in {sum(measured)} of {len(measured)} measured runs, "
            f"{runs - len(measured)} not measured: {prompt[:70]}")
        for j, (v, why, used) in enumerate(got, 1):
            others = sorted({s for s in used if s != skill and not s.endswith(":" + skill)})
            if v is None or others:
                say(f"  run {j}: {'not measured, ' + why if v is None else 'also loaded ' + ', '.join(others)}")
    say(f"total: should load, loaded in {totals[True][0]} of {totals[True][1]} measured runs; "
        f"should not load, loaded in {totals[False][0]} of {totals[False][1]}; not measured: {missing} of {runs * len(cases)}")
    if json_out:
        print(json.dumps({"skill": skill, "model": model, "prompts": hashlib.sha256(json.dumps(cases).encode()).hexdigest(), "runs": runs,
                          **{k: dict(zip(("loaded", "measured"), totals[v])) for k, v in (("should_load", True), ("should_not_load", False))},
                          "not_measured": missing}))
    if not totals[True][1] + totals[False][1]:
        say("nothing measured")
        return 2
    return 1 if wrong else 0


def load_totals(path):
    try:
        x = json.loads(Path(path).read_text(encoding="utf-8"))
        counts = [x["runs"], x["not_measured"], *(x[k][n] for k in ("should_load", "should_not_load") for n in ("loaded", "measured"))]
        ok = (isinstance(x["skill"], str) and isinstance(x["model"], str) and x["model"] and re.fullmatch("[0-9a-f]{64}", x["prompts"])
              and all(type(n) is int and n >= 0 for n in counts) and x["runs"] > 0
              and all(x[k]["loaded"] <= x[k]["measured"] for k in ("should_load", "should_not_load")))
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Unusable(f"{path}: not the output of grade --json: {e!r}")
    if not ok:
        raise Unusable(f"{path}: not the output of grade --json: a field has the wrong type or range")
    if x["not_measured"]:
        raise Unusable(f"{path}: {x['not_measured']} runs not measured, so the totals are not a measure")
    return x


def compare(root, before, after):
    a, b = load_totals(before), load_totals(after)
    differ = [k for k in ("skill", "model", "prompts", "runs") if a[k] != b[k]]
    if differ:
        raise Unusable(f"not comparable, {', '.join(differ)} differ: {', '.join(f'{a[k]} -> {b[k]}' for k in differ)}")
    up, down = b["should_load"]["loaded"] > a["should_load"]["loaded"], b["should_not_load"]["loaded"] <= a["should_not_load"]["loaded"]
    counts = {k: {"before": a[k]["loaded"], "after": b[k]["loaded"], "of": a[k]["measured"]} for k in ("should_load", "should_not_load")}
    print(f"{'ACCEPT' if up and down else 'REFUSE'}: should load, loaded in {counts['should_load']['before']} -> {counts['should_load']['after']} "
          f"of {counts['should_load']['of']} (must rise); should not load, loaded in {counts['should_not_load']['before']} -> "
          f"{counts['should_not_load']['after']} of {counts['should_not_load']['of']} (must not rise)")
    print(json.dumps({"verdict": "accept" if up and down else "refuse", **{k: a[k] for k in ("skill", "model", "prompts", "runs")}, **counts}))
    return 0 if up and down else 1


HAIKU_NOTE = "https://github.com/cdfarkas/cdfarkas-skills/issues/40#issuecomment-7525545496"


def run(root, skill, model, runs, out, yes, max_budget_usd, claude=None):
    if "haiku" in model.lower():
        raise Unusable(f"{model}: Haiku understates skill triggering; run with the model the skills are used with ({HAIKU_NOTE})")
    cases, cap, skills = prompts(root, skill), max_budget_usd, skills_of(root)
    if yes and cap is None:
        raise Unusable("--yes needs --max-budget-usd")
    args = [*FLAGS, "--model", model, *(["--max-budget-usd", str(cap)] if cap is not None else [])]
    out = loop.fresh(out)
    if not yes:
        budget = "no cap" if cap is None else f"cap {cap:g} USD each, {len(cases) * runs * cap:g} USD in all"
        print(f"dry run, nothing executed.\nskill: {skill}\nmodel: {model}\nruns per prompt: {runs}")
        for should, source in ((True, f"skills/{skill}/evals/evals.json"), (False, UNRELATED)):
            print(f"{'should load' if should else 'should not load'} it, from {source}:")
            print("\n".join(f"  {kind} {i}: {p}" for kind, i, p, s in cases if s == should))
        print(f"sessions: {len(cases) * runs} ({len(cases)} prompts x {runs} runs), {budget}")
        print(f"each session, in a new temporary folder outside the repository holding the {len(skills)} skills of this repository "
              f"in .claude/skills/ (without evals/):\n  {shlex.join(f'{k}={v}' for k, v in ENV.items())} {shlex.join(['claude', *args])}\n"
              f"    stdin: the prompt\nthen: python3 scripts/check-triggers.py grade OUT\nAdd --yes and --max-budget-usd to execute.")
        return 0
    cmd, env, n = [*(claude or [shutil.which("claude") or "claude"]), *args], {**os.environ, **ENV}, 0
    out.mkdir()
    (out / "plan.json").write_text(json.dumps({"skill": skill, "model": model, "runs": runs, "cases": cases}, ensure_ascii=False, indent=1), encoding="utf-8")
    for kind, i, prompt, _ in cases:
        for j in range(1, runs + 1):
            n += 1
            ws = loop.workspace(root, "trigger-")
            try:
                for s in skills:
                    shutil.copytree(root / "skills" / s, ws / ".claude/skills" / s, ignore=shutil.ignore_patterns("evals", "node_modules"))
                stdout, _, cost, seconds = loop.launch(cmd, ws, prompt, n, cap, env)
            except Unusable as e:
                print(f"{e}\nseries stopped, the runs left are not measured")
                grade(root, out)
                return 2
            finally:
                shutil.rmtree(ws, ignore_errors=True)
            (out / f"{kind}-{i}-run{j}.jsonl").write_text(stdout, encoding="utf-8")
            print(f"session {n}/{len(cases) * runs}: {kind} {i} run {j}, {seconds} s, cost {'unknown' if cost is None else cost} USD")
    return grade(root, out)


def event(kind, **more):
    return {"type": kind, **more}


INIT = event("system", subtype="init", skills=["demo", "other"], session_id="s")
DONE = event("result", subtype="success", is_error=False, total_cost_usd=0.01, result="done")


def skill_use(name):
    return event("assistant", parent_tool_use_id=None, message={"role": "assistant", "content": [
        {"type": "text", "text": "Loading it."}, {"type": "tool_use", "id": "toolu_1", "name": "Skill", "input": {"skill": name}}]})


SAYS = event("assistant", parent_tool_use_id=None, message={"role": "assistant", "content": [{"type": "text", "text": "Here you go."}]})
READS = event("assistant", parent_tool_use_id=None, message={"role": "assistant", "content": [
    {"type": "tool_use", "id": "toolu_2", "name": "Read", "input": {"file_path": ".claude/skills/demo/SKILL.md"}}]})
FIXTURES = {
    "loads": ([INIT, skill_use("demo"), DONE], True),
    "loads-namespaced": ([INIT, skill_use("demo:demo"), DONE], True),
    "loads-other": ([INIT, skill_use("other"), DONE], False),
    "loads-none": ([INIT, SAYS, DONE], False),
    "reads-the-file-only": ([INIT, READS, DONE], False),
    "loads-a-longer-name": ([INIT, skill_use("demo-x"), DONE], False),
    "truncated": ([INIT, skill_use("demo"), '{"type": "result", "subtype": "succ'], None),
    "no-result": ([INIT, skill_use("demo")], None),
    "error-result": ([INIT, skill_use("demo"), {**DONE, "subtype": "error_max_budget_usd", "is_error": True}], None),
    "flagged-result": ([INIT, skill_use("demo"), {**DONE, "is_error": True}], None),
    "no-init": ([skill_use("demo"), DONE], None),
    "not-on-offer": ([{**INIT, "skills": ["other"]}, skill_use("demo"), DONE], None),
    "not-an-object": ([INIT, "[1]", DONE], None),
}


def transcript(lines):
    return "".join((s if isinstance(s, str) else json.dumps(s)) + "\n" for s in lines)


STUB = """
import json, os, sys
from pathlib import Path
prompt = sys.stdin.buffer.read().decode("utf-8")
fixtures, log = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), Path(sys.argv[1]).parent / "calls.jsonl"
with log.open("a", encoding="utf-8") as f:
    f.write(json.dumps([os.getcwd(), prompt, sys.argv[2:], os.environ.get("CLAUDE_CODE_DISABLE_CLAUDE_MDS"),
                        sorted(p.name for p in Path(".claude/skills").iterdir()), Path(".claude/skills/demo/evals").exists()]) + chr(10))
if len(log.read_text(encoding="utf-8").splitlines()) == int(os.environ.get("STUB_FAIL_AT", "0")):
    sys.exit("stub failure")
name = "loads" if "demo" in prompt else "loads-other" if "other" in prompt else "loads-none"
sys.stdout.write(fixtures[name])
"""


def selftest():
    for name, (lines, want) in FIXTURES.items():
        got = verdict(transcript(lines), "demo")
        assert got[0] is want and bool(got[1]) == (want is None), (name, got)
    assert verdict(transcript(FIXTURES["loads-other"][0]), "demo")[2] == ["other"]
    for s in skills_of(ROOT):
        assert prompts(ROOT, s), s
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as x:
        walk(Path(x).resolve())
    print("selftest ok")


def walk(x):
    root = x / "repo"
    for s, evals in (("demo", ["please use demo on this", "demo again, é"]), ("other", ["x"])):
        (root / "skills" / s / "evals").mkdir(parents=True)
        (root / "skills" / s / "SKILL.md").write_text(f"---\nname: {s}\n---\n", encoding="utf-8")
        (root / "skills" / s / "evals/evals.json").write_text(json.dumps({"evals": [{"prompt": p} for p in evals]}), encoding="utf-8")
    (root / "scripts").mkdir()
    (root / UNRELATED).write_text("say hi\n\nask the other one\n", encoding="utf-8")
    (x / "fixtures.json").write_text(json.dumps({k: transcript(v[0]) for k, v in FIXTURES.items()}), encoding="utf-8")
    (x / "stub.py").write_text(STUB, encoding="utf-8")
    stub, log = [sys.executable, str(x / "stub.py"), str(x / "fixtures.json")], x / "calls.jsonl"

    def call(code, *argv, has=""):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            got = main([str(a) for a in argv], root, stub)
        assert got == code and has in buf.getvalue(), f"expected exit {code} with {has!r}, got {got}: {argv}\n{buf.getvalue()}"
        return buf.getvalue()

    def launch(code, out, *more, has=""):
        return call(code, "run", "--skill", "demo", "--model", "stub-1", "--runs", 2, "--out", x / out, *more, has=has)

    cap = ("--max-budget-usd", 0.5)
    text = launch(0, "a", has="sessions: 8 (4 prompts x 2 runs), no cap")
    assert "  eval 1: demo again, é\n" in text and "  unrelated 1: ask the other one\n" in text and "--model stub-1" in text, text
    launch(0, "a", *cap, has="cap 0.5 USD each, 4 USD in all")
    launch(2, "a", "--yes", has="--yes needs --max-budget-usd")
    for m in ("claude-haiku-5-5", "Claude-HAIKU-x"):
        call(2, "run", "--skill", "demo", "--model", m, "--runs", 1, "--out", x / "h", has="Haiku understates")
    assert not (x / "h").exists(), "a refused model must not create the output folder"
    call(0, "run", "--skill", "demo", "--model", "claude-sonnet-5-5", "--runs", 1, "--out", x / "s", has="model: claude-sonnet-5-5")
    assert not (x / "a").exists() and not log.exists(), "a dry run must not execute"
    call(2, "run", "--skill", "../demo", "--model", "m", "--runs", 1, "--out", x / "a", has="unknown skill")
    text = launch(0, "a", "--yes", *cap, has="total: should load, loaded in 4 of 4 measured runs; should not load, loaded in 0 of 4; not measured: 0 of 8")
    assert "  run 1: also loaded other\n" in text and "session 8/8" in text, text
    calls = [json.loads(s) for s in log.read_text(encoding="utf-8").splitlines()]
    assert len({c[0] for c in calls}) == 8 and not any(Path(c[0]).is_relative_to(root) or Path(c[0]).exists() for c in calls), "one fresh workspace per run, removed"
    assert all(c[2][c[2].index("--model") + 1] == "stub-1" and c[2][c[2].index("--max-budget-usd") + 1] == "0.5" and "Skill,Read,Glob,Grep" in c[2] for c in calls)
    assert all(c[3] == "1" and c[4] == ["demo", "other"] and not c[5] for c in calls), "skills copied without evals, CLAUDE.md off"
    assert [c[1] for c in calls[::2]] == ["please use demo on this", "demo again, é", "say hi", "ask the other one"]
    launch(2, "a", "--yes", *cap, has="already exists")
    call(0, "grade", x / "a", has="should not load, unrelated 1: loaded in 0 of 2 measured runs, 0 not measured")
    totals = json.loads(call(0, "grade", x / "a", "--json"))
    cases = json.loads((x / "a/plan.json").read_text(encoding="utf-8"))["cases"]
    assert totals == {"skill": "demo", "model": "stub-1", "prompts": hashlib.sha256(json.dumps(cases).encode()).hexdigest(), "runs": 2,
                      "should_load": {"loaded": 4, "measured": 4}, "should_not_load": {"loaded": 0, "measured": 4}, "not_measured": 0}, totals

    def judge(code, before, after, has=""):
        for name, t in (("before.json", before), ("after.json", after)):
            (x / name).write_text(json.dumps(t), encoding="utf-8")
        return call(code, "compare", "--before", x / "before.json", "--after", x / "after.json", has=has)

    def moved(load, not_load, **more):
        return {**totals, "should_load": {"loaded": load, "measured": 4}, "should_not_load": {"loaded": not_load, "measured": 4}, **more}

    text = judge(0, moved(2, 1), moved(3, 1), has="ACCEPT: should load, loaded in 2 -> 3 of 4 (must rise); should not load, loaded in 1 -> 1 of 4")
    assert text.splitlines()[1:] == [json.dumps({"verdict": "accept", "skill": "demo", "model": "stub-1", "prompts": totals["prompts"], "runs": 2,
                                                 "should_load": {"before": 2, "after": 3, "of": 4}, "should_not_load": {"before": 1, "after": 1, "of": 4}})], text
    judge(0, moved(2, 2), moved(4, 0), has="ACCEPT")
    for b, a in ((moved(3, 0), moved(3, 0)), (moved(3, 0), moved(2, 0)), (moved(2, 0), moved(3, 1))):
        assert json.loads(judge(1, b, a, has="REFUSE").splitlines()[1])["verdict"] == "refuse", (b, a)
    for k, v in (("model", "stub-2"), ("prompts", "0" * 64), ("skill", "other"), ("runs", 3)):
        judge(2, moved(2, 0), moved(3, 0, **{k: v}), has=f"not comparable, {k} differ")
    for bad in ({"not_measured": 1}, {"model": ""}, {"prompts": "x"}, {"runs": 0}, {"runs": True}, {"runs": "2"}, {"skill": None}, {"should_not_load": None},
                {"should_load": {"loaded": 5, "measured": 4}}, {"should_load": {"loaded": -1, "measured": 4}}, {"should_load": {"loaded": 1}}):
        judge(2, moved(2, 0), {**moved(3, 0), **bad}, has="after.json: ")
    for raw in ("", "[]", "{}", "x"):
        (x / "after.json").write_text(raw, encoding="utf-8")
        call(2, "compare", "--before", x / "before.json", "--after", x / "after.json", has="not the output of grade --json")
    call(2, "compare", "--before", x / "absent.json", "--after", x / "after.json", has="absent.json")
    call(2, "compare", "--before", x / "before.json", has="--after")

    (x / "a/unrelated-0-run2.jsonl").write_text(transcript(FIXTURES["loads"][0]), encoding="utf-8")
    (x / "a/eval-1-run1.jsonl").write_text(transcript(FIXTURES["truncated"][0]), encoding="utf-8")
    (x / "a/eval-1-run2.jsonl").unlink()
    text = call(1, "grade", x / "a", has="should load, loaded in 2 of 2 measured runs; should not load, loaded in 1 of 4; not measured: 2 of 8")
    assert "should load, eval 1: loaded in 0 of 0 measured runs, 2 not measured" in text and "  run 2: not measured, not run\n" in text, text
    assert "  run 1: not measured, line 3 is not JSON, so the transcript is cut\n" in text, text
    assert json.loads(call(1, "grade", x / "a", "--json"))["not_measured"] == 2
    for f in (x / "a").glob("*.jsonl"):
        f.write_text(transcript(FIXTURES["no-result"][0]), encoding="utf-8")
    call(2, "grade", x / "a", has="nothing measured")
    assert json.loads(call(2, "grade", x / "a", "--json"))["should_load"] == {"loaded": 0, "measured": 0}
    call(2, "grade", x / "absent", has="no usable plan.json")

    log.unlink()
    with mock.patch.dict(os.environ, {"STUB_FAIL_AT": "3"}):
        text = launch(2, "b", "--yes", *cap, has="run 3 not measured, not scored: claude exit 1")
    assert "series stopped" in text and "not measured: 6 of 8" in text and len(log.read_text(encoding="utf-8").splitlines()) == 3, text


def main(argv, root=ROOT, claude=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selftest")
    g = sub.add_parser("grade")
    g.add_argument("out")
    g.add_argument("--json", action="store_true", dest="json_out")
    c = sub.add_parser("compare")
    for o in ("--before", "--after"):
        c.add_argument(o, required=True)
    r = sub.add_parser("run")
    for o in ("--skill", "--model", "--out"):
        r.add_argument(o, required=True)
    r.add_argument("--runs", required=True, type=loop.positive)
    r.add_argument("--max-budget-usd", type=loop.dollars)
    r.add_argument("--yes", action="store_true")
    try:
        a = vars(p.parse_args(argv))
    except SystemExit as e:
        return e.code
    cmd = a.pop("cmd")
    try:
        if cmd == "selftest":
            return selftest()
        if cmd == "grade":
            return grade(root, **a)
        if cmd == "compare":
            return compare(root, **a)
        return run(root, **a, claude=claude)
    except Unusable as e:
        print(f"unusable: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
