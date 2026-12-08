#!/usr/bin/env python3
"""Refuse a change to a skill or to the tooling that leaves the Markdown docs untouched.

Usage: check-docs-sync.py [<base-ref>] | --self-test      (e.g. origin/main; none = structural checks only)

Structural rules, always:
  - every skills/<name>/ carries README.md, SKILL.md and reference.md
  - the root README.md skills table has a row linking skills/<name>/
  - a skill with evals/RESULTS.md has a row in "Scores at a glance" and its README names evals/RESULTS.md
  - a skill with agents/ or hooks/ names them in its README

Diff rules, with <base-ref> (the diff from the merge base with <base-ref> to the working tree):
  - a change under skills/<name>/scripts/, hooks/, agents/ or to its SKILL.md also changes
    skills/<name>/README.md or reference.md; a package-lock.json change, or a package.json change
    confined to its dependency maps, is exempt
  - a change to scripts/*.py or .github/workflows/ci.yml also changes AGENTS.md or
    docs/how-these-skills-are-built.md; an action version bump alone (only `uses:` lines of
    ci.yml edited) is exempt
  - a plugin added to or removed from .claude-plugin/marketplace.json also changes the root README.md
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

MANIFEST = ".claude-plugin/marketplace.json"
CI = ".github/workflows/ci.yml"
ROOT_README = Path("README.md")
TOOLING_DOCS = ("AGENTS.md", "docs/how-these-skills-are-built.md")
CODE_DIRS = ("scripts/", "hooks/", "agents/")
DEP_KEYS = ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, encoding="utf-8").stdout


def structural(skills: list[Path], readme: str) -> list[str]:
    errors: list[str] = []
    for skill in skills:
        name = skill.name
        for required in ("README.md", "SKILL.md", "reference.md"):
            if not (skill / required).is_file():
                errors.append(f"{skill}/{required} is missing")
        if f"](skills/{name}/)" not in readme:
            errors.append(f"root README table has no row linking skills/{name}/")
        skill_readme = (skill / "README.md").read_text(encoding="utf-8") if (skill / "README.md").is_file() else ""
        if (skill / "evals/RESULTS.md").is_file():
            if not re.search(rf"^\| `{re.escape(name)}` \|.*RESULTS\.md", readme, re.M):
                errors.append(f"root README 'Scores at a glance' has no {name} row")
            if "evals/RESULTS.md" not in skill_readme:
                errors.append(f"{skill}/README.md does not mention evals/RESULTS.md")
        for folder in ("agents/", "hooks/"):
            if (skill / folder).is_dir() and folder not in skill_readme:
                errors.append(f"{skill}/README.md does not name {folder}")
    return errors


def plugin_names(raw: str) -> set[str]:
    return {p.get("name", "") for p in json.loads(raw).get("plugins", [])}


def pins_only(mb: str, path: str) -> bool:
    lines = git("diff", "-U0", mb, "--", path).splitlines()
    edits = [line[1:] for line in lines if line.startswith(("+", "-")) and not line.startswith(("+++", "---"))]
    return all(re.match(r"\s*(- )?uses:", line) for line in edits)


def deps_only(mb: str, path: str) -> bool:
    name = Path(path).name
    if name == "package-lock.json":
        return True
    if name != "package.json" or not Path(path).is_file():
        return False
    try:
        before = json.loads(git("show", f"{mb}:{path}"))
    except subprocess.CalledProcessError:
        return False
    after = json.loads(Path(path).read_text(encoding="utf-8"))
    return {k: v for k, v in before.items() if k not in DEP_KEYS} == {k: v for k, v in after.items() if k not in DEP_KEYS}


def diff_based(base: str, skills: list[Path]) -> list[str]:
    errors: list[str] = []
    mb = git("merge-base", base, "HEAD").strip()
    changed = set(git("diff", "--name-only", mb).split())
    for skill in skills:
        prefix = f"{skill.as_posix()}/"
        code = any(f.startswith(prefix + d) and not deps_only(mb, f) for f in changed for d in CODE_DIRS)
        code = code or prefix + "SKILL.md" in changed
        docs = prefix + "README.md" in changed or prefix + "reference.md" in changed
        if code and not docs:
            errors.append(f"{skill}: code changed, docs untouched (README.md / reference.md)")
    tooling = any(re.fullmatch(r"scripts/[^/]+\.py", f) for f in changed) or (CI in changed and not pins_only(mb, CI))
    if tooling and not any(d in changed for d in TOOLING_DOCS):
        errors.append(f"tooling changed, docs untouched ({' / '.join(TOOLING_DOCS)})")
    if MANIFEST in changed and Path(MANIFEST).is_file():
        before = plugin_names(git("show", f"{base}:{MANIFEST}"))
        after = plugin_names(Path(MANIFEST).read_text(encoding="utf-8"))
        if before != after and str(ROOT_README) not in changed:
            errors.append(f"plugins changed in {MANIFEST} ({', '.join(sorted(before ^ after))}), root README untouched")
    return errors


def self_test() -> int:
    skill = "skills/demo"
    pkg_path, lock, run = f"{skill}/scripts/package.json", f"{skill}/scripts/package-lock.json", f"{skill}/scripts/run.sh"
    ci = "jobs:\n  a:\n    steps:\n      - uses: actions/checkout@v4\n      - name: Test\n        run: make\n"
    pkg = {"name": "demo", "scripts": {"test": "node t.js"}, "dependencies": {"x": "1.0.0"}}
    base = {CI: ci, pkg_path: json.dumps(pkg), lock: "{}", run: "echo\n", f"{skill}/README.md": "r\n"}
    cases = [
        ("action pin bump", None, {CI: ci.replace("@v4", "@v5")}),
        ("pin bump and step rename", "tooling changed", {CI: ci.replace("@v4", "@v5").replace("Test", "Check")}),
        ("lockfile bump", None, {lock: '{"lockfileVersion": 3}'}),
        ("dependency bump", None, {pkg_path: json.dumps({**pkg, "dependencies": {"x": "2.0.0"}})}),
        ("package.json scripts edited", "code changed", {pkg_path: json.dumps({**pkg, "scripts": {"test": "node u.js"}})}),
        ("package.json added", "code changed", {f"{skill}/hooks/package.json": json.dumps(pkg)}),
        ("package.json deleted", "code changed", {pkg_path: None}),
        ("script edited", "code changed", {run: "echo hi\n"}),
    ]
    failures: list[str] = []
    home = Path.cwd()
    with tempfile.TemporaryDirectory() as d:
        os.chdir(d)
        try:
            git("init", "-q")
            for label, message, edits in [("base", None, base), *cases]:
                if label != "base":
                    git("reset", "-q", "--hard")
                    git("clean", "-qfd")
                for path, text in edits.items():
                    if text is None:
                        Path(path).unlink()
                        continue
                    Path(path).parent.mkdir(parents=True, exist_ok=True)
                    Path(path).write_text(text, encoding="utf-8")
                git("add", "-A")
                if label == "base":
                    git("-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "commit", "-qm", "base", "--no-verify")
                    continue
                errors = diff_based("HEAD", [Path(skill)])
                if not (errors == [] if message is None else len(errors) == 1 and message in errors[0]):
                    failures.append(f"{label}: expected {message or 'no error'!r}, got {errors}")
        finally:
            os.chdir(home)
    for failure in failures:
        print(f"::error::self-test: {failure}")
    if not failures:
        print("self-test ok")
    return 1 if failures else 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["--self-test"]:
        return self_test()
    if len(sys.argv) > 2:
        print(__doc__)
        return 2
    skills = sorted(p for p in Path("skills").iterdir() if p.is_dir())
    readme = ROOT_README.read_text(encoding="utf-8") if ROOT_README.is_file() else ""
    errors = structural(skills, readme)
    if len(sys.argv) == 2:
        errors += diff_based(sys.argv[1], skills)
    for e in errors:
        print(f"::error::{e}")
    if errors:
        return 1
    print(f"docs follow the code: {len(skills)} skill(s) documented" + (" and the diff carries its docs" if len(sys.argv) == 2 else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
