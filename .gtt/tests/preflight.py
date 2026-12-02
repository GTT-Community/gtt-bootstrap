#!/usr/bin/env python3
"""GTT - what an act would be refused for is said BEFORE the person is asked (G-05, G-02).

  python3 .gtt/tests/preflight.py

Builds disposable projects with the fixtures of the acceptance suite. Writes nothing in this repository."""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
spec = importlib.util.spec_from_file_location("acceptance", os.path.join(ROOT, ".gtt", "tests", "bootstrap-acceptance.py"))
acc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acc)
check, bash, write = acc.check, acc.bash, acc.write

DDD_LOCK = "style: ddd\nstart: walking-skeleton\nstatus: ratified\nlocked_by: ADR-002\nverification: declared-only"


def read(project, rel):
    with open(os.path.join(project, rel), encoding="utf-8") as handle:
        return handle.read()


def tree(project):
    """Every file of the project with the hash of its bytes: a rehearsal changes none of them."""
    out = {}
    for base, dirs, files in os.walk(project):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for name in files:
            path = os.path.join(base, name)
            with open(path, "rb") as handle:
                out[os.path.relpath(path, project)] = hashlib.sha256(handle.read()).hexdigest()
    return out


def g05(tmp):
    print("[G-05] a field the method requires of an approved Epic is asked for before the approval, not by it")
    p = acc.method_project(ROOT, tmp, "g05", lock=DDD_LOCK, tech="ddd, walking-skeleton", rules="| | | | |")
    rc, out, err = bash(p, ".gtt/scripts/gtt-design.sh", "scaffold", "EPIC-001", "--apply")
    check(rc == 0 and "**Bounded context:**" in out and "EPIC-001" in out,
          "scaffold says which fields the method requires on the Epic in the backlog", out + err)
    backlog = read(p, "gtt-domain/backlog.md")
    check("Bounded context" not in backlog, "and writes no placeholder that would pass for the answer")

    rc, out, err = bash(p, ".gtt/scripts/gtt-method.sh", "check", "--epic", "EPIC-001", "--as-approved")
    check(rc == 1 and "EPIC-001" in err and "`**Bounded context:**`" in err,
          "`method check --epic --as-approved` says what the approval would be refused for", out + err)
    check("EPIC-002" not in out + err, "and says it of that Epic only", out + err)
    rc, out, err = bash(p, ".gtt/scripts/gtt-method.sh", "check")
    check(rc == 0, "the ordinary check still only warns while the Epic is Proposed", out + err)

    rc, out, err = bash(p, ".gtt/scripts/gtt-design.sh", "check", "EPIC-001", "--approval")
    check(rc == 1 and "`**Bounded context:**`" in err, "the check before an approval joins the design and the method", out + err)

    rc, out, err = bash(p, ".gtt/scripts/gtt-findings.sh", "list", "--json", "--ref", "EPIC-001")
    found = [f for f in json.loads(out)["findings"] if f["code"] == "DEF-EPIC-METHOD"] if rc == 0 else []
    check(len(found) == 1 and "Bounded context" in found[0]["text"] and found[0]["owner"] == "agent",
          "a Proposed Epic that could not be approved says so in the findings, as the agent's", out[-900:] + err)

    complete = backlog.replace("**Goal:** one order end to end", "**Goal:** one order end to end\n**Scope:** orders\n**Out of Scope:** payments")
    write(os.path.join(p, "gtt-domain", "backlog.md"), complete)
    rc, out, err = bash(p, ".gtt/scripts/gtt-findings.sh", "list", "--json", "--ref", "EPIC-001")
    codes = {f["code"] for f in json.loads(out)["findings"]} if rc == 0 else set()
    check("DEF-EPIC-METHOD" in codes and "DEF-EPIC-PROPOSED" not in codes,
          "a complete proposal the method would refuse is never offered for approval", str(codes))
    backlog = complete

    write(os.path.join(p, "gtt-domain", "backlog.md"), backlog.replace("**Kind:** skeleton", "**Kind:** skeleton\n**Bounded context:** Orders"))
    rc, out, err = bash(p, ".gtt/scripts/gtt-method.sh", "check", "--epic", "EPIC-001", "--as-approved")
    check("`**Bounded context:**`" not in out + err, "with the field written that reason is gone", out + err)
    rc, out, err = bash(p, ".gtt/scripts/gtt-findings.sh", "list", "--json", "--ref", "EPIC-001")
    codes = {f["code"] for f in json.loads(out)["findings"]} if rc == 0 else set()
    check("DEF-EPIC-METHOD" not in codes and "DEF-EPIC-PROPOSED" in codes, "and then it is offered for approval", str(codes))


