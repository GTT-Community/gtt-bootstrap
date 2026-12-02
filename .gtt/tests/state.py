#!/usr/bin/env python3
"""GTT - the one-page state of the project (gtt-domain/state.md): derived, versioned, quiet, and nobody has to remember to write it.

  python3 .gtt/tests/state.py

Builds disposable projects with the fixtures of the acceptance suite. Writes nothing in this repository."""
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
spec = importlib.util.spec_from_file_location("acceptance", os.path.join(ROOT, ".gtt", "tests", "bootstrap-acceptance.py"))
acc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acc)
check, bash, write = acc.check, acc.bash, acc.write

BACKLOG = """# Project Backlog

> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md

## Epics

### EPIC-001 — Walking skeleton

**Status:** Approved
**Goal:** one order end to end

#### Stories

##### STORY-001 — Order model
- **Status:** Done
- **Closed:** 2026-11-01 — abc1234 — tests passed

##### STORY-002 — Order API
- **Status:** Done
- **Closed:** 2026-11-20 — def5678 — tests passed

##### STORY-003 — Order screen
- **Status:** In Progress

##### STORY-004 — Order mail
- **Status:** Blocked
- **Blocked by:** the mail provider account

##### STORY-005 — Order export
- **Status:** Planned

### EPIC-002 — Checkout

**Status:** Approved
**Goal:** customers pay

#### Stories

##### STORY-006 — Pay by card
- **Status:** Planned
"""

ADR = "# ADR-901 — Use a relational store\n\n- Status: Accepted\n- Date: 2026-10-30\n- Approved by: t\n\n## Decision\n\nPostgres.\n"
LOG = "\n".join(json.dumps(e, sort_keys=True) for e in (
    {"actor": "human", "from": "review", "id": "PROP-001", "key": "decision", "kind": "inbox", "t": "2026-11-18T10:00:00Z", "to": "accepted"},
    {"actor": "agent", "from": "accepted", "id": "PROP-001", "key": "package", "kind": "inbox", "t": "2026-11-19T10:00:00Z", "to": "ratify"},
)) + "\n"


def read(project, rel):
    with open(os.path.join(project, rel), encoding="utf-8") as handle:
        return handle.read()


def project(tmp, name, backlog=BACKLOG):
    p = acc.fresh(ROOT, tmp, name)
    if backlog is not None:
        write(os.path.join(p, "gtt-domain", "backlog.md"), backlog)
    write(os.path.join(p, "gtt-domain", "adr", "ADR-901-store.md"), ADR)
    write(os.path.join(p, "gtt-domain", "delivery-log.jsonl"), LOG)
    return p


def page(p):
    path = os.path.join(p, "gtt-domain", "state.md")
    return read(p, "gtt-domain/state.md") if os.path.isfile(path) else None


