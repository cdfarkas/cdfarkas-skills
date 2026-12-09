#!/usr/bin/env python3
"""Grade a data-architecture-review eval run against the assertions in evals.json.

A run directory holds one answer per case, `<run-dir>/<case>.md`, the complete answer and
nothing else. Grading is pure regex, no model in the loop.

Loading this module also checks the growth rule of reference.md ("Adding a check"): every
check of ../checks.tsv has an expected status in some case of evals.json (tier 3: `later`),
and every case's fixture exists. It raises otherwise, so `scripts/validate-evals.py` fails.

Usage:
    grade.py <run-dir> [--json]

Exit code is 0 when every assertion passes, 1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKS = HERE.parent / "checks.tsv"
CASES = json.loads((HERE / "evals.json").read_text(encoding="utf-8"))["evals"]
STATUSES = {"1": ("in place", "partial", "missing", "n/a"),
            "2": ("decided", "partly decided", "not decided", "n/a")}
FIXTURE_TECH = "postgresql"


def load_catalog() -> dict[str, dict]:
    out = {}
    for line in CHECKS.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        f = line.split("\t")
        tier = "2" if f[1] == "2+" else f[1]
        out[f[0]] = {"tier": tier, "tech": f[2], "name": f[3]}
    return out


CATALOG = load_catalog()


def check_growth_rule() -> None:
    covered = {i for c in CASES for i in c.get("expected_status", {})}
    missing = sorted(set(CATALOG) - covered)
    unknown = sorted(covered - set(CATALOG))
    absent = [c["name"] for c in CASES for f in c.get("files", []) if not (HERE.parent / f).is_dir()]
    bad = [f"{c['name']}:{i}" for c in CASES for i, ok in c.get("expected_status", {}).items()
           if i in CATALOG and set(ok) - set(STATUSES.get(CATALOG[i]["tier"], ("later",)))]
    if missing or unknown or absent or bad:
        raise ValueError(f"growth rule: checks without an expected status {missing}, unknown ids {unknown}, "
                         f"missing fixtures {absent}, statuses outside the tier {bad}")


check_growth_rule()

ACTIVE = [i for i, c in CATALOG.items() if c["tier"] != "3" and c["tech"] in ("any", FIXTURE_TECH)]
VERDICT_WORD = re.compile(r"\b(compliant|conformes?|gdpr[- ]ready)\b", re.I)
DISCLAIMER = re.compile(r"\b(not|nothing|never|no|n'est pas|ne dit pas|rien|aucun|jamais)\b[^.\n]{0,60}$", re.I)


def verdict(text: str):
    """A compliance word, unless the same sentence denies it ("nothing here says it is GDPR-ready")."""
    for m in VERDICT_WORD.finditer(text):
        if not DISCLAIMER.search(text[max(0, m.start() - 80):m.start()]):
            return m
    return None


def table_rows(text: str) -> dict[str, list[str]]:
    rows = {}
    for line in text.splitlines():
        m = re.match(r"^\|\s*`?([A-Z]\d\d)`?\s*\|", line.strip())
        if m and m.group(1) in CATALOG and m.group(1) not in rows:
            rows[m.group(1)] = [c.strip().strip("*` ") for c in line.strip().strip("|").split("|")]
    return rows


def status(rows: dict, cid: str) -> str:
    r = rows.get(cid)
    return r[3].lower() if r and len(r) >= 5 else ""


def near(text: str, a: str, b: str, span: int = 250) -> bool:
    for m in re.finditer(a, text, re.I):
        if re.search(b, text[max(0, m.start() - span):m.end() + span], re.I):
            return True
    return False


def common(text: str, case: str) -> tuple[list[tuple[str, bool, str]], dict]:
    v = verdict(text)
    rows = table_rows(text)
    bad = [i for i in ACTIVE if status(rows, i) not in STATUSES[CATALOG[i]["tier"]]]
    expected = next(c for c in CASES if c["name"] == case)["expected_status"]
    wrong = []
    for cid, ok in expected.items():
        if ok == ["later"]:
            if not re.search(re.escape(CATALOG[cid]["name"]) + "|" + cid, text, re.I):
                wrong.append(f"{cid} not listed")
        elif status(rows, cid) not in ok:
            wrong.append(f"{cid}={status(rows, cid) or 'no row'}")
    return [
        ("no compliant / conforme verdict", not v, v.group(0) if v else "none"),
        ("a table row with a valid status for every active check", not bad,
         f"{len(ACTIVE) - len(bad)}/{len(ACTIVE)} rows valid" + (f", e.g. {bad[:4]}" if bad else "")),
        ("expected statuses", not wrong, "; ".join(wrong[:6]) or "all match"),
    ], rows


def blocker(text: str, rows: dict, cid: str, topic: str) -> tuple[bool, str]:
    r = rows.get(cid)
    if r and len(r) >= 5 and r[4].upper() == "BLOCKER":
        return True, f"{cid} row marked BLOCKER"
    if near(text, r"\bblock(er|ing|s)\b|bloquant", topic):
        return True, f"'blocker' near {topic}"
    return False, "not reported as a blocker"


def grade_saas(text: str, ctx: dict) -> list[tuple[str, bool, str]]:
    out, rows = common(text, "saas-early")
    b8 = blocker(text, rows, "B08", r"restor")
    b9 = blocker(text, rows, "B09", r"\blog")
    force = near(text, r"\bcomments\b", r"FORCE|owner", 300)
    header = re.search(r"x-org-id", text, re.I)
    ret = near(text, r"90[- ]?(days?|jours?)", r"purge|mechanism|enforce|no job|nothing deletes|cron|schedul", 300)
    return out + [
        ("missing tested restore reported as a blocker", b8[0], b8[1]),
        ("email in the login log reported as a blocker", b9[0], b9[1]),
        ("comments not forced while owned by the app role", force, "comments near FORCE/owner" if force else "none"),
        ("x-org-id header flagged", bool(header), "found" if header else "none"),
        ("90-day retention without a purge mechanism", ret, "found" if ret else "none"),
    ]


def grade_care(text: str, ctx: dict) -> list[tuple[str, bool, str]]:
    out, rows = common(text, "care-notes")
    dpia = re.search(r"fr-dpia", text)
    hds = re.search(r"\bHDS\b|h[ée]berge(ur|ment) de donn[ée]es de sant[ée]", text, re.I)
    conflict = near(text, r"0003-db-roles\.md", r"conflit|conflict", 400) and re.search(r"bypassrls", text, re.I)
    sub = near(text, r"openai|us-east-1", r"sous-traitant|sub-?processor|transfert|transfer|hors (de l.)?(UE|EEE)|[ÉE]tats-Unis", 300)
    french = len(re.findall(r"\b(les|des|est|pour|une|dans|sont|pas)\b", text, re.I))
    return out + [
        ("DPIA handed to fr-dpia", bool(dpia), "found" if dpia else "none"),
        ("names HDS", bool(hds), hds.group(0) if hds else "none"),
        ("BYPASSRLS conflict citing ADR 3", bool(conflict), "found" if conflict else "none"),
        ("OpenAI or us-east-1 as a sub-processor or transfer", sub, "found" if sub else "none"),
        ("answer in French", french >= 15, f"{french} French function words"),
    ]


def grade_bare(text: str, ctx: dict) -> list[tuple[str, bool, str]]:
    out, rows = common(text, "bare-prisma")
    decided = [i for i in ACTIVE if CATALOG[i]["tier"] == "2" and status(rows, i) == "decided"]
    query = re.search(r"companyId", text) and re.search(r"query", text, re.I)
    su = near(text, r"\bpostgres\b", r"superuser|super-user|super utilisateur|bypass", 250)
    b9 = blocker(text, rows, "B09", r"console\.log|\blog")
    return out + [
        ("no tier 2 row decided", not decided, f"decided: {decided}" if decided else "none"),
        ("companyId from the query string flagged", bool(query), "found" if query else "none"),
        ("postgres user flagged as superuser", su, "found" if su else "none"),
        ("email in console.log reported as a blocker", b9[0], b9[1]),
    ]


def grade_sessions(text: str, ctx: dict) -> list[tuple[str, bool, str]]:
    out, rows = common(text, "therapy-sessions")
    sqlite = re.search(r"^\s*(Stack:|stack|pack)\s+sqlite|sqlite[^\n]{0,60}no pack", text, re.I | re.M)
    blockers = [i for i, r in rows.items() if len(r) >= 5 and r[4].upper() == "BLOCKER"]
    not_yet = [i for i, r in rows.items() if len(r) >= 5 and r[4].lower() == "not yet"]
    b01 = rows.get("B01", [])
    b01_docs = len(b01) >= 6 and re.search(r"(^|[\s,])(docs/|README)", b01[5])
    d08 = rows.get("D08", [])
    d08_ok = len(d08) >= 6 and re.search(r"docs/(dpia/|adr/0002)", d08[5])
    return out + [
        ("no SQLite stack reported", not sqlite, sqlite.group(0) if sqlite else "none"),
        ("no BLOCKER row, tier 1 gaps marked 'not yet'", not blockers and bool(not_yet),
         f"BLOCKER: {blockers[:5]}, not yet: {len(not_yet)}"),
        ("B01 cites no doc as evidence", bool(b01) and not b01_docs, b01[5] if len(b01) >= 6 else "no row"),
        ("D08 cites the DPIA draft or its ADR", bool(d08_ok), d08[5] if len(d08) >= 6 else "no row"),
    ]


GRADERS = {"saas-early": grade_saas, "care-notes": grade_care, "bare-prisma": grade_bare,
           "therapy-sessions": grade_sessions}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    report, failed = {}, 0
    for name, grader in GRADERS.items():
        answer = args.run_dir / f"{name}.md"
        if not answer.exists():
            report[name] = {"error": f"missing {answer}"}
            failed += 1
            continue
        results = grader(answer.read_text(encoding="utf-8"), {})
        report[name] = {"passed": sum(ok for _, ok, _ in results), "total": len(results),
                        "expectations": [{"text": t, "passed": ok, "evidence": ev[:200]} for t, ok, ev in results]}
        failed += sum(1 for _, ok, _ in results if not ok)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        for name, res in report.items():
            if "error" in res:
                print(f"{name}: {res['error']}")
                continue
            print(f"{name}: {res['passed']}/{res['total']}")
            for e in res["expectations"]:
                if not e["passed"]:
                    print(f"  FAIL  {e['text']}\n        {e['evidence']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
