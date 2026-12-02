#!/usr/bin/env python3
"""GTT - the agent's work as declared operations (section 3 of the Sonar order): Stories, questions, decisions and RUN plans written
through the contract, never an Epic, never an act of the person - and each one leaves its line in the journal with the door and the ADE.

  python3 .gtt/tests/agent-ops.py

Builds a disposable demo project. Writes nothing in this repository."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys

os.environ.setdefault("GTT_SONAR_NO_WATCH", "1")
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
spec = importlib.util.spec_from_file_location("sonar_demo", os.path.join(ROOT, ".gtt", "tests", "fixtures", "sonar-demo.py"))
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)
COUNT, FAILS = 0, []
CONTEXT = "A decision for the person who was not in the session: what is being decided and what it unblocks."


def check(cond, label, detail=""):
    global COUNT
    COUNT += 1
    print(f"  ok    {label}" if cond else f"  FAIL  {label} {detail}")
    if not cond:
        FAILS.append(label)


def sh(cwd, *argv, env=None):
    return subprocess.run(["bash", *argv], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
                          env=dict(os.environ, **(env or {})))


def op(p, name, **args):
    words = [f"{k}={('true' if v is True else v)}" for k, v in args.items()]
    done = sh(p, ".gtt/scripts/gtt-contract.sh", "run", name, *words, "via=mcp", "ade=test-ade", "apply=true")
    return done.returncode, done.stdout, done.stderr


def journal(p):
    path = os.path.join(p, ".gtt", "local", "activity.jsonl")
    return [json.loads(l) for l in open(path, encoding="utf-8")] if os.path.isfile(path) else []


def sha(p, ref):
    return subprocess.run([sys.executable, "-c", f"import sys;sys.path.insert(0,'.gtt/scripts');import gtt_backlog as b;print(b.block_sha(b.DEFAULT,'{ref}'))"],
                          cwd=p, capture_output=True, text=True).stdout.strip()


def main():
    p = demo.build()
    try:
        everything(p)
    finally:
        shutil.rmtree(p, ignore_errors=True)
    print(f"\n{COUNT - len(FAILS)}/{COUNT} checks held")
    return 1 if FAILS else 0


def everything(p):
    ops = json.load(open(os.path.join(p, ".gtt", "contract", "operations.json"), encoding="utf-8"))["operations"]
    print("[catalog] what the agent's door offers")
    mine = {k for k, o in ops.items() if "mcp" in o["doors"] and o["effect"] == "write"}
    check({"story.set", "story.add", "pending.ask", "pending.decide", "pending.done", "run.plan", "inbox.triage", "inbox.propose", "idea.triage",
           "inbox.supersede"} <= mine, "the agent's work is declared, with its schema", str(sorted(mine)))
    check(all(ops[k]["who"] == "agent" and not ops[k]["human_authority"] for k in mine), "none is an act of the person")

    print("[story.set] a Story of the plan, never an Epic")
    before = open(os.path.join(p, "gtt-domain", "backlog.md"), encoding="utf-8").read()
    s = sha(p, "STORY-003")
    done = sh(p, ".gtt/scripts/gtt-contract.sh", "run", "story.set", "ref=STORY-003", f"sha={s}", 'fields={"Estimate": "3h"}')
    check(done.returncode == 0 and "dry_run" in done.stdout and open(os.path.join(p, "gtt-domain", "backlog.md"), encoding="utf-8").read() == before,
          "without apply it is a dry run", done.stdout + done.stderr)
    rc, out, err = op(p, "story.set", ref="STORY-003", sha=s, fields='{"Estimate": "3h", "Done when": "`pytest tests/test_rules.py` passes and the rules R-1 holds"}')
    after = open(os.path.join(p, "gtt-domain", "backlog.md"), encoding="utf-8").read()
    reply = json.loads(out.strip().splitlines()[-1]) if rc == 0 else {}
    check(rc == 0 and reply.get("changed") == ["Done when", "Estimate"] or reply.get("changed") == ["Estimate", "Done when"], "it writes the fields of the Story", out + err)
    check("- **Estimate:** 3h" in after and "R-1 holds" in after and after.count("##### STORY-003") == 1, "and only them")
    rc, out, err = op(p, "story.set", ref="STORY-003", sha=s, fields='{"Estimate": "9h"}')
    check(rc == 3 and "STALE" in out + err, "a block that changed since it was read is refused: nothing is written over it", out + err)
    s = sha(p, "STORY-003")
    for label, ref, fields in (("an Epic", "EPIC-002", '{"Goal": "mine"}'), ("a field that is not of a Story", "STORY-003", '{"Origin": "IDEA-001"}'),
                               ("a status that does not exist", "STORY-003", '{"Status": "Maybe"}'), ("an empty value", "STORY-003", '{"Estimate": ""}'),
                               ("a Story that is not there", "STORY-777", '{"Estimate": "1h"}')):
        mark = open(os.path.join(p, "gtt-domain", "backlog.md"), encoding="utf-8").read()
        rc, out, err = op(p, "story.set", ref=ref, sha=sha(p, ref) or "x", fields=fields)
        check(rc == 1 and open(os.path.join(p, "gtt-domain", "backlog.md"), encoding="utf-8").read() == mark, f"refused, nothing written: {label}", out + err)
    entry = [j for j in journal(p) if j.get("op") == "story.set"]
    check(len(entry) == 1 and entry[0]["actor"] == "agent" and entry[0]["via"] == "mcp" and entry[0]["ade"] == "test-ade" and entry[0]["ref"] == "STORY-003",
          "the journal says who, by which door and for what - never the content", str(entry))
    rc, out, err = op(p, "story.set", ref="STORY-004", sha=sha(p, "STORY-004"), fields='{"Status": "In Progress"}')
    check(rc == 0 and "- **Status:** In Progress" in open(os.path.join(p, "gtt-domain", "backlog.md"), encoding="utf-8").read(), "it moves a Story along", out + err)

    print("[story.add] a new Story under an Epic")
    rc, out, err = op(p, "story.add", epic="EPIC-001", title="Retry the sync", estimate="2h", implements="design/EPIC-001#F-3", done_when="`pytest tests/test_retry.py` passes", origin="IDEA-004")
    made = json.loads(out.strip().splitlines()[-1]) if rc == 0 else {}
    text = open(os.path.join(p, "gtt-domain", "backlog.md"), encoding="utf-8").read()
    check(rc == 0 and made.get("ref") == "STORY-010", "it takes the next free id (STORY-008 is retired in the demo)", out + err)
    body = text.split("##### STORY-010 — Retry the sync", 1)[-1].split("#####", 1)[0].split("###", 1)[0] if "STORY-010" in text else ""
    check("- **Status:** Planned" in body and "- **Origin:** IDEA-004" in body and "test_retry" in body, "with its fields, as Planned", body[:300])
    check(text.index("STORY-010") < text.index("### EPIC-002") and text.index("STORY-010") > text.index("STORY-009"), "inside its own Epic, after the last Story")
    checked = sh(p, ".gtt/scripts/gtt-check-backlog.sh")
    said = [l for l in (checked.stdout + checked.stderr).split("\n") if "STORY-010" in l]
    check(said and not [l for l in said if l.startswith("FAIL")] and all("not in the inbox" in l for l in said),
          "the backlog check finds nothing wrong in the new Story (only that the demo has no IDEA-004, a note; it plants other problems)", str(said))
    rc, out, err = op(p, "story.add", epic="EPIC-002", title="Conflicts of the queue")
    check(rc == 0 and "#### Stories" in open(os.path.join(p, "gtt-domain", "backlog.md"), encoding="utf-8").read().split("### EPIC-002", 1)[1], "an Epic with no Stories gets its heading", out + err)
    for label, args in (("an Epic that is not there", {"epic": "EPIC-099", "title": "x"}), ("a title with nothing", {"epic": "EPIC-001", "title": "  "}),
                        ("an origin that is not a reference", {"epic": "EPIC-001", "title": "x", "origin": "somewhere"})):
        mark = open(os.path.join(p, "gtt-domain", "backlog.md"), encoding="utf-8").read()
        rc, out, err = op(p, "story.add", **args)
        check(rc == 1 and open(os.path.join(p, "gtt-domain", "backlog.md"), encoding="utf-8").read() == mark, f"refused, nothing written: {label}", out + err)

    print("[pending] a question, a decision, and marking an answer applied")
    ask = {"type": "money", "header": "Billing in v1", "question": "Manual billing with an invoice in v1?", "context": CONTEXT, "why": "Decides if online billing enters v1.",
           "options": ["Yes, manual with invoice | I build the invoice flow.", "No, online billing from v1 | I add the payment provider first."], "recommended": 1, "blocks": "STORY-009"}
    rc, out, err = op(p, "pending.ask", spec=json.dumps(ask))
    check(rc == 0 and "ASK-" in out + err or rc == 0, "an ASK is opened from one object", out + err)
    listed = json.loads(sh(p, ".gtt/scripts/gtt-pending.sh", "list", "--json").stdout)
    rows = [r for r in listed["events"] if r["title"].startswith("Manual billing") and r["state"] == "open" and r["blocks"] == "STORY-009" and r["recommended"] == 1]
    check(len(rows) == 1, "and it is there for the person, with what it blocks and what is recommended", str(listed)[:300])
    rc, out, err = op(p, "pending.ask", spec=json.dumps(dict(ask, question="Another question that is badly made?", options=["only one"])))
    check(rc == 1, "a question the rules refuse is refused", out + err)
    rc, out, err = op(p, "pending.decide", spec=json.dumps({"affects": "security", "title": "Phone data goes unencrypted in v1", "what": "Local data stays unencrypted until v1.1.",
                                                          "why": "Encrypting needs a native build; v1 runs on Expo Go.", "where": "STORY-003"}))
    check(rc == 0, "a decision the agent took is told", out + err)
    rc, out, err = op(p, "pending.done", ref="ASK-002", where="STORY-003")
    check(rc == 1 and "no answer" in (out + err).lower(), "marking applied what the person did not answer is refused", out + err)
    ops_logged = {j.get("op") for j in journal(p) if j.get("via") == "mcp"}
    check({"pending.ask", "pending.decide"} <= ops_logged, "each one is in the journal with its door", str(ops_logged))

    print("[run.plan] a RUN written, checked and generated in one step")
    plan = {"slug": "record-the-env", "what": "Records which versions are installed", "why": "STORY-003", "changes": "none", "steps": [{"title": "List versions", "command": "python3 --version"}],
            "checks": ["python3 --version"], "next": "Read the output"}
    mark = sorted(os.listdir(os.path.join(p, "gtt-domain", "run"))) if os.path.isdir(os.path.join(p, "gtt-domain", "run")) else []
    done = sh(p, ".gtt/scripts/gtt-contract.sh", "run", "run.plan", f"spec={json.dumps(plan)}")
    check(done.returncode == 0 and "dry_run" in done.stdout and (sorted(os.listdir(os.path.join(p, "gtt-domain", "run"))) if os.path.isdir(os.path.join(p, "gtt-domain", "run")) else []) == mark,
          "without apply it writes nothing", done.stdout + done.stderr)
    rc, out, err = op(p, "run.plan", spec=json.dumps(plan))
    made = json.loads(out[out.index("{"):]) if rc == 0 and "{" in out else {}
    number = int(made.get("id", "RUN-0").split("-")[1]) if made else 0
    check(rc == 0 and made.get("ok") is True and os.path.isfile(os.path.join(p, "gtt-domain", "run", f"RUN-{number:03d}-record-the-env.sh")) and f"gtt run {number}" in json.dumps(made.get("handover")),
          "the plan and its script exist and the handover is the person's one command", out[-500:] + err)
    for label, bad in (("a step with no command", dict(plan, slug="empty-step", steps=[{"title": "x", "command": ""}])), ("no steps", dict(plan, slug="no-steps", steps=[])),
                       ("a change that does not exist", dict(plan, slug="bad-change", changes="everything")), ("a slug with capitals", dict(plan, slug="Bad Slug"))):
        rc, out, err = op(p, "run.plan", spec=json.dumps(bad))
        check(rc == 1, f"refused: {label}", out + err)
    check(sh(p, ".gtt/scripts/gtt-run.sh", "check", f"RUN-{number:03d}").returncode == 0, "and the plan passes its own review")

    print("[with the proof of the person asked for] the agent's work needs none")
    import hashlib, secrets
    os.makedirs(os.path.join(p, ".gtt", "local"), exist_ok=True)
    with open(os.path.join(p, ".gtt", "local", "human-proof.json"), "w", encoding="utf-8") as handle:
        json.dump({"schema": 1, "key_id": "x", "pass": {"rounds": 1000, "salt": "aa", "hash": hashlib.pbkdf2_hmac("sha256", b"x", b"\xaa", 1000).hex()}}, handle)
    s = sha(p, "STORY-006")
    rc, out, err = op(p, "story.set", ref="STORY-006", sha=s, fields='{"Estimate": "2h"}')
    check(rc == 0, "a Story is written", out + err)
    done = sh(p, ".gtt/scripts/gtt-contract.sh", "run", "backlog.set", "ref=STORY-006", f"sha={sha(p, 'STORY-006')}", 'fields={"Estimate": "5h"}', "apply=true", "confirmed_by_human=true")
    check(done.returncode == 4, "while the same field through the person's operation requires them", done.stdout + done.stderr)


if __name__ == "__main__":
    sys.exit(main())
