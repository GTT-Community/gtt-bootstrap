#!/usr/bin/env python3
"""GTT - the proof of a person (section 4.2 of the Sonar order): once a working copy asks for it, no human act writes
without it - also when the script is called directly - and the agent's shortcuts do not open it.

  python3 .gtt/tests/human-proof.py

Builds disposable projects, with a HOME of their own. Writes nothing in this repository."""
import base64
import hashlib
import hmac
import importlib.util
import json
import os
import pty
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
spec = importlib.util.spec_from_file_location("acts", os.path.join(ROOT, ".gtt", "tests", "human-acts.py"))
acts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acts)
acc = acts.acc
check, write, tree_hash = acc.check, acc.write, acc.tree_hash
PASS = "correct horse 7"


def run(cwd, argv, env=None, stdin=""):
    merged = dict(os.environ)
    for name in ("GTT_HUMAN_PASS", "GTT_HUMAN_PROOF"):
        merged.pop(name, None)
    merged.update(env or {})
    done = subprocess.run(["bash", *argv], cwd=cwd, input=stdin, capture_output=True, text=True, encoding="utf-8", errors="replace", env=merged)
    return done.returncode, done.stdout + done.stderr


def setup(project, answers):
    """`gtt-human.sh setup` on a real terminal, typing the answers: the way the person does it."""
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(project)
        os.execvp("bash", ["bash", ".gtt/scripts/gtt-human.sh", "setup"])
    said, left, deadline = b"", list(answers), time.time() + 60
    while time.time() < deadline:
        try:
            chunk = os.read(fd, 1024)
        except OSError:
            break
        if not chunk:
            break
        said += chunk
        if left and said.rstrip().endswith(b":"):
            time.sleep(0.2)                          # getpass turns the echo off after it writes the question
            os.write(fd, (left.pop(0) + "\n").encode())
            said += b"\n[answered]"
    _, status = os.waitpid(pid, 0)
    return os.waitstatus_to_exitcode(status), said.decode(errors="replace")


def sign(project, op, args, home, at=None, nonce=None, key=None):
    """What the `gtt` command and Sonar do: the engine in the Bootstrap only verifies."""
    if key is None:
        with open(os.path.join(home, ".gtt", "human", "key"), encoding="utf-8") as handle:
            key = bytes.fromhex(handle.read().strip())
    payload = {"op": op, "args": args, "project": hashlib.sha256(os.path.realpath(project).encode()).hexdigest()[:16],
               "at": at if at is not None else time.time(), "nonce": nonce or secrets.token_hex(12)}
    part = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    return f"v1.{part}.{hmac.new(key, part.encode(), hashlib.sha256).hexdigest()}"


def refused(rc, said):
    return rc == 4 and "requires a person" in said


def act(project, label, argv, stdin=""):
    """One human act: refused with nothing written without a proof, done with the passphrase."""
    before = tree_hash(project)
    rc, said = run(project, argv, stdin=stdin)
    check(refused(rc, said) and tree_hash(project) == before, f"{label}: called directly with no proof it requires a person and writes nothing",
          f"rc={rc} {said[-500:]}")
    rc, said = run(project, argv, env={"GTT_HUMAN_PASS": PASS}, stdin=stdin)
    check(rc == 0 and tree_hash(project) != before, f"{label}: with the person's passphrase it is done", f"rc={rc} {said[-600:]}")


def entry(said):
    return re.search(r"IDEA-\d+", said).group(0)


def main():
    tmp = tempfile.mkdtemp(prefix="gtt-human-proof-")
    home = os.path.join(tmp, "home")
    os.makedirs(home)
    os.environ["HOME"] = home
    os.environ.pop("XDG_CACHE_HOME", None)
    try:
        everything(tmp, home)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{acc.COUNT - len(acc.FAILS)}/{acc.COUNT} checks held")
    return 1 if acc.FAILS else 0