def g02(tmp):
    print("[G-02] what the person's promotion or approval would be refused for is seen when the package is prepared")
    complete = acc.method_backlog().replace("**Goal:** one order end to end", "**Goal:** one order end to end\n**Scope:** orders\n**Out of Scope:** payments")
    p = acc.method_project(ROOT, tmp, "g02", lock=DDD_LOCK.replace("declared-only", "partial"), tech="ddd, walking-skeleton",
                           rules="| src/contexts/* | src/shared/** | src/contexts/*/internal/** | DDD-1 |", backlog=complete)
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh")
    check(rc == 0, "a project with the method freezes while its Epics are Proposed",
          "\n".join(l for l in (out + err).split("\n") if "FAIL" in l or "gtt-boundaries" in l) + (out + err)[:1200])
    acc.commit(p, "freeze")
    drafts = os.path.join(p, "gtt-domain", "proposals", "drafts")
    write(os.path.join(drafts, "stack.md"), read(p, "gtt-domain/context/stack.md").replace("decided 3", "TODO decide the queue"))
    write(os.path.join(drafts, "gl.md"), read(p, "gtt-domain/context/glossary.md") + "decided 9\n")
    bash(p, ".gtt/scripts/gtt-design.sh", "scaffold", "EPIC-001", "--apply")      # after the freeze the draft lands under proposals/
    write(os.path.join(p, "gtt-domain", "proposals", "design-EPIC-001.md"),
          "\n".join(l for l in read(p, "gtt-domain/proposals/design-EPIC-001.md").split("\n") if "GAP-NNN" not in l))
    stage = (".gtt/scripts/gtt-stage.sh",)
    words = ("--topic", "the queue", "--plain", "The project documents are changed so that they say how this is going to be decided.")
    bad = acc.accepted_prop(p, "spec", "queue")
    good = acc.accepted_prop(p, "spec", "term")

    rc, out, err = bash(p, *stage, "bad", "--reason", "queue", "--origin", bad, *words, "gtt-domain/proposals/drafts/stack.md=gtt-domain/context/stack.md")
    said = out + err
    check(rc == 0 and "would be REFUSED" in said and "template placeholders" in said and "TODO decide the queue" in said,
          "staging a set the freeze would refuse says so, with the line the person would have seen", said[-1500:])
    rc, out, err = bash(p, *stage, "good", "--reason", "term", "--origin", good, *words, "gtt-domain/proposals/drafts/gl.md=gtt-domain/context/glossary.md",
                        "gtt-domain/proposals/design-EPIC-001.md=gtt-domain/context/design/EPIC-001.md")
    check(rc == 0 and "would be REFUSED" not in out + err and "rehearsed" in out, "a good set is staged and said to pass the rehearsal", out + err)

    # G-08: two sets that write the same file - promoting one leaves the other unusable, and that is said when the second is prepared
    other = acc.accepted_prop(p, "spec", "term2")
    write(os.path.join(drafts, "gl2.md"), read(p, "gtt-domain/context/glossary.md") + "decided 10\n")
    rc, out, err = bash(p, *stage, "second", "--reason", "term2", "--origin", other, *words, "gtt-domain/proposals/drafts/gl2.md=gtt-domain/context/glossary.md")
    said = out + err
    check(rc == 0 and "G-08" not in said and "`good`" in said and "gtt-domain/context/glossary.md" in said and "stale" in said,
          "G-08 a set that shares a file with a waiting one says which, which file, and that one will be left stale", said)
    check("`bad`" not in said, "G-08 and says nothing of a set that shares no file", said)

    before = tree(p)
    rc, out, err = bash(p, ".gtt/scripts/gtt-preflight.sh", "good", "--json")
    ok = json.loads(out) if out.strip().startswith("{") else {}
    check(rc == 0 and ok.get("result") == "pass" and ok.get("fails") == [], "the preflight of a good set passes", out + err)
    rc, out, err = bash(p, ".gtt/scripts/gtt-preflight.sh", "good", "--approve", "EPIC-001", "--json")
    got = json.loads(out) if out.strip().startswith("{") else {}
    check(rc == 1 and got.get("result") == "fail" and any("Bounded context" in f["message"] and f["step"] == "approve EPIC-001" for f in got.get("fails", [])),
          "with the approval that goes with it, the method's refusal is seen, on the approval's step", out[-1500:] + err)
    rc, out, err = bash(p, ".gtt/scripts/gtt-preflight.sh", "--approve", "EPIC-009")
    check(rc == 1 and "EPIC-009" in out + err, "an Epic that is not there is said", out + err)
    rc, out, err = bash(p, ".gtt/scripts/gtt-preflight.sh", "nothing")
    check(rc == 2 and "no promotion set" in out + err, "and so is a set that is not there", out + err)
    check(tree(p) == before, "the rehearsals changed no file of the project",
          str(sorted(set(tree(p).items()) ^ set(before.items()))[:6]))

    write(os.path.join(p, "gtt-domain", "context", "glossary.md"), read(p, "gtt-domain/context/glossary.md") + "moved\n")
    rc, out, err = bash(p, ".gtt/scripts/gtt-preflight.sh", "good")
    check(rc == 1 and "changed since this set was prepared" in out + err, "a set whose destination moved is seen as stale", out + err)

    for command in ("bash .gtt/scripts/gtt-preflight.sh good --approve EPIC-001", "bash .gtt/scripts/gtt-preflight.sh good --json"):
        proc = subprocess.run([sys.executable, os.path.join(".claude", "hooks", "protect-l0.py")], cwd=p, capture_output=True, text=True,
                              input=json.dumps({"tool_name": "Bash", "tool_input": {"command": command}}))
        check(proc.returncode == 0 and "deny" not in proc.stdout, f"the agent may run it: {command}", proc.stdout + proc.stderr)


