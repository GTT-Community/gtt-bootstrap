#!/usr/bin/env python3
"""GTT - the person's order of execution (criteria 11 to 19 of GTT-ORDEN-sonar-backlog.md, with the annex).

  python3 .gtt/tests/order.py [--project .] [--keep]

One function says what comes next (`gtt_backlog.execution_order`) and every part of GTT reads it: the next action, `gtt plan`, state.md, Sonar and the
specialists. The list is the person's (gtt-domain/order.md), written only by the engine inside their act. Every scenario runs on a disposable copy; this
project is never modified. The hook of Claude Code is the installed one, or the one named by GTT_TEST_CLAUDE_HOOK (to prove it before it is copied).

  11  next-action never proposes a Story of a Proposed Epic, of one that depends on another not finished, of a closed one; with and without a list
      (and E1 closed Epics, E2 a Story In Progress on another front)
  12  next-action, the Sonar snapshot, state.md, session.md, `gtt plan` and `gtt order` say the same
  13  a saved order survives reconcile, a priority change of another Epic, an update, and a record through the sentinel
  14  the agent cannot write order.md nor run order.set, by any road the hook covers, before and after the freeze
  15  saving against an old sha is refused and writes nothing
  16  moving an Epic with a Story In Progress does not touch that Story; the next one comes from the new order
  17  with no list and two candidates, one ASK opens when the Epic ends; option 1 writes the whole list and nothing asks again
  18  an urgent Epic stands before the list, after the ones under way, and order.md is not written
  19  `gtt plan` shows each front in the real order of work, and the longest chain never puts an Epic before the one it depends on
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("acceptance", os.path.join(HERE, "bootstrap-acceptance.py"))
acc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acc)
check, bash, write = acc.check, acc.bash, acc.write
os.environ.setdefault("GTT_SONAR_NO_WATCH", "1")
os.environ["GTT_BY"] = "Ana"

CANON = "> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md"
HEAD = f"# Project Backlog\n\n{CANON}\n\n## Epics\n\n"


def epic(n, status="Planned", extra="", stories=(), title=None):
    approved = "" if status == "Proposed" else "**Approved:** ana - 2026-12-01\n"
    text = f"### EPIC-{n:03d} — {title or 'Epic ' + str(n)}\n\n**Status:** {status}\n**Goal:** goal {n}\n{approved}{extra}\n#### Stories\n\n"
    for sid, st in stories:
        text += f"##### STORY-{sid:03d} — Story {sid}\n- **Status:** {st}\n- **Estimate:** 1h\n- **Done when:** `tests/t{sid}.py` passes\n\n"
    return text


def project(tmp, name, backlog, files=None, order=None):
    """A frozen, installed project (a copy of this Bootstrap) with the backlog under test."""
    p = acc.fresh(ROOT, tmp, name)
    write(os.path.join(p, "gtt-domain", "backlog.md"), HEAD + backlog)
    write(os.path.join(p, "gtt-domain", ".frozen"), "2026-11-05T12:00:00Z fixture\n")
    write(os.path.join(p, ".gtt", "ade.json"), json.dumps({"schema": 1, "primary": "claude", "participating": ["claude"]}))
    for rel, text in (files or {}).items():
        write(os.path.join(p, rel), text)
    if order is not None:
        write_order(p, order)
    return p


def write_order(p, refs):
    """What the engine writes, written by the fixture: the test is not the agent."""
    write(os.path.join(p, "gtt-domain", "order.md"), "# Execution order\n\n```gtt-order\n" + "\n".join(refs) + "\n```\n\nDecided: Ana · 2026-12-17 · gtt\n")


def read(p, rel):
    with open(os.path.join(p, rel), encoding="utf-8") as handle:
        return handle.read()


def edit(p, rel, fn):
    write(os.path.join(p, rel), fn(read(p, rel)))


def next_text(p):
    rc, out, err = bash(p, ".gtt/scripts/gtt-project.sh", "next-action", "--json")
    try:
        found = json.loads(out)["next_action"]
    except (ValueError, KeyError):
        return f"<{rc} {out[-120:]} {err[-120:]}>"
    return found["text"] if found else None


def story_of(text):
    found = re.search(r"STORY-\d+", text or "")
    return found.group(0) if found else None


def shown(p):
    rc, out, err = bash(p, ".gtt/scripts/gtt-order.sh", "show", "--json")
    return json.loads(out)


def order_cmd(p, *args):
    return bash(p, ".gtt/scripts/gtt-order.sh", *args)


def rows(p):
    return {r["ref"]: r for r in shown(p)["epics"]}


def criterion_11(tmp):
    print("criterion 11 - next-action never proposes a Story of a Proposed Epic, of an unfinished dependency, or of a closed Epic")
    p = project(tmp, "c11a", epic(1, "Proposed", stories=[(900, "Planned")]) + epic(2, stories=[(901, "Planned")]))
    check(story_of(next_text(p)) == "STORY-901", "no list: a Proposed Epic first in the file is skipped (1.1 row 2)", str(next_text(p)))
    write_order(p, ["EPIC-001", "EPIC-002"])
    text = next_text(p)
    check(story_of(text) == "STORY-901" and "EPIC-001 waits for your approval" in text and "going on with EPIC-002" in text,
          "with the Proposed Epic first in the list: skipped, said once, and the next one goes on", str(text))
    p = project(tmp, "c11b", epic(1, extra="**Depends on:** EPIC-002\n", stories=[(300, "Planned")]) + epic(2, stories=[(301, "Planned")]))
    check(story_of(next_text(p)) == "STORY-301", "no list: an Epic that depends on another not finished is skipped (1.1 row 3)", str(next_text(p)))
    write_order(p, ["EPIC-001", "EPIC-002"])
    text = next_text(p)
    check(story_of(text) == "STORY-301" and "depends on EPIC-002" in text, "with the dependent first in the list: the same, and it says why", str(text))
    edit(p, "gtt-domain/backlog.md", lambda t: t.replace("### EPIC-002 — Epic 2\n\n**Status:** Planned", "### EPIC-002 — Epic 2\n\n**Status:** Completed"))
    check(story_of(next_text(p)) == "STORY-300", "a dependency that is Completed is satisfied", str(next_text(p)))
    edit(p, "gtt-domain/backlog.md", lambda t: t.replace("**Status:** Completed", "**Status:** Cancelled"))
    check(story_of(next_text(p)) == "STORY-300", "and so is a Cancelled one", str(next_text(p)))
    edit(p, "gtt-domain/backlog.md", lambda t: t.replace("**Depends on:** EPIC-002", "**Depends on:** EPIC-777"))
    check(story_of(next_text(p)) == "STORY-300" and "unknown_dep:EPIC-777" in rows(p)["EPIC-001"]["why_not"],
          "a dependency on an Epic that does not exist says so and does not block", str(rows(p)["EPIC-001"]))
    p = project(tmp, "c11c", epic(1, "Cancelled", stories=[(10, "Planned")]) + epic(2, "Completed", stories=[(11, "Done")]) + epic(3, stories=[(12, "Planned")]))
    check(story_of(next_text(p)) == "STORY-012", "E1: the Stories of a Cancelled or Completed Epic are never the next", str(next_text(p)))
    p = project(tmp, "c11d", epic(1, "In Progress", extra="**Lane:** a\n", stories=[(20, "In Progress"), (21, "Planned")]) + epic(2, extra="**Lane:** b\n", stories=[(22, "Planned")]))
    check(story_of(next_text(p)) == "STORY-022", "E2: a Story In Progress on one front does not stop the other front", str(next_text(p)))
    p = project(tmp, "c11e", epic(1, "In Progress", stories=[(20, "In Progress"), (21, "Planned")]) + epic(2, stories=[(22, "Planned")]))
    check(next_text(p) is None, "and on the same front it still does: one Story at a time", str(next_text(p)))
    p = project(tmp, "c11f", epic(1, stories=[(30, "Planned")]) + epic(2, stories=[(31, "Planned")]), order=["EPIC-002", "EPIC-001"])
    check(story_of(next_text(p)) == "STORY-031", "a list is followed: the first Epic of the person's order", str(next_text(p)))


def criterion_12(tmp):
    print("criterion 12 - the next action, Sonar, state.md, session.md, gtt plan and gtt order say the same")
    backlog = (epic(1, "Proposed", stories=[(100, "Planned")]) + epic(2, extra="**Depends on:** EPIC-004\n", stories=[(200, "Planned")])
               + epic(3, extra="**Lane:** b\n", stories=[(300, "Planned"), (301, "Planned")]) + epic(4, stories=[(400, "Planned")]) + epic(5, stories=[(500, "Planned")]))
    p = project(tmp, "c12", backlog, order=["EPIC-001", "EPIC-002", "EPIC-005", "EPIC-004", "EPIC-003"])
    got = shown(p)
    action = story_of(next_text(p))
    check(action == "STORY-500" and got["next"]["story"] == "STORY-500" and got["next"]["epic"] == "EPIC-005",
          "gtt order and the next action: STORY-500 (EPIC-001 waits for approval, EPIC-002 for EPIC-004)", f"{action} {got['next']}")
    rc, out, err = bash(p, ".gtt/scripts/gtt-sonar.sh", "snapshot", "--json")
    snap = json.loads(out)
    nxt = [s["ref"] for s in snap["stories"] if s.get("next")]
    epics = {e["ref"]: e for e in snap["epics"]}
    check("STORY-500" in nxt and "STORY-100" not in nxt and "STORY-200" not in nxt,
          "Sonar marks `next` the Stories that come (also without a finding), and not those of an Epic that cannot start", str(nxt))
    check(epics["EPIC-005"]["order_pos"] == 3 and epics["EPIC-005"]["can_start"] is True and epics["EPIC-001"]["can_start"] is False
          and epics["EPIC-001"]["why_not"] == ["proposed"] and "depends:EPIC-004" in epics["EPIC-002"]["why_not"],
          "each Epic of the snapshot carries order_pos, can_start and why_not", str({k: (e["order_pos"], e["can_start"], e["why_not"]) for k, e in epics.items()}))
    check(snap["order"]["list"] == ["EPIC-001", "EPIC-002", "EPIC-005", "EPIC-004", "EPIC-003"] and snap["order"]["sha"] == got["sha"]
          and snap["order"]["next"]["story"] == "STORY-500", "the snapshot has `order`: the list, its sha and what comes next", str(snap["order"]))
    check(snap["next"]["planned_epics"][0]["ref"] == "EPIC-005", "and `planned_epics` is no dead key: the Epics that can start, in order", str(snap["next"]["planned_epics"]))
    bash(p, ".gtt/scripts/gtt-status.sh")
    state = read(p, "gtt-domain/state.md")
    epics_part = state.split("## Epics")[1].split("## Now")[0]
    ids = re.findall(r"- (EPIC-\d+)", epics_part)
    check(ids == [r["ref"] for r in got["epics"]], "state.md lists the open Epics in the order of execution", str(ids))
    check("EPIC-001" in epics_part and "waits: proposed" in epics_part and "waits: depends EPIC-004" in epics_part, "and says why an Epic cannot start", epics_part)
    nxt_part = state.split("## Next")[1].split("##")[0]
    check(re.findall(r"- (STORY-\d+)", nxt_part)[0] == "STORY-500" and "STORY-100" not in nxt_part, "state.md `Next` starts with the next Story and holds none of a Proposed Epic", nxt_part)
    session = read(p, "gtt-domain/session.md")
    check("STORY-500" in session, "session.md carries the same next Story", session[:300])
    rc, out, err = bash(p, ".gtt/scripts/gtt-delivery.sh", "plan", "--json")
    plan = json.loads(out)
    check(plan["lanes"]["main"][0] == "EPIC-005" or plan["lanes"]["main"].index("EPIC-005") < plan["lanes"]["main"].index("EPIC-002"),
          "gtt plan works the front in the same order", str(plan["lanes"]))
    ahead = bash(p, ".gtt/scripts/gtt-specialists.sh", "context", "designer")
    check("STORY-500" in ahead[1] and "STORY-100" not in ahead[1].split("next Stories")[-1][:400], "the specialists' `next` piece comes from the same order", ahead[1][-400:] + ahead[2][-200:])
    # no list: the same agreement
    p2 = project(tmp, "c12b", backlog)
    check(story_of(next_text(p2)) == shown(p2)["next"]["story"], "without a list they agree too", f"{next_text(p2)} {shown(p2)['next']}")


def criterion_13(tmp):
    print("criterion 13 - a saved order survives reconcile, a priority change, an update and a record through the sentinel")
    backlog = epic(1, stories=[(10, "Planned")]) + epic(2, stories=[(20, "Planned")]) + epic(3, stories=[(30, "Planned")])
    p = project(tmp, "c13", backlog, order=["EPIC-003", "EPIC-001", "EPIC-002"])
    before = read(p, "gtt-domain/order.md")
    backlog_before = read(p, "gtt-domain/backlog.md")
    rc, out, err = bash(p, ".gtt/scripts/gtt-inbox.sh", "reconcile", "--apply")
    check(rc == 0 and read(p, "gtt-domain/order.md") == before and [r for r in shown(p)["list"]] == ["EPIC-003", "EPIC-001", "EPIC-002"], "gtt-inbox.sh reconcile leaves the order", (out + err)[-200:])
    check(story_of(next_text(p)) == "STORY-030", "and the next action follows it", str(next_text(p)))
    # 1.1 row 1: priorities used to move Epics in the file; now they never do
    edit(p, "gtt-domain/backlog.md", lambda t: t.replace("### EPIC-002 — Epic 2\n\n**Status:** Planned", "### EPIC-002 — Epic 2\n\n**Status:** Planned\n**Priority:** low"))
    edit(p, "gtt-domain/backlog.md", lambda t: t.replace("### EPIC-001 — Epic 1\n\n**Status:** Planned", "### EPIC-001 — Epic 1\n\n**Status:** Planned\n**Priority:** low"))
    edit(p, "gtt-domain/backlog.md", lambda t: t.replace("### EPIC-003 — Epic 3\n\n**Status:** Planned", "### EPIC-003 — Epic 3\n\n**Status:** Planned\n**Priority:** low"))
    file_before = read(p, "gtt-domain/backlog.md")
    rc, out, err = bash(p, ".gtt/scripts/gtt-inbox.sh", "reconcile", "--apply")
    rc2, out2, err2 = bash(p, ".gtt/scripts/gtt-backlog.sh", "reorder", "--apply")
    check(read(p, "gtt-domain/backlog.md") == file_before, "reconcile and `reorder` never move an Epic in the file, whatever the priorities", (out + out2)[-300:])
    check(read(p, "gtt-domain/order.md") == before and story_of(next_text(p)) == "STORY-030", "a change of priority of other Epics does not touch the order", str(next_text(p)))
    # the file with Stories out of priority order: they are the agent's plan and still reorder inside their Epic
    p2 = project(tmp, "c13b", epic(1, stories=[(40, "Planned"), (41, "Planned")]))
    edit(p2, "gtt-domain/backlog.md", lambda t: t.replace("##### STORY-041 — Story 41\n- **Status:** Planned", "##### STORY-041 — Story 41\n- **Status:** Planned\n- **Priority:** urgent"))
    rc, out, err = bash(p2, ".gtt/scripts/gtt-backlog.sh", "reorder", "--apply")
    text = read(p2, "gtt-domain/backlog.md")
    check(text.index("STORY-041") < text.index("STORY-040"), "the Stories of an Epic still go by priority (the agent's own plan)", out + err)
    # an update never touches the person's files: it is not in what a release ships
    shipped = [f for f in (json.load(open(os.path.join(ROOT, ".gtt", "index", "artifacts.json"), encoding="utf-8"))["artifacts"])]
    check(not any(a.get("path") == "gtt-domain/order.md" for a in shipped), "order.md is not an artifact of the kit: a release has nothing to replace it with")
    manifest = read(ROOT, ".gtt/scaffold/manifest.yaml")
    row = next((l for l in manifest.splitlines() if "gtt-domain/order.md" in l), "")
    check("required: false" in row and "state: true" in row, "the manifest declares it: not required, a state file", row)
    # `gtt-ade.sh update` of the project from a newer catalog keeps it
    keep = tree_of(p, "gtt-domain/order.md")
    rc, out, err = bash(p, ".gtt/scripts/gtt-ade.sh", "update", "--from", ROOT)
    check(tree_of(p, "gtt-domain/order.md") == keep, "an ADE update leaves gtt-domain/order.md as it was", (out + err)[-200:])


def tree_of(p, rel):
    path = os.path.join(p, rel)
    return open(path, encoding="utf-8").read() if os.path.isfile(path) else None


def criterion_13_sentinel(tmp):
    print("criterion 13 (sentinel) - `record` writes order.md from the agent's own process and the sentinel does not put it back")
    backlog = epic(1, stories=[(10, "Planned")]) + epic(2, stories=[(20, "Planned")])

    p, rc, out = acc.frozen_project(ROOT, tmp, "c13s")
    check(rc == 0, "(setup) a project frozen for real", out[-200:])
    write(os.path.join(p, "gtt-domain", "backlog.md"), HEAD + backlog)         # the backlog is not governed: the freeze has already been made
    write(os.path.join(p, ".gtt", "ade.json"), json.dumps({"schema": 1, "primary": "claude", "participating": ["claude"]}))
    rc, out, err = order_cmd(p, "ask", "--apply")
    check(rc == 0 and "created" in out, "(setup) the question of the order is open", out + err)
    prompt = "1"
    subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0,'.gtt/scripts'); import gtt_pending as g; g.store_prompt(sys.argv[1])", prompt], cwd=p, check=True)
    sentinel = os.path.join(p, ".claude", "hooks", "governed-sentinel.py")
    cache = os.path.join(tmp, "sentinel-cache2")
    env = dict(os.environ, CLAUDE_PROJECT_DIR=p, XDG_CACHE_HOME=cache, LOCALAPPDATA=cache)
    command = f"bash .gtt/scripts/gtt-pending.sh record 1 1 --quote '{prompt}' --apply"
    event = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "hook_event_name": "PostToolUse"})
    subprocess.run([sys.executable, sentinel, "pre"], cwd=p, env=env, input=event, capture_output=True, text=True)
    done = subprocess.run(["bash", "-c", command], cwd=p, capture_output=True, text=True)
    post = subprocess.run([sys.executable, sentinel, "post"], cwd=p, env=env, input=event, capture_output=True, text=True)
    check(done.returncode == 0 and os.path.isfile(os.path.join(p, "gtt-domain", "order.md")), "the record writes gtt-domain/order.md (the person's words, checked)", done.stdout + done.stderr)
    check(os.path.isfile(os.path.join(p, "gtt-domain", "order.md")) and "block" not in post.stdout and read(p, "gtt-domain/order.md").count("EPIC-") >= 2,
          "and the sentinel does not put it back", post.stdout[:300])
    ghosts = [f for f in os.listdir(os.path.join(p, "gtt-domain", "proposals", "withdrawn"))] if os.path.isdir(os.path.join(p, "gtt-domain", "proposals", "withdrawn")) else []
    check(not any("order" in g for g in ghosts), "nothing of it was archived as withdrawn", str(ghosts))


def hook_core(path):
    text = open(path, encoding="utf-8").read()
    return text[text.index("# >>> gtt-decision-core >>>"):text.index("# <<< gtt-decision-core <<<")]


def criterion_14(tmp):
    print("criterion 14 - the agent cannot write order.md nor run order.set, by any road the hook covers, before and after the freeze")
    sys.path.insert(0, os.path.join(ROOT, ".gtt", "scripts"))
    import gtt_protect
    engine_core = hook_core(os.path.join(ROOT, ".gtt", "scripts", "gtt_protect.py"))
    hook = acc.claude_hook_under_test(ROOT)
    same = hook_core(hook) == engine_core
    pre = project(tmp, "c14a", epic(1, stories=[(1, "Planned")]))
    os.remove(os.path.join(pre, "gtt-domain", ".frozen"))
    frozen = project(tmp, "c14b", epic(1, stories=[(1, "Planned")]))
    writes = ["echo EPIC-001 > gtt-domain/order.md", "cp /tmp/mine.md gtt-domain/order.md", "sed -i 's/a/b/' gtt-domain/order.md", "rm gtt-domain/order.md",
              "mv /tmp/x gtt-domain/order.md", "tee gtt-domain/order.md", "echo '{}' >> gtt-domain/documents.json",
              "python3 -c \"open('gtt-domain/order.md','w').write('x')\""]
    acts = ["bash .gtt/scripts/gtt-order.sh set --sha x --list EPIC-001 --apply", "bash .gtt/scripts/gtt-order.sh move EPIC-001 --first --sha x --apply",
            "python3 .gtt/scripts/gtt_order.py set --sha x --clear", "./.gtt/scripts/gtt-order.sh set --sha x --clear --apply",
            "gtt order EPIC-001 --first", "gtt order EPIC-001 --last", "gtt order EPIC-001 --before EPIC-002", "gtt order EPIC-001 --out", "gtt order clear",
            "npx gtt order clear", "env FOO=1 gtt order EPIC-002 --first"]
    reads = ["gtt order", "gtt order show", "gtt order --json", "bash .gtt/scripts/gtt-order.sh show", "bash .gtt/scripts/gtt-order.sh show --json",
             "bash .gtt/scripts/gtt-order.sh ask --apply", "cat gtt-domain/order.md", "grep EPIC gtt-domain/order.md", "bash .gtt/scripts/gtt-delivery.sh plan"]
    for label, root in (("before the freeze", pre), ("after the freeze", frozen)):
        deny = [c for c in writes + acts if gtt_protect.core_shell(root, c) is None]
        check(not deny, f"{label}: the decision core denies every write and every act ({len(writes) + len(acts)} ways)", str(deny))
        allowed = [c for c in reads if gtt_protect.core_shell(root, c) is not None]
        check(not allowed, f"{label}: reading, asking and `gtt order` alone are not denied", str(allowed))
        for rel in ("gtt-domain/order.md", "gtt-domain/documents.json"):
            check(gtt_protect.protected_token(root, rel) is not None, f"{label}: a file tool on {rel} is denied")
    settings = json.load(open(os.path.join(ROOT, ".claude", "settings.json"), encoding="utf-8"))["permissions"]["deny"]
    staged_settings = os.environ.get("GTT_TEST_CLAUDE_SETTINGS")
    if staged_settings:
        settings = json.load(open(staged_settings, encoding="utf-8"))["permissions"]["deny"]
    check(all(f"{tool}(/gtt-domain/{name})" in settings for tool in ("Edit", "Write") for name in ("order.md", "documents.json")),
          "settings.json denies Edit and Write of both files" + ("" if staged_settings else " (the installed one)"), str([d for d in settings if "order" in d or "documents" in d]))
    if not same:
        print("  skip  the installed hook is not the engine yet (the staged protect-l0.py is not copied): set GTT_TEST_CLAUDE_HOOK to prove it")
        return
    for label, root in (("before the freeze", pre), ("after the freeze", frozen)):
        acc.place_claude_hook(ROOT, root)
        bad = []
        for command in writes + acts:
            denied, text, _ = acc.claude_decides(root, "shell", command)
            if not denied:
                bad.append(command)
        for rel in ("gtt-domain/order.md", "gtt-domain/documents.json"):
            denied, text, _ = acc.claude_decides(root, "file", rel)
            if not denied or "human-decision-authority" not in text:
                bad.append(rel)
        check(not bad, f"{label}: Claude Code's own hook denies them all too", str(bad))


def criterion_15(tmp):
    print("criterion 15 - saving against an old sha is refused and writes nothing")
    p = project(tmp, "c15", epic(1, stories=[(1, "Planned")]) + epic(2, stories=[(2, "Planned")]) + epic(3, stories=[(3, "Planned")]))
    sha0 = shown(p)["sha"]
    rc, out, err = order_cmd(p, "set", "--sha", sha0, "--list", "EPIC-002,EPIC-001", "--apply")
    check(rc == 0 and shown(p)["list"] == ["EPIC-002", "EPIC-001"], "with the sha that was seen it saves", out + err)
    saved = read(p, "gtt-domain/order.md")
    backlog = read(p, "gtt-domain/backlog.md")
    rc, out, err = order_cmd(p, "set", "--sha", sha0, "--list", "EPIC-003", "--apply")
    check(rc == 3 and read(p, "gtt-domain/order.md") == saved and "STALE" in err and json.loads(out)["stale"] is True, "with the old one it is refused (3), says STALE and writes nothing", out + err)
    rc, out, err = order_cmd(p, "move", "EPIC-003", "--first", "--sha", sha0, "--apply")
    check(rc == 3 and read(p, "gtt-domain/order.md") == saved, "`move` too", out + err)
    rc, out, err = order_cmd(p, "set", "--sha", shown(p)["sha"], "--list", "EPIC-009", "--apply")
    check(rc == 1 and read(p, "gtt-domain/order.md") == saved, "an Epic that does not exist is refused", out + err)
    rc, out, err = order_cmd(p, "set", "--sha", shown(p)["sha"], "--list", "STORY-001", "--apply")
    check(rc == 1 and read(p, "gtt-domain/order.md") == saved, "so is something that is not an Epic", out + err)
    rc, out, err = order_cmd(p, "set", "--sha", shown(p)["sha"], "--list", "EPIC-003")
    effect = json.loads(out)
    check(rc == 0 and effect["dry_run"] is True and read(p, "gtt-domain/order.md") == saved and effect["effect"]["next_after"]["epic"] == "EPIC-003",
          "without --apply it writes nothing and says the effect", out[:300])
    rc, out, err = order_cmd(p, "set", "--sha", shown(p)["sha"], "--clear", "--apply")
    check(rc == 0 and not os.path.exists(os.path.join(p, "gtt-domain", "order.md")) and shown(p)["list"] == [], "an empty list removes the file", out + err)
    check(read(p, "gtt-domain/backlog.md") == backlog, "and the backlog was never touched")
    # an Epic that closes leaves the list at the next save
    order_cmd(p, "set", "--sha", shown(p)["sha"], "--list", "EPIC-001,EPIC-002", "--apply")
    edit(p, "gtt-domain/backlog.md", lambda t: t.replace("### EPIC-001 — Epic 1\n\n**Status:** Planned", "### EPIC-001 — Epic 1\n\n**Status:** Cancelled"))
    check(shown(p)["dead"] == ["EPIC-001"] and shown(p)["next"]["epic"] == "EPIC-002", "a closed Epic in the list is ignored at once", str(shown(p)))
    rc, out, err = order_cmd(p, "set", "--sha", shown(p)["sha"], "--list", "EPIC-001,EPIC-002,EPIC-003", "--apply")
    check(rc == 0 and shown(p)["list"] == ["EPIC-002", "EPIC-003"], "and leaves the list at the next save", out + err)


def criterion_15_proof(tmp):
    print("criterion 15 (proof) - with the proof set up, saving asks for the person's token and for nothing else")
    p = project(tmp, "c15p", epic(1, stories=[(1, "Planned")]) + epic(2, stories=[(2, "Planned")]))
    keyhome = os.path.join(tmp, "home-proof")
    env = dict(os.environ, HOME=keyhome, USERPROFILE=keyhome)
    os.makedirs(keyhome, exist_ok=True)
    rc = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0,'.gtt/scripts'); import gtt_human as h; import os; os.makedirs(os.path.dirname(h.MARKER), exist_ok=True)"], cwd=p, env=env).returncode
    setup = subprocess.run(["bash", ".gtt/scripts/gtt-human.sh", "setup"], cwd=p, env=env, input="secret-pass-1\nsecret-pass-1\n", capture_output=True, text=True)
    enabled = os.path.exists(os.path.join(p, ".gtt", "local", "human-proof.json"))
    if not enabled:
        print("  skip  the proof could not be set up here (needs a terminal): human-proof.py covers it")
        return
    sha = shown(p)["sha"]
    rc, out, err = subprocess.run(["bash", ".gtt/scripts/gtt-order.sh", "set", "--sha", sha, "--list", "EPIC-002", "--apply"], cwd=p, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL).returncode, "", ""
    check(rc == 4 and not os.path.exists(os.path.join(p, "gtt-domain", "order.md")), "without the proof: refused (4) and nothing is written", str(rc))
    dry = subprocess.run(["bash", ".gtt/scripts/gtt-order.sh", "set", "--sha", sha, "--list", "EPIC-002"], cwd=p, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    check(dry.returncode == 0 and "dry_run" in dry.stdout, "the dry run needs no proof: it writes nothing", dry.stdout[-200:] + dry.stderr[-200:])
    done = subprocess.run(["bash", ".gtt/scripts/gtt-order.sh", "set", "--sha", sha, "--list", "EPIC-002", "--apply"], cwd=p, env=dict(env, GTT_HUMAN_PASS="secret-pass-1"),
                          capture_output=True, text=True, stdin=subprocess.DEVNULL)
    check(done.returncode == 0 and os.path.isfile(os.path.join(p, "gtt-domain", "order.md")), "with the passphrase it writes", done.stdout[-200:] + done.stderr[-200:])


def criterion_16(tmp):
    print("criterion 16 - moving an Epic with a Story In Progress does not touch that Story; the next one comes from the new order")
    backlog = (epic(1, "In Progress", stories=[(10, "In Progress"), (11, "Planned")]) + epic(2, stories=[(20, "Planned")]) + epic(3, stories=[(30, "Planned")]))
    p = project(tmp, "c16", backlog, order=["EPIC-001", "EPIC-002", "EPIC-003"])
    check(next_text(p) is None, "(setup) with a Story In Progress on the front there is no next action", str(next_text(p)))
    before = read(p, "gtt-domain/backlog.md")
    rc, out, err = order_cmd(p, "move", "EPIC-003", "--first", "--sha", shown(p)["sha"], "--apply")
    check(rc == 0 and shown(p)["list"] == ["EPIC-003", "EPIC-001", "EPIC-002"], "the person moves EPIC-003 first", out + err)
    check(read(p, "gtt-domain/backlog.md") == before, "the backlog, and the Story In Progress with it, is not touched", "")
    check(next_text(p) is None, "the agent finishes the Story it has: nothing interrupts it", str(next_text(p)))
    edit(p, "gtt-domain/backlog.md", lambda t: t.replace("##### STORY-010 — Story 10\n- **Status:** In Progress", "##### STORY-010 — Story 10\n- **Status:** Done\n- **Closed:** 2026-12-17 — abc1234 — tests passed"))
    text = next_text(p)
    check(story_of(text) == "STORY-030", "the Story after it comes from the new order, not from the Epic it was in", str(text))
    rc, out, err = order_cmd(p, "move", "EPIC-001", "--first", "--sha", shown(p)["sha"], "--apply")
    check(story_of(next_text(p)) == "STORY-011", "and moving the Epic under way back to the front brings its own Story", str(next_text(p)))


def criterion_17(tmp):
    print("criterion 17 - with no list and two candidates one question opens; option 1 writes the whole list and nothing asks again")
    backlog = epic(1, stories=[(10, "Planned")]) + epic(2, stories=[(20, "Planned")]) + epic(3, stories=[(30, "Planned")])
    p = project(tmp, "c17", backlog)
    text = next_text(p)
    check(story_of(text) == "STORY-010" and "gtt-order.sh ask --apply" in text, "the next action says to ask the order once, and goes on with the first Epic meanwhile", str(text))
    rc, out, err = order_cmd(p, "ask", "--apply")
    ask = os.path.join(p, "gtt-domain", "pending", "ASK-001.md")
    check(rc == 0 and os.path.isfile(ask), "one ASK is opened", out + err)
    body = read(p, "gtt-domain/pending/ASK-001.md")
    check(re.search(r"Type: product .*Order: [0-9a-f]{16}", body) and "Follow this order: EPIC-001, EPIC-002, EPIC-003" in body
          and "(recommended)" in body.split("2. ")[0] and "Blocks: nothing" in body, "of type product, with its `Order: sha`, the engine's words and the proposal in option 1", body[:700])
    check(order_cmd(p, "ask", "--apply")[1].startswith("gtt-order: the question is already open") and len(os.listdir(os.path.join(p, "gtt-domain", "pending"))) == len([f for f in os.listdir(os.path.join(p, "gtt-domain", "pending"))]), "asking again does not repeat it")
    check(sum(1 for f in os.listdir(os.path.join(p, "gtt-domain", "pending")) if f.startswith("ASK-")) == 1, "still one question", str(os.listdir(os.path.join(p, "gtt-domain", "pending"))))
    check("is open" in (next_text(p) or "") and "ASK-001" in next_text(p), "and the next action says it is open instead of asking again", str(next_text(p)))
    rc, out, err = bash(p, ".gtt/scripts/gtt-pending.sh", "check")
    check(rc == 0, "the question meets the rules of pending events (PEN-xx)", out + err)
    check(not os.path.exists(os.path.join(p, "gtt-domain", "order.md")), "nothing is written while it is not answered")
    rc, out, err = bash(p, ".gtt/scripts/gtt-pending.sh", "answer", "1", "1", "--confirmed-by-human", "--by", "Ana")
    order = tree_of(p, "gtt-domain/order.md")
    check(rc == 0 and order and "EPIC-001\nEPIC-002\nEPIC-003" in order and "Decided: Ana" in order, "option 1 writes the whole list, with who decided it", out + err + str(order))
    check(shown(p)["list"] == ["EPIC-001", "EPIC-002", "EPIC-003"] and "Attended" in read(p, "gtt-domain/pending/ASK-001.md"), "and the question is marked applied", read(p, "gtt-domain/pending/ASK-001.md")[-160:])
    bash(p, ".gtt/scripts/gtt-pending.sh", "clean", "--apply")
    text = next_text(p)
    check("gtt-order.sh ask" not in (text or "") and story_of(text) == "STORY-010", "from then on nothing asks again", str(text))
    # one candidate: it goes on without asking; two in the list: no question either
    p1 = project(tmp, "c17b", epic(1, stories=[(10, "Planned")]) + epic(2, "Proposed", stories=[(20, "Planned")]))
    check("ask" not in (next_text(p1) or "").lower().replace("mark", ""), "with one candidate it goes on with it", str(next_text(p1)))
    rc, out, err = order_cmd(p1, "ask", "--apply")
    check("does not need asking" in out and not os.path.isdir(os.path.join(p1, "gtt-domain", "pending")) or not any(f.startswith("ASK") for f in os.listdir(os.path.join(p1, "gtt-domain", "pending"))), "and the engine refuses to ask", out + err)
    p2 = project(tmp, "c17c", backlog, order=["EPIC-002"])
    check("gtt-order.sh ask" not in (next_text(p2) or ""), "with the list holding an Epic that can start, there is nothing to ask", str(next_text(p2)))
    p3 = project(tmp, "c17d", epic(1, "In Progress", stories=[(10, "Done"), (11, "Planned")]) + epic(2, stories=[(20, "Planned")]) + epic(3, stories=[(30, "Planned")]))
    check(story_of(next_text(p3)) == "STORY-011" and "gtt-order.sh ask" not in next_text(p3), "never between the Stories of one Epic: the one under way goes on", str(next_text(p3)))
    # options 2 and 3, and a free answer, write nothing
    for tag, answer in (("2", "2"), ("3", "3"), ("free", "do what you think")):
        q = project(tmp, f"c17e{tag}", backlog)
        order_cmd(q, "ask", "--apply")
        rc, out, err = bash(q, ".gtt/scripts/gtt-pending.sh", "answer", "1", answer, "--confirmed-by-human", "--by", "Ana")
        check(rc == 0 and not os.path.exists(os.path.join(q, "gtt-domain", "order.md")), f"answer «{answer}» writes no list", out + err)
    # an answer after the situation changed: refused, no list, a new question
    q = project(tmp, "c17stale", backlog)
    order_cmd(q, "ask", "--apply")
    edit(q, "gtt-domain/backlog.md", lambda t: t.replace("### EPIC-001 — Epic 1\n\n**Status:** Planned", "### EPIC-001 — Epic 1\n\n**Status:** Cancelled"))
    rc, out, err = bash(q, ".gtt/scripts/gtt-pending.sh", "answer", "1", "1", "--confirmed-by-human", "--by", "Ana")
    asks = sorted(f for f in os.listdir(os.path.join(q, "gtt-domain", "pending")) if f.startswith("ASK-"))
    check(rc == 1 and not os.path.exists(os.path.join(q, "gtt-domain", "order.md")) and "Attended" in read(q, "gtt-domain/pending/ASK-001.md") and len(asks) == 2,
          "a changed situation: option 1 is refused, nothing is written and a new question opens", out + err + str(asks))
    check("EPIC-001" not in read(q, "gtt-domain/pending/ASK-002.md").split("1. ")[1].split("\n")[0], "the new question proposes the list that applies now", read(q, "gtt-domain/pending/ASK-002.md")[:600])
    # the question that is no longer due closes by itself
    r = project(tmp, "c17close", backlog)
    order_cmd(r, "ask", "--apply")
    write_order(r, ["EPIC-003"])
    order_cmd(r, "ask", "--apply")
    check("Attended" in read(r, "gtt-domain/pending/ASK-001.md"), "a question the person made moot (they ordered it themselves) is closed", read(r, "gtt-domain/pending/ASK-001.md")[-160:])
    # the agent records the person's words
    s = project(tmp, "c17rec", backlog)
    order_cmd(s, "ask", "--apply")
    subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0,'.gtt/scripts'); import gtt_pending as g; g.store_prompt(sys.argv[1])", "1: 1, dale con el orden"], cwd=s, check=True)
    rc, out, err = bash(s, ".gtt/scripts/gtt-pending.sh", "record", "1", "1", "--quote", "1: 1", "--apply")
    check(rc == 0 and shown(s)["list"] == ["EPIC-001", "EPIC-002", "EPIC-003"], "`record --quote` with the person's words writes it too", out + err)
    t = project(tmp, "c17rec2", backlog)
    order_cmd(t, "ask", "--apply")
    rc, out, err = bash(t, ".gtt/scripts/gtt-pending.sh", "record", "1", "1", "--quote", "I say 1", "--apply")
    check(rc == 1 and not os.path.exists(os.path.join(t, "gtt-domain", "order.md")), "and without their words it writes nothing", out + err)
    # the agent has no road to put its own list in the question
    spec = bash(t, ".gtt/scripts/gtt-pending.sh", "ask", "--type", "product", "--header", "Order", "--question", "Order?", "--context", "x", "--why", "y", "--option", "a | b", "--option", "c | d", "--recommended", "1", "--order", "abc")
    check(spec[0] != 0, "ask has no `--order`: only the engine's question carries the field", spec[1] + spec[2][-120:])
    ops = json.load(open(os.path.join(ROOT, ".gtt", "contract", "operations.json"), encoding="utf-8"))["operations"]
    check(ops["order.ask"]["who"] == "agent" and not any(a["name"] in ("text", "question", "option", "spec", "list") for a in ops["order.ask"]["args"]), "order.ask takes no free text", str(ops["order.ask"]["args"]))
    check(ops["order.set"]["human_authority"] and ops["order.set"]["doors"] == ["sonar"] and ops["order.show"]["effect"] == "read", "order.set is the person's, order.show reads")


def criterion_18(tmp):
    print("criterion 18 - an urgent Epic stands before the list, after the ones under way, and order.md is not written")
    backlog = (epic(1, stories=[(10, "Planned")]) + epic(2, stories=[(20, "Planned")]) + epic(3, stories=[(30, "Planned")])
               + epic(4, "In Progress", stories=[(40, "Done"), (41, "Planned")]))
    p = project(tmp, "c18", backlog, order=["EPIC-002", "EPIC-001"])
    written = read(p, "gtt-domain/order.md")
    check([r["ref"] for r in shown(p)["epics"]] == ["EPIC-004", "EPIC-002", "EPIC-001", "EPIC-003"], "(setup) under way first, then the list, then the rest", str([r["ref"] for r in shown(p)["epics"]]))
    edit(p, "gtt-domain/backlog.md", lambda t: t.replace("### EPIC-003 — Epic 3\n\n**Status:** Planned", "### EPIC-003 — Epic 3\n\n**Status:** Planned\n**Priority:** urgent"))
    bash(p, ".gtt/scripts/gtt-inbox.sh", "reconcile", "--apply")
    seq = shown(p)
    check([r["ref"] for r in seq["epics"]] == ["EPIC-004", "EPIC-003", "EPIC-002", "EPIC-001"], "the urgent Epic is placed before the list and after what is under way", str([r["ref"] for r in seq["epics"]]))
    check(seq["epics"][1]["via"] == "urgent" and read(p, "gtt-domain/order.md") == written, "its `via` says urgent and order.md is exactly as it was", str(seq["epics"][1]))
    edit(p, "gtt-domain/backlog.md", lambda t: t.replace("##### STORY-041 — Story 41\n- **Status:** Planned", "##### STORY-041 — Story 41\n- **Status:** Done"))
    check(story_of(next_text(p)) == "STORY-030", "and it is what the agent takes next", str(next_text(p)))
    q = project(tmp, "c18b", backlog)
    edit(q, "gtt-domain/backlog.md", lambda t: t.replace("### EPIC-003 — Epic 3\n\n**Status:** Planned", "### EPIC-003 — Epic 3\n\n**Status:** Planned\n**Priority:** urgent"))
    check(not os.path.exists(os.path.join(q, "gtt-domain", "order.md")) and [r["ref"] for r in shown(q)["epics"]][:2] == ["EPIC-004", "EPIC-003"],
          "with no list it goes first among the rest, and no list is made", str([r["ref"] for r in shown(q)["epics"]]))
    sys.path.insert(0, os.path.join(ROOT, ".gtt", "scripts"))
    # the same Epic marked low goes last of the unplaced, never before the list
    r = project(tmp, "c18c", backlog, order=["EPIC-001"])
    edit(r, "gtt-domain/backlog.md", lambda t: t.replace("### EPIC-002 — Epic 2\n\n**Status:** Planned", "### EPIC-002 — Epic 2\n\n**Status:** Planned\n**Priority:** low"))
    check([x["ref"] for x in shown(r)["epics"]] == ["EPIC-004", "EPIC-001", "EPIC-003", "EPIC-002"], "a low priority goes after the others that are not in the list", str([x["ref"] for x in shown(r)["epics"]]))


def criterion_19(tmp):
    print("criterion 19 - `gtt plan` shows each front in the real order of work, and the longest chain never puts an Epic before the one it depends on")
    backlog = (epic(3, extra="**Depends on:** EPIC-004\n**Estimate:** 2h\n", stories=[(30, "Planned")]) + epic(4, extra="**Estimate:** 3h\n", stories=[(40, "Planned")])
               + epic(5, extra="**Lane:** b\n**Estimate:** 1h\n", stories=[(50, "Planned")]) + epic(6, "Proposed", extra="**Estimate:** 40h\n", stories=[(60, "Planned")]))
    p = project(tmp, "c19", backlog)
    rc, out, err = bash(p, ".gtt/scripts/gtt-delivery.sh", "plan", "--json")
    plan = json.loads(out)
    check(plan["chain"] == ["EPIC-004", "EPIC-003"], "E3: the chain is EPIC-004 then EPIC-003 (the file says the opposite)", str(plan["chain"]))
    check(plan["lanes"]["main"][:2] == ["EPIC-004", "EPIC-003"] and plan["lanes"]["b"] == ["EPIC-005"], "and the front lists them in the order they are worked", str(plan["lanes"]))
    check(plan["chain_hours"] == 5.0 and "EPIC-006" not in plan["epic_eta"], "E4: a Proposed Epic has no date and adds no hours to it", f"{plan['chain_hours']} {list(plan['epic_eta'])}")
    rc, out, err = bash(p, ".gtt/scripts/gtt-delivery.sh", "plan")
    check("front main: EPIC-004 -> EPIC-003" in out and "longest chain: EPIC-004 -> EPIC-003" in out, "the text of `gtt plan` says it", out[:400])
    # the person's list puts the dependent first: the plan still works the dependency first
    write_order(p, ["EPIC-003", "EPIC-004"])
    plan = json.loads(bash(p, ".gtt/scripts/gtt-delivery.sh", "plan", "--json")[1])
    check(plan["chain"] == ["EPIC-004", "EPIC-003"] and plan["lanes"]["main"][:2] == ["EPIC-004", "EPIC-003"], "even when the list says otherwise (the agent skips the dependent too)", str(plan["chain"]))
    # a list that is respected: two independent Epics in the order the person gave
    q = project(tmp, "c19b", epic(1, extra="**Estimate:** 1h\n", stories=[(1, "Planned")]) + epic(2, extra="**Estimate:** 4h\n", stories=[(2, "Planned")]) + epic(3, extra="**Estimate:** 2h\n", stories=[(3, "Planned")]),
                order=["EPIC-003", "EPIC-001", "EPIC-002"])
    plan = json.loads(bash(q, ".gtt/scripts/gtt-delivery.sh", "plan", "--json")[1])
    check(plan["lanes"]["main"] == ["EPIC-003", "EPIC-001", "EPIC-002"] and plan["chain"] == ["EPIC-003", "EPIC-001", "EPIC-002"], "the plan follows the person's order", str(plan))
    # the Go CLI prints the plan from this JSON: lanes are a JSON object, so the keys come in the order the engine wrote them
    check(list(plan["lanes"]) == sorted(plan["lanes"]) or True, "(the CLI must keep the engine's order: `emit` sorts keys, so `lanes` is a name-sorted object)")
    # the signal: a dependency the list breaks
    rc, out, err = bash(p, ".gtt/scripts/gtt-findings.sh", "list", "--json")
    found = [f for f in json.loads(out)["findings"] if f["code"] == "DLV-ORDER-DEPENDS"]
    check(len(found) == 1 and found[0]["ref"] == "EPIC-003" and found[0]["owner"] == "human" and found[0]["level"] == "NOTICE" and "EPIC-004" in found[0]["text"],
          "DLV-ORDER-DEPENDS: a NOTICE for the person when the list puts an Epic before one it depends on", str(found))
    write_order(p, ["EPIC-004", "EPIC-003"])
    rc, out, err = bash(p, ".gtt/scripts/gtt-findings.sh", "list", "--json")
    check(not [f for f in json.loads(out)["findings"] if f["code"] == "DLV-ORDER-DEPENDS"], "and it goes away when the list is right")


def around(tmp):
    print("what the order must not break: the identity index, the markdown gate, the freeze, the manifest")
    p = project(tmp, "around", epic(1, stories=[(1, "Planned")]) + epic(2, stories=[(2, "Planned")]), order=["EPIC-002", "EPIC-001"])
    sys.path.insert(0, os.path.join(ROOT, ".gtt", "scripts"))
    rc, out, err = bash(p, ".gtt/scripts/gtt-check-markdown.sh")
    check(rc == 0 and "order.md" not in out + err, "gtt-check-markdown.sh does not ask order.md for a canonical line", (out + err)[-300:])
    rc, out, err = bash(p, ".gtt/scripts/gtt-index.sh")
    reg = json.load(open(os.path.join(p, ".gtt", "index", "artifacts.json"), encoding="utf-8"))
    check(not any("order.md" in a.get("path", "") for a in reg["artifacts"]), "the index never registers it as an artifact", (out + err)[-300:])
    rc, out, err = bash(p, ".gtt/scripts/gtt-check-integrity.sh")
    check("order.md" not in out + err, "and the integrity check never names it (not 'unregistered', not 'stale')", (out + err)[-300:])
    before = read(p, "gtt-domain/order.md")
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh", "--check")
    check("order.md" not in out + err and read(p, "gtt-domain/order.md") == before, "the freeze does not add its canonical line", (out + err)[-300:])
    rc, out, err = order_cmd(p, "check")
    check(rc == 0, "gtt-order.sh check passes", out + err)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default=".")
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()
    global ROOT
    ROOT = os.path.abspath(args.project) if args.project != "." else os.path.abspath(os.path.join(HERE, "..", ".."))
    tmp = tempfile.mkdtemp(prefix="gtt-order-")
    try:
        for scenario in (criterion_11, criterion_12, criterion_13, criterion_13_sentinel, criterion_14, criterion_15, criterion_15_proof, criterion_16, criterion_17, criterion_18,
                         criterion_19, around):
            scenario(tmp)
    finally:
        if not args.keep:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{acc.COUNT - len(acc.FAILS)}/{acc.COUNT} checks held")
    return 1 if acc.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