def section(text, name):
    found = re.search(rf"^## {re.escape(name)}\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return found.group(1) if found else ""


def content(tmp):
    print("[state] the page says where the project is, from the files and nothing else")
    p = project(tmp, "content")
    rc, out, err = bash(p, ".gtt/scripts/gtt-status.sh")
    text = page(p)
    check(rc == 0 and text is not None, "gtt-status.sh writes gtt-domain/state.md", out[-300:] + err)
    text = text or ""
    check("EPIC-001 — Walking skeleton: Approved (2/5 Stories done)" in section(text, "Epics")
          and "EPIC-002 — Checkout: Approved (0/1 Stories done)" in section(text, "Epics"), "each Epic with how many of its Stories are done", section(text, "Epics"))
    now = section(text, "Now")
    check("STORY-003 — Order screen (In Progress)" in now and "STORY-004 — Order mail (Blocked: the mail provider account)" in now,
          "what is in progress and what is blocked, and by what", now)
    nxt = section(text, "Next")
    check("STORY-005 — Order export (EPIC-001)" in nxt and "STORY-006 — Pay by card (EPIC-002)" in nxt, "what comes next, in the order of the plan", nxt)
    done = section(text, "Recently done").strip().split("\n")
    check(done[0].startswith("- STORY-002") and "closed 2026-11-20" in done[0] and done[1].startswith("- STORY-001"),
          "what closed last comes first, with the day it closed", "\n".join(done))
    dec = section(text, "Decisions")
    check("ADR-901 — Use a relational store — Accepted, 2026-10-30" in dec and "PROP-001 accepted by the person, 2026-11-18" in dec
          and "ratify" not in dec, "the decisions: the ADRs and what the person accepted, never what the agent did", dec)
    days = [json.loads(l)["t"][:10] for l in read(p, "gtt-domain/delivery-log.jsonl").split("\n") if l.strip()]
    check(f"Last activity: {max(days)}" in text and max(days) >= "2026-11-19", "the last activity is the day of the newest line of the delivery log", text[:600])
    check(not re.search(r"Generated|\d{2}:\d{2}:\d{2}", text), "no clock: the page changes only when the project does")
    check(len(text.encode()) < 4000 and text.count("\n") < 70, "it is one page", str(len(text.encode())))


def quiet(tmp):
    print("[state] it is rewritten only when something it says changed")
    p = project(tmp, "quiet")
    bash(p, ".gtt/scripts/gtt-status.sh")
    path = os.path.join(p, "gtt-domain", "state.md")
    first = os.stat(path).st_mtime_ns
    before = page(p)
    bash(p, ".gtt/scripts/gtt-status.sh")
    check(os.stat(path).st_mtime_ns == first and page(p) == before, "run again with nothing changed: the file is not touched")

    write(os.path.join(p, "gtt-domain", "backlog.md"), read(p, "gtt-domain/backlog.md").replace(
        "##### STORY-003 — Order screen\n- **Status:** In Progress", "##### STORY-003 — Order screen\n- **Status:** Done\n- **Closed:** 2026-12-02 — fff9999 — tests passed"))
    bash(p, ".gtt/scripts/gtt-status.sh")
    text = page(p) or ""
    check("(3/5 Stories done)" in text and "STORY-003" not in section(text, "Now") and section(text, "Recently done").strip().split("\n")[0].startswith("- STORY-003"),
          "close a Story and the page says so", text)

    write(os.path.join(p, "gtt-domain", "adr", "ADR-902-queue.md"), ADR.replace("ADR-901 — Use a relational store", "ADR-902 — Use a queue").replace("2026-10-30", "2026-12-02"))
    bash(p, ".gtt/scripts/gtt-status.sh")
    check(section(page(p) or "", "Decisions").strip().split("\n")[0].startswith("- ADR-902 — Use a queue"), "a new ADR comes first among the decisions")


def beginning(tmp):
    print("[state] a project that has not begun has nothing to say, and says nothing")
    p = project(tmp, "virgin", backlog=None)
    write(os.path.join(p, "gtt-domain", "delivery-log.jsonl"), "")
    rc, out, err = bash(p, ".gtt/scripts/gtt-status.sh")
    check(rc == 0 and page(p) is None, "no Epics and no Stories: no page", out[-200:] + err)
    rc, out, err = bash(p, ".gtt/scripts/gtt-run-python.sh", ".gtt/scripts/gtt_state.py")
    check(rc == 0 and "nothing to say" in out, "and asked for, it says why", out + err)
    rc, out, err = bash(p, ".gtt/scripts/gtt-status.sh", "--check")
    check(rc == 0, "the check of the session state still passes", out + err)


def not_a_document(tmp):
    print("[state] it is derived: not an artifact, not a document to check, not work")
    p = project(tmp, "derived")
    bash(p, ".gtt/scripts/gtt-status.sh")
    rc, out, err = bash(p, ".gtt/scripts/gtt-index.sh")
    check(rc == 0, "the index builds with the page present", out[-400:] + err)
    registry = read(p, ".gtt/index/artifacts.json") + read(p, ".gtt/index/technical-index.json")
    check("state.md" not in registry, "the page is never registered as an artifact")
    rc, out, err = bash(p, ".gtt/scripts/gtt-check-markdown.sh")
    check("state.md" not in out + err, "and the markdown check does not ask it for a canonical reference", out[-400:] + err)
    acc.git(p, "init", "-q")
    acc.git(p, "config", "user.email", "t@example.org")
    acc.git(p, "config", "user.name", "t")
    acc.commit(p, "start")
    rc, out, err = bash(p, ".gtt/scripts/gtt-checkpoint.sh", "--quiet")
    note = os.path.join(p, ".gtt", "local", "checkpoint.json")
    first = read(p, ".gtt/local/checkpoint.json") if os.path.isfile(note) else ""
    acc.git(p, "status", "--porcelain")
    write(os.path.join(p, "gtt-domain", "backlog.md"), read(p, "gtt-domain/backlog.md").replace("Order export\n- **Status:** Planned", "Order export\n- **Status:** In Progress"))
    bash(p, ".gtt/scripts/gtt-checkpoint.sh", "--quiet")
    bash(p, ".gtt/scripts/gtt-checkpoint.sh", "--quiet")       # the first one after work also lets the delivery log settle
    after_work = read(p, ".gtt/local/checkpoint.json")
    bash(p, ".gtt/scripts/gtt-checkpoint.sh", "--quiet")
    check(rc == 0 and first and after_work != first, "a checkpoint after real work refreshes the page", first + after_work)
    check(read(p, ".gtt/local/checkpoint.json") == after_work, "and the page it rewrote does not call for another checkpoint")
    check("STORY-005 — Order export (In Progress)" in section(page(p) or "", "Now"), "the page the checkpoint wrote is current", page(p) or "")


SCENARIOS = (content, quiet, beginning, not_a_document)


def main():
    tmp = tempfile.mkdtemp(prefix="gtt-state-")
    try:
        for scenario in SCENARIOS:
            scenario(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{acc.COUNT - len(acc.FAILS)}/{acc.COUNT} checks held")
    return 1 if acc.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