def g03(tmp):
    print("[G-03] a refusal ends with what to fix, and gives only the advice that applies")
    complete = acc.method_backlog().replace("**Goal:** one order end to end", "**Goal:** one order end to end\n**Scope:** orders\n**Out of Scope:** payments")
    p = acc.method_project(ROOT, tmp, "g03", rules="| src/features/* | src/shared/** | src/features/* | VS-1 |", backlog=complete)
    bash(p, ".gtt/scripts/gtt-design.sh", "scaffold", "EPIC-001", "--apply")      # a draft design: its gate warns, which refuses nothing
    write(os.path.join(p, "gtt-domain", "context", "design", "EPIC-001.md"),
          "\n".join(l for l in read(p, "gtt-domain/context/design/EPIC-001.md").split("\n") if "GAP-NNN" not in l))
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh")
    said = (out + err).rstrip()
    last = "\n".join(said.split("\n")[-10:])
    check(rc == 1 and "VS-2" in last and "section 5" in last, "the last 10 lines of the refusal say what failed and where", last)
    check("gtt-method.sh check --pre-freeze" in last, "and how to see that gate alone", last)
    check("still template" not in said, "the template advice is not given when no template text failed", said[-900:])
    check(not [l for l in said.split("\n") if l.startswith(("WARN", "NOTE"))] and "--verbose" in said,
          "warnings and notes of the gates are left out, and it says how to see them", said[-1500:])
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh", "--check", "--verbose")
    check(rc == 1 and [l for l in (out + err).split("\n") if l.startswith(("WARN", "NOTE"))], "--verbose shows them", (out + err)[-900:])

    write(os.path.join(p, "gtt-domain", "context", "glossary.md"), read(p, "gtt-domain/context/glossary.md") + "TODO the terms\n")
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh", "--check")
    said = (out + err).rstrip()
    last = "\n".join(said.split("\n")[-10:])
    check(rc == 1 and "still template" in said and "gtt-domain/context/glossary.md" in last and "VS-2" in last,
          "with template text too, the advice appears and both reasons are still at the end", last)


SCENARIOS = (g05, g02, g03)


def main():
    tmp = tempfile.mkdtemp(prefix="gtt-preflight-")
    try:
        for scenario in SCENARIOS:
            scenario(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{acc.COUNT - len(acc.FAILS)}/{acc.COUNT} checks held")
    return 1 if acc.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
