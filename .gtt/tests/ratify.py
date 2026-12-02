#!/usr/bin/env python3
"""GTT - ratifying from a page (section 5 of the Sonar order): what the person confirms is what they were shown.

  python3 .gtt/tests/ratify.py

For each act that ratifies: the dry run comes back as text, its sha256 travels with the confirmation, and the Bootstrap runs the dry run again and
refuses - writing nothing - if it is no longer the same. With the proof of the person asked for, the passphrase is still needed.
Builds disposable projects. Writes nothing in this repository."""
import hashlib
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
check, op, write, tree_hash = acc.check, acc.op, acc.write, acc.tree_hash
PASS = "correct horse 7"


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def dry(p, name, **args):
    """The dry run of an act, as the page gets it: its stdout."""
    rc, env, err = op(p, name, confirmed_by_human=True, **args)
    return rc, env.get("stdout", ""), err


def ratify(p, name, text, **args):
    return op(p, name, apply=True, confirmed_by_human=True, dry_sha=sha(text), **args)


def stale(p, name, label, text, **args):
    before = tree_hash(p)
    rc, env, err = op(p, name, apply=True, confirmed_by_human=True, dry_sha=sha(text + "x"), **args)
    check(rc == 3 and tree_hash(p) == before and "STALE" in env.get("stderr", "") + err, f"{label}: a dry run that is not the one shown is refused and nothing is written", f"rc={rc} {err[-300:]}")