def everything(tmp, home):
    print("[off] a working copy that never set it up works as before")
    p, rc, out = acts.design_project(ROOT, tmp, "proof")
    rc, said = run(p, [".gtt/scripts/gtt-inbox.sh", "add", "before the setup", "--apply"])
    check(rc == 0, "with no proof set up, an act is not asked for one", said)
    rc, said = run(p, [".gtt/scripts/gtt-human.sh", "setup"], stdin=f"{PASS}\n{PASS}\n")
    check(rc == 4 and not os.path.exists(os.path.join(p, ".gtt", "local", "human-proof.json")),
          "setup is not done from a pipe: it is typed on a terminal", said)

    print("[setup] the person types it")
    rc, said = setup(p, ["short", "short"])
    check(rc == 1 and not os.path.exists(os.path.join(p, ".gtt", "local", "human-proof.json")), "a short passphrase is refused", said)
    rc, said = setup(p, [PASS, PASS + "x"])
    check(rc == 1 and not os.path.exists(os.path.join(p, ".gtt", "local", "human-proof.json")), "two different ones are refused", said)
    rc, said = setup(p, [PASS, PASS])
    marker = os.path.join(p, ".gtt", "local", "human-proof.json")
    key = os.path.join(home, ".gtt", "human", "key")
    check(rc == 0 and os.path.isfile(marker) and os.path.isfile(key), "setup creates the key and the record of the working copy", said)
    check(os.stat(key).st_mode & 0o777 == 0o600 and PASS not in open(marker, encoding="utf-8").read() + open(key, encoding="utf-8").read(),
          "the key is only the person's and the passphrase is written nowhere")

    print("[acts] every act of the person, called directly")
    act(p, "inbox.add", [".gtt/scripts/gtt-inbox.sh", "add", "an idea of mine", "--apply"])
    rc, said = run(p, [".gtt/scripts/gtt-inbox.sh", "add", "a second idea", "--apply"], env={"GTT_HUMAN_PASS": PASS})
    ref = entry(said)
    act(p, "inbox.park", [".gtt/scripts/gtt-inbox.sh", "park", ref, "--apply"])
    act(p, "inbox.reopen", [".gtt/scripts/gtt-inbox.sh", "reopen", ref, "--apply"])
    act(p, "inbox.drop", [".gtt/scripts/gtt-inbox.sh", "drop", ref, "--apply"])
    act(p, "idea.add", [".gtt/scripts/gtt-idea.sh", "add", "an idea by the old command", "--apply"])
    rc, said = run(p, [".gtt/scripts/gtt-idea.sh", "add", "one more", "--apply"], env={"GTT_HUMAN_PASS": PASS})
    old = entry(said)
    act(p, "idea.park", [".gtt/scripts/gtt-idea.sh", "park", old, "--apply"])
    act(p, "idea.drop", [".gtt/scripts/gtt-idea.sh", "drop", old, "--apply"])
    act(p, "change.request", [".gtt/scripts/gtt-change.sh", "request", "--change", "Move the sessions", "--reason", "scale", "--apply"])
    write(os.path.join(p, "gtt-domain", "adr", "ADR-009-by-hand.md"),
          "# ADR-009 — By hand\n\n> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md\n\n- Status: Draft\n\nText.\n")
    act(p, "adr.adopt", [".gtt/scripts/gtt-inbox.sh", "adr-adopt", "gtt-domain/adr/ADR-009-by-hand.md", "--apply"])
    act(p, "adr.new", [".gtt/scripts/gtt-inbox.sh", "adr-new", "A decision of mine", "--apply"])

    sha = subprocess.run([sys.executable, "-c", "import sys;sys.path.insert(0,'.gtt/scripts');import gtt_backlog as b;print(b.block_sha(b.DEFAULT,'EPIC-001'))"],
                         cwd=p, capture_output=True, text=True).stdout.strip()
    act(p, "backlog.set", [".gtt/scripts/gtt-backlog.sh", "set", "EPIC-001", "--sha", sha, "--fields", json.dumps({"Goal": "Shops handle orders"}), "--apply"])
    act(p, "epic.approve", [".gtt/scripts/gtt-approve.sh", "EPIC-001", "--confirmed"])

    note = "# Note\n\n> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md\n\nText.\n"
    write(os.path.join(p, "staged-note.md"), note)
    words = ["--topic", "A note", "--plain", "A note the test prepares so that it can be applied with one command."]
    run(p, [".gtt/scripts/gtt-stage.sh", "note", "--reason", "r", *words, "staged-note.md=docs/note.md"])
    act(p, "promotion.apply", [".gtt/scripts/gtt-promote.sh", "note", "--confirmed"])
    act(p, "promotion.undo", [".gtt/scripts/gtt-change.sh", "undo", "--apply"])
    run(p, [".gtt/scripts/gtt-stage.sh", "note2", "--reason", "r", *words, "staged-note.md=docs/note.md"])
    run(p, [".gtt/scripts/gtt-promote.sh", "note2", "--confirmed"], env={"GTT_HUMAN_PASS": PASS})
    before = tree_hash(p)
    rc, said = run(p, [".gtt/scripts/gtt-promote.sh", "--undo", "note2"])
    check(refused(rc, said) and tree_hash(p) == before, "promotion.undo by its other spelling requires a person too", f"rc={rc} {said[-400:]}")
    run(p, [".gtt/scripts/gtt-stage.sh", "gone", "--reason", "r", *words, "staged-note.md=docs/other.md"])
    act(p, "proposal.withdraw", [".gtt/scripts/gtt-change.sh", "withdraw", "gone", "--apply"])

    prop = acc_prop(p)
    rev = subprocess.run([sys.executable, "-c", "import sys,json;sys.path.insert(0,'.gtt/scripts');import gtt_pending as g;"
                          "print([e['number'] for e in g.events(g.contract()) if e['kind']=='REV' and not e['attended']][-1])"],
                         cwd=p, capture_output=True, text=True).stdout.strip()
    act(p, "pending.answer", [".gtt/scripts/gtt-pending.sh", "answer", f"REV-{int(rev):03d}", "1", "--confirmed-by-human", "--confirmed"])
    accepted = subprocess.run([sys.executable, "-c", "import sys;sys.path.insert(0,'.gtt/scripts');import gtt_inbox as i;c=i.contract();"
                               "print([e['ref'] for e in i.entries(c) if e['kind']=='PROP' and e['stage']=='accepted'][-1])"],
                              cwd=p, capture_output=True, text=True).stdout.strip()
    act(p, "inbox.priority", [".gtt/scripts/gtt-inbox.sh", "priority", accepted, "urgent", "--apply"])

    write(os.path.join(p, "gtt-domain", "run", "RUN-001-inherit.md"),
          "# RUN-001\n\n> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md\n\n"
          "- **What it does:** Records what a step of a run inherits\n- **Why:** STORY-001\n- **Changes:** data\n\n"
          "```gtt-run\nstep: Look | env > inherited.txt\nnext: Nothing\n```\n")
    rc, said = run(p, [".gtt/scripts/gtt-run.sh", "generate", "RUN-001", "--apply"])
    before = tree_hash(p)
    rc, said = run(p, [".gtt/scripts/gtt-run.sh", "execute", "RUN-001", "--confirmed-by-human", "--confirmed"])
    check(refused(rc, said) and tree_hash(p) == before, "run.execute: with no proof it requires a person and runs nothing", f"rc={rc} {said[-700:]}")
    rc, said = run(p, [".gtt/scripts/gtt-run.sh", "execute", "RUN-001", "--confirmed-by-human", "--confirmed"], env={"GTT_HUMAN_PASS": PASS})
    inherited = os.path.join(p, "inherited.txt")
    seen = open(inherited, encoding="utf-8").read() if os.path.isfile(inherited) else None
    check(rc == 0 and seen is not None, "run.execute: with the passphrase it runs", f"rc={rc} {said[-900:]}")
    check(seen is not None and PASS not in seen and "GTT_HUMAN_" not in seen,
          "what a run's step inherits carries no proof: the agent writes those steps", (seen or "")[:200])

    glossary = os.path.join(p, "gtt-domain", "context", "glossary.md")
    write(glossary, open(glossary, encoding="utf-8").read() + "\nchanged outside the flow\n")
    run(p, [".gtt/scripts/gtt-observe.sh", "observe"])
    listed = subprocess.run(["bash", ".gtt/scripts/gtt-observe.sh", "backlog", "--json"], cwd=p, capture_output=True, text=True).stdout
    ids = sorted(set(re.findall(r"OBS-\d+", listed)))
    if ids:
        for verb in ("defer", "accept", "reject"):
            act(p, f"governance.{verb}", [".gtt/scripts/gtt-observe.sh", verb, ids[0], "--by", "Ana", "--apply"])
    else:
        check(False, "(an observation to decide was expected)", listed[:300])
    before = tree_hash(p)
    rc, said = run(p, [".gtt/scripts/gtt-freeze.sh"])
    check(refused(rc, said) and tree_hash(p) == before, "freeze: with no proof it requires a person and writes nothing", f"rc={rc} {said[-500:]}")
    rc, said = run(p, [".gtt/scripts/gtt-freeze.sh", "--check"])
    check("requires a person" not in said, "freeze --check writes nothing and asks nothing", said[-300:])

    print("[shortcuts] what an agent would try")
    add = [".gtt/scripts/gtt-inbox.sh", "add", "x", "--apply"]
    def no(label, argv, env):
        before = tree_hash(p)
        rc, said = run(p, argv, env=env)
        check(refused(rc, said) and tree_hash(p) == before, label, f"rc={rc} {said[-400:]}")
    no("a wrong passphrase", add, {"GTT_HUMAN_PASS": "something else 9"})
    other = os.path.join(tmp, "other-home")
    os.makedirs(os.path.join(other, ".gtt", "human"))
    mine = secrets.token_bytes(32)
    write(os.path.join(other, ".gtt", "human", "key"), mine.hex() + "\n")
    no("another HOME with a key of its own", add, {"HOME": other, "GTT_HUMAN_PROOF": sign(p, "inbox.add", {}, home, key=mine)})
    no("a proof signed with a made-up key", add, {"GTT_HUMAN_PROOF": sign(p, "inbox.add", {}, home, key=secrets.token_bytes(32))})
    no("an old proof", add, {"GTT_HUMAN_PROOF": sign(p, "inbox.add", {}, home, at=time.time() - 600)})
    no("a proof for another project", add, {"GTT_HUMAN_PROOF": sign(tmp, "inbox.add", {}, home)})
    no("a proof for another act", add, {"GTT_HUMAN_PROOF": sign(p, "inbox.park", {}, home)})
    no("the key alone never ratifies", [".gtt/scripts/gtt-freeze.sh"], {"GTT_HUMAN_PROOF": sign(p, "freeze", {}, home)})
    no("saying GTT_HUMAN_ACT is not a proof", [".gtt/scripts/gtt-freeze.sh"], {"GTT_HUMAN_ACT": "freeze"})

    rc, said = run(p, add, env={"GTT_HUMAN_PASS": "", "GTT_HUMAN_PROOF": sign(p, "inbox.add", {}, home)})
    check(rc == 0, "an empty passphrase variable does not undo a good signed proof", said[-400:])
    token = sign(p, "inbox.add", {}, home)
    rc, said = run(p, add, env={"GTT_HUMAN_PROOF": token})
    check(rc == 0, "a signed proof does an ordinary act", said[-400:])
    no("and the same proof is not good twice", add, {"GTT_HUMAN_PROOF": token})

    print("[contract] the door the `gtt` command and Sonar use")
    contract = [".gtt/scripts/gtt-contract.sh", "run", "inbox.add", "text=through the contract", "apply=true", "confirmed_by_human=true"]
    no("`confirmed_by_human=true` from any caller is not enough", contract, {})
    no("a proof signed for other arguments", contract,
       {"GTT_HUMAN_PROOF": sign(p, "inbox.add", {"text": "something else", "apply": "true"}, home)})
    before = tree_hash(p)
    rc, said = run(p, contract, env={"GTT_HUMAN_PROOF": sign(p, "inbox.add", {"text": "through the contract", "apply": "true"}, home)})
    check(rc == 0 and tree_hash(p) != before, "a proof for these arguments does it", f"rc={rc} {said[-500:]}")
    rc, said = run(p, [".gtt/scripts/gtt-contract.sh", "run", "inbox.add", "text=a dry run", "confirmed_by_human=true"])
    check(rc == 0, "a dry run writes nothing and asks no proof", said[-300:])

    print("[sources] registering a document after the freeze is the person's, and opens its request in the same act")
    for name in ("one", "two", "three"):
        write(os.path.join(p, "docs", f"doc-{name}.md"), f"# Document {name}\n\nText.\n")
    ideas = lambda: set(os.listdir(os.path.join(p, "docs", "ideas"))) if os.path.isdir(os.path.join(p, "docs", "ideas")) else set()
    before_ideas = ideas()
    act(p, "source.add", [".gtt/scripts/gtt-source.sh", "add", "docs/doc-one.md", "--id", "DOC-1", "--apply"])
    new = sorted(ideas() - before_ideas)
    check(os.path.isfile(os.path.join(p, "docs", "sources", "DOC-1", "v1", "doc-one.md")) and len(new) == 1
          and re.search(r"(Sobre|About): SOURCE:DOC-1", open(os.path.join(p, "docs", "ideas", new[0]), encoding="utf-8").read()),
          "source.add: one proof, one act: the copy is registered and the request `Sobre: SOURCE:DOC-1` is opened with it", str(new))
    act(p, "source.adopt", [".gtt/scripts/gtt-source.sh", "adopt", "docs/doc-two.md", "--id", "DOC-2", "--apply"])
    check(any(r["id"] == "DOC-2" for r in json.load(open(os.path.join(p, "gtt-domain", "documents.json"), encoding="utf-8"))["registered"]),
          "source.adopt: in place after the freeze it is recorded in documents.json")
    act(p, "source.use", [".gtt/scripts/gtt-source.sh", "use", "DOC-2", "--mode", "reference", "--apply"])
    act(p, "source.hide", [".gtt/scripts/gtt-source.sh", "hide", "docs/doc-three.md", "--apply"])
    rc, said = run(p, [".gtt/scripts/gtt-source.sh", "add", "docs/doc-three.md", "--id", "DOC-3"])
    check(rc == 0 and "requires a person" not in said, "a dry run of source.add writes nothing and asks nothing", said[-300:])
    args = {"file": "docs/doc-three.md", "id": "DOC-3", "apply": "true"}
    contract = [".gtt/scripts/gtt-contract.sh", "run", "source.add", "file=docs/doc-three.md", "id=DOC-3", "apply=true", "confirmed_by_human=true"]
    before = tree_hash(p)
    rc, said = run(p, contract)
    check(rc == 4 and tree_hash(p) == before, "through the contract: `confirmed_by_human=true` alone is not enough once frozen", said[-300:])
    rc, said = run(p, contract, env={"GTT_HUMAN_PROOF": sign(p, "source.add", {"file": "docs/other.md", "id": "DOC-3", "apply": "true"}, home)})
    check(rc == 4 and tree_hash(p) == before, "a proof signed for another file is refused", said[-300:])
    rc, said = run(p, contract, env={"GTT_HUMAN_PROOF": sign(p, "source.add", args, home)})
    check(rc == 0 and os.path.isfile(os.path.join(p, "docs", "sources", "DOC-3", "v1", "doc-three.md")) and "about SOURCE:DOC-3" in said,
          "a proof signed for source.add covers the registration AND the request it opens (no second proof)", said[-400:])

    print("[every act] no human act of the catalog is left without the check")
    ops = json.load(open(os.path.join(p, ".gtt", "contract", "operations.json"), encoding="utf-8"))["operations"]
    sources = "".join(open(os.path.join(ROOT, ".gtt", "scripts", f), encoding="utf-8").read()
                      for f in os.listdir(os.path.join(ROOT, ".gtt", "scripts")) if f.endswith((".py", ".sh")) and f != "gtt_human.py")
    for op_id, op in sorted(ops.items()):
        if not op["human_authority"]:
            continue
        verb = op_id.split(".")[-1]
        named = f'"{op_id}"' in sources or f"require {op_id}" in sources or (op_id == "freeze" and "require freeze" in sources) \
            or (op_id.startswith("governance.") and 'f"governance.{args.command}"' in sources) \
            or (op_id in ("inbox.park", "inbox.drop", "inbox.reject", "idea.park", "idea.drop") and f'"inbox.{verb}"' in sources)
        check(named, f"{op_id} asks for the proof where it writes")

    print("[off again]")
    rc, said = run(p, [".gtt/scripts/gtt-human.sh", "disable"])
    check(rc == 4 and os.path.isfile(marker), "it is not turned off without the passphrase", said)
    rc, said = run(p, [".gtt/scripts/gtt-human.sh", "disable"], env={"GTT_HUMAN_PASS": PASS})
    check(rc == 0 and not os.path.isfile(marker), "and with it, it is", said)


def acc_prop(p):
    """A proposal waiting for the person: its REV is open."""
    write(os.path.join(p, "gtt-domain", "proposals", "drafts", "term.md"),
          "Proposed Context Change\n\n> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md\n\n"
          "In plain words: the team wants this change so the project and the people who read it speak the same words.\n"
          "File: gtt-domain/context/glossary.md\nCurrent statement: order\nSuggested change: add a term\nReason: new word\nImpact: low\nRisk: low\n")
    rc, said = run(p, [".gtt/scripts/gtt-inbox.sh", "add", "Change a term", "--apply"], env={"GTT_HUMAN_PASS": PASS})
    run(p, [".gtt/scripts/gtt-inbox.sh", "propose", "--file", "gtt-domain/proposals/drafts/term.md", "--level", "spec", "--form", "2",
            "--origin", entry(said), "--slug", "term", "--apply"])
    return True


if __name__ == "__main__":
    sys.exit(main())
