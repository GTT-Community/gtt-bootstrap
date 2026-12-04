#!/usr/bin/env python3
"""GTT - the specialists in the flow (GTT-ORDEN-especialistas, criteria 15 and 16): before the freeze, what the reviewers said about
what the person is about to ratify is shown above its dry run, and never stops it.

  python3 .gtt/tests/specialists-phases.py

Builds disposable projects. Writes nothing in this repository."""
import importlib.util
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
spec = importlib.util.spec_from_file_location("acts", os.path.join(ROOT, ".gtt", "tests", "human-acts.py"))
acts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acts)
acc = acts.acc
check, write, bash = acc.check, acc.write, acc.bash


def sp(p, *argv):
    return bash(p, ".gtt/scripts/gtt-specialists.sh", *argv)


def record(p, role, ref, word):
    sha = json.loads(sp(p, "context", role, ref, "--json")[1])["subject"]["sha"]
    return sp(p, "record", role, ref, "--verdict", word, "--sha", sha, "--apply")


def main():
    tmp = tempfile.mkdtemp(prefix="gtt-specialists-phases-")
    seen = {}
    try:
        def think(p):
            """The THINK phase of a project: the reviewers have looked at Epic 1, and the person is about to approve it and freeze."""
            write(os.path.join(p, ".gtt", "ade.json"), json.dumps({"schema": 1, "primary": "claude", "participating": ["claude"], "excluded": [], "installed": {}}))
            sp(p, "build", "--apply")
            seen["quiet"] = bash(p, ".gtt/scripts/gtt-approve.sh", "EPIC-001", "--non-interactive")
            seen["record"] = record(p, "challenger", "EPIC-001", "GO WITH CHANGES")
            seen["approve"] = bash(p, ".gtt/scripts/gtt-approve.sh", "EPIC-001", "--non-interactive")
            write(os.path.join(p, "gtt-domain", "context", "design", "EPIC-001.md"), open(os.path.join(p, "gtt-domain", "context", "design", "EPIC-001.md"), encoding="utf-8").read() + "\nA line added after the review.\n")
            seen["changed"] = bash(p, ".gtt/scripts/gtt-approve.sh", "EPIC-001", "--non-interactive")
        p, rc, out = acts.design_project(ROOT, tmp, "think", mutate=think)
        print("[15] the dry runs show what the reviewers said, and do not stop")
        check(seen["record"][0] == 0, "the challenger's verdict on the Epic is recorded", seen["record"][2][-200:])
        rc, o, e = seen["quiet"]
        check("Reviewers" not in o and "Revisores" not in o, "with nobody having looked, the dry run says nothing about reviewers", o[-200:])
        rc, o, e = seen["approve"]
        check("dry run" in o and "EPIC-001" in o and "GO WITH CHANGES" in o and ("Reviewers" in o or "Revisores" in o), "gtt approve shows the verdict above its dry run", o[-500:] + e)
        check("in force" in o or "vigente" in o, "and says it is in force for the design as it is", o[-400:])
        rc, o, e = seen["changed"]
        check("earlier version" in o or "versión anterior" in o, "once the design changed, the verdict is marked as of an earlier version", o[-400:])
        check(rc == 0 or "dry run" in o, "none of it stopped the dry run", o[-200:] + e)
        freeze = open(os.path.join(p, ".gtt", "scripts", "gtt-freeze.sh"), encoding="utf-8").read()
        rc, o, e = sp(p, "standing")
        check("gtt_specialists.py\" standing" in freeze and freeze.index("gtt_specialists.py\" standing") < freeze.index("check passed - the freeze would be recorded"),
              "gtt freeze --check prints the standing verdicts before it says it would be recorded (the THINK order of this fixture keeps a second freeze from getting there)")
        check(rc == 0 and "GO WITH CHANGES" in o and "EPIC-001" in o, "and what it prints is the verdicts on the Epics", o + e)
        print("[16] the verdicts survive the freeze")
        rc, o, e = sp(p, "verdicts", "EPIC-001", "--json")
        check(rc == 0 and json.loads(o)["verdicts"], "the verdict is still in the ledger after the freeze", o[-200:] + e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{acc.COUNT - len(acc.FAILS)}/{acc.COUNT} checks held")
    return 1 if acc.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