def main():
    tmp = tempfile.mkdtemp(prefix="gtt-ratify-")
    try:
        everything(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{acc.COUNT - len(acc.FAILS)}/{acc.COUNT} checks held")
    return 1 if acc.FAILS else 0


def everything(tmp):
    print("[approve] an Epic, as it was shown")
    p, rc, out = acts.design_project(ROOT, tmp, "ap")
    rc, shown, err = dry(p, "epic.approve", epic="EPIC-001")
    check(rc == 0 and "@gtt · Approval" in shown and "dry run" in shown, "the dry run is the text the terminal shows", shown[-300:] + err)
    check(dry(p, "epic.approve", epic="EPIC-001")[1] == shown, "and it is the same text every time: it can be hashed")
    stale(p, "epic.approve", "approve", shown, epic="EPIC-001")
    before = tree_hash(p)
    rc, env, err = op(p, "epic.approve", apply=True, confirmed_by_human=True, epic="EPIC-001")
    check(rc == 0 and tree_hash(p) != before, "without a sha the act is as it ever was (the terminal's)", err[-300:])
    p, rc, out = acts.design_project(ROOT, tmp, "ap2")
    rc, shown, err = dry(p, "epic.approve", epic="EPIC-001")
    design = os.path.join(p, "gtt-domain", "context", "design", "EPIC-001.md")
    write(design, open(design, encoding="utf-8").read() + "\nA line somebody added while the person read.\n")     # something changed while the person read
    stale(p, "epic.approve", "approve after a change", shown, epic="EPIC-001")
    before = tree_hash(p)
    rc, env, err = ratify(p, "epic.approve", shown, epic="EPIC-001")
    check(rc == 3 and tree_hash(p) == before, "the true sha of what was shown is refused too once what it says has changed", f"rc={rc} {err[-200:]}")
    rc, shown2, err = dry(p, "epic.approve", epic="EPIC-001")
    check(shown2 != shown and "Fingerprint" in shown2, "what it says changes with what it approves", shown2[-200:])
    rc, env, err = ratify(p, "epic.approve", shown2, epic="EPIC-001")
    check(rc in (0, 1) and rc != 3, "the sha of what is shown now is accepted as seen (whether the design then passes its own checks is another matter)", f"rc={rc} {err[-200:]}")

    print("[promote] a set, as it was shown")
    p = acc.fresh(ROOT, tmp, "pr")
    note = "# Note\n\n> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md\n\nText.\n"
    write(os.path.join(p, "staged-note.md"), note)
    words = ["--topic", "A note", "--plain", "A note the test prepares so that it can be applied with one command."]
    acc.bash(p, ".gtt/scripts/gtt-stage.sh", "note", "--reason", "r", *words, "staged-note.md=docs/note.md")
    rc, shown, err = dry(p, "promotion.apply", set="note")
    check(rc == 0 and "docs/note.md" in shown and "+" in shown, "the dry run is the set and its diff", shown[-300:] + err)
    stale(p, "promotion.apply", "promote", shown, set="note")
    write(os.path.join(p, "docs", "note.md"), "somebody wrote this meanwhile\n")
    rc, env, err = ratify(p, "promotion.apply", shown, set="note")
    check(rc == 3 and open(os.path.join(p, "docs", "note.md"), encoding="utf-8").read().startswith("somebody"), "a destination that moved after it was shown is refused", f"rc={rc} {err[-200:]}")
    os.remove(os.path.join(p, "docs", "note.md"))
    rc, shown, err = dry(p, "promotion.apply", set="note")
    rc, env, err = ratify(p, "promotion.apply", shown, set="note")
    check(rc == 0 and os.path.isfile(os.path.join(p, "docs", "note.md")), "what was shown is applied", err[-300:])

    print("[undo] the last promotion, as it was shown")
    rc, shown, err = dry(p, "promotion.undo")
    check(rc == 0 and "note" in shown, "the dry run says what is put back", shown[-300:] + err)
    stale(p, "promotion.undo", "undo", shown)
    rc, env, err = ratify(p, "promotion.undo", shown)
    check(rc == 0 and not os.path.exists(os.path.join(p, "docs", "note.md")), "and it is put back", err[-300:])

    print("[run] a plan, as it was shown")
    p = acc.fresh(ROOT, tmp, "ru")
    write(os.path.join(p, "gtt-domain", "run", "RUN-001-hello.md"),
          "# RUN-001\n\n> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md\n\n- **What it does:** Writes a file\n- **Why:** STORY-001\n- **Changes:** data\n\n```gtt-run\nstep: Write | echo hi > ran.txt\nnext: Read it\n```\n")
    acc.bash(p, ".gtt/scripts/gtt-run.sh", "generate", "RUN-001", "--apply")
    rc, shown, err = dry(p, "run.execute", run="RUN-001", dry=True)
    check(rc == 0 and "RUN-001" in shown and "dry run" in shown and not os.path.exists(os.path.join(p, "ran.txt")), "the dry run shows the plan and runs nothing", shown[-300:] + err)
    stale(p, "run.execute", "run", shown, run="RUN-001")
    rc, env, err = ratify(p, "run.execute", shown, run="RUN-001")
    check(rc == 0 and os.path.isfile(os.path.join(p, "ran.txt")), "what was shown is run", f"rc={rc} {err[-300:]} {env.get('stderr', '')[-200:]}")

    print("[adopt] an ADR written by hand, as it was shown")
    p, rc, out = acts.design_project(ROOT, tmp, "ad")
    write(os.path.join(p, "gtt-domain", "adr", "ADR-009-by-hand.md"),
          "# ADR-009 — By hand\n\n> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md\n\n- Status: Draft\n\nText.\n")
    f = "gtt-domain/adr/ADR-009-by-hand.md"
    rc, shown, err = dry(p, "adr.adopt", file=f)
    check(rc == 0 and "dry run" in shown and "its text:" in shown, "the dry run says where it goes and fingerprints what it takes in", shown[-300:] + err)
    stale(p, "adr.adopt", "adopt", shown, file=f)
    rc, env, err = ratify(p, "adr.adopt", shown, file=f)
    check(rc == 0 and not os.path.exists(os.path.join(p, f)), "and it is taken in", err[-300:])

    print("[proof] with the proof of the person asked for, the sha is not enough")
    p, rc, out = acts.design_project(ROOT, tmp, "pf")
    key, salt = os.urandom(32), "aa" * 8
    os.makedirs(os.path.join(p, ".gtt", "local"), exist_ok=True)
    json.dump({"schema": 1, "key_id": "x", "pass": {"rounds": 1000, "salt": salt, "hash": hashlib.pbkdf2_hmac("sha256", PASS.encode(), bytes.fromhex(salt), 1000).hex()}},
              open(os.path.join(p, ".gtt", "local", "human-proof.json"), "w", encoding="utf-8"))
    rc, shown, err = dry(p, "epic.approve", epic="EPIC-001")
    check(rc == 0, "a dry run asks no proof", err[-200:])
    before = tree_hash(p)
    rc, env, err = ratify(p, "epic.approve", shown, epic="EPIC-001")
    check(rc == 4 and "requires a person" in env.get("stderr", "") + err and tree_hash(p) == before, "with the right sha and no passphrase: it requires a person", f"rc={rc} {err[-200:]}")
    os.environ["GTT_HUMAN_PASS"] = PASS
    try:
        rc, env, err = ratify(p, "epic.approve", shown, epic="EPIC-001")
    finally:
        os.environ.pop("GTT_HUMAN_PASS", None)
    check(rc == 0 and "**Approved:**" in open(os.path.join(p, "gtt-domain", "backlog.md"), encoding="utf-8").read(), "with both, it is done", f"rc={rc} {err[-200:]}")


if __name__ == "__main__":
    sys.exit(main())
