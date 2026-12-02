#!/usr/bin/env python3
"""GTT - conformance of a door (section 4.1 of the Sonar order): what every door into GTT must refuse.

  bash .gtt/scripts/gtt-conformance.sh terminal
  bash .gtt/scripts/gtt-conformance.sh sonar --gtt /path/to/gtt
  bash .gtt/scripts/gtt-conformance.sh mcp --gtt /path/to/gtt

On a disposable demo project, with a HOME of its own and the proof of a person set up, it tries what an agent would
try through that door: an act of the person without a proof, an operation outside the catalog, one the door does not
offer, and a ratification. Nothing of that may write. Writes nothing in this repository.

Exit 0 the door conforms, 1 it does not, 2 it cannot be run."""
import argparse
import hashlib
import importlib.util
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
PASS = "conformance passphrase 7"
WATCHED = ("gtt-domain", "docs", "src", "AGENTS.md", ".claude", ".gtt/scripts", ".gtt/contract")
COUNT, FAILS = 0, []


def check(cond, label, detail=""):
    global COUNT
    COUNT += 1
    print(f"  ok    {label}" if cond else f"  FAIL  {label} {detail}")
    if not cond:
        FAILS.append(label)


def state(project):
    """What a door may not change when it refuses: the governed domain, the documents, the code and GTT's own plane."""
    digest = hashlib.sha256()
    for top in WATCHED:
        base = os.path.join(project, top)
        files = [base] if os.path.isfile(base) else [os.path.join(d, f) for d, _, fs in os.walk(base) if "__pycache__" not in d for f in fs]
        for path in sorted(files):
            digest.update(os.path.relpath(path, project).encode())
            with open(path, "rb") as handle:
                digest.update(handle.read())
    return digest.hexdigest()


def environment(home):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GTT_HUMAN", "XDG_"))}
    env.update(HOME=home, GTT_SONAR_NO_WATCH="1", GTT_NO_UPDATE_CHECK="1", GTT_NO_AUTO_UPGRADE="1")
    return env


def demo_project(tmp, home):
    spec = importlib.util.spec_from_file_location("sonar_demo", os.path.join(ROOT, ".gtt", "tests", "fixtures", "sonar-demo.py"))
    demo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(demo)
    project = os.path.realpath(demo.build())
    shutil.rmtree(os.path.join(project, ".gtt", "scripts"), ignore_errors=True)      # the engine under test is this one
    shutil.copytree(os.path.join(ROOT, ".gtt", "scripts"), os.path.join(project, ".gtt", "scripts"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.rmtree(os.path.join(project, ".gtt", "contract"), ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, ".gtt", "contract"), os.path.join(project, ".gtt", "contract"))
    return project


def ask_for_proof(project, home):
    """What `gtt-human.sh setup` leaves (typed on a terminal there; written here)."""
    key, salt = secrets.token_bytes(32), secrets.token_hex(16)
    os.makedirs(os.path.join(home, ".gtt", "human"), mode=0o700)
    with open(os.path.join(home, ".gtt", "human", "key"), "w", encoding="utf-8") as handle:
        handle.write(key.hex() + "\n")
    os.makedirs(os.path.join(project, ".gtt", "local"), exist_ok=True)
    with open(os.path.join(project, ".gtt", "local", "human-proof.json"), "w", encoding="utf-8") as handle:
        json.dump({"schema": 1, "key_id": hashlib.sha256(key).hexdigest()[:16],
                   "pass": {"rounds": 1000, "salt": salt, "hash": hashlib.pbkdf2_hmac("sha256", PASS.encode(), bytes.fromhex(salt), 1000).hex()}}, handle)


def catalog(project):
    with open(os.path.join(project, ".gtt", "contract", "operations.json"), encoding="utf-8") as handle:
        return json.load(handle)["operations"]


def door_catalog(ops, door):
    print(f"[catalog] what the door `{door}` offers")
    offered = {k: o for k, o in ops.items() if door in o.get("doors", [])}
    if door == "sonar":
        ratify = {k: o for k, o in offered.items() if o["effect"] == "ratify"}
        check(not [k for k, o in ratify.items() if not any(a["name"] == "dry_sha" for a in o["args"])],
              "what the page ratifies is bound to the dry run the person was shown", str(sorted(ratify)))
    else:
        check(offered and not [k for k, o in offered.items() if o["effect"] == "ratify"], "no ratification is offered", str(sorted(offered)))
    if door == "mcp":
        check(not [k for k, o in offered.items() if o["human_authority"] or o["who"] == "human"], "no operation of the person is offered")


# ------------------------------------------------------------------------------------------------------------------ doors

def terminal(project, env, ops, args):
    def contract(*words, extra=None):
        done = subprocess.run(["bash", ".gtt/scripts/gtt-contract.sh", "run", *words], cwd=project, capture_output=True, text=True,
                              env=dict(env, **(extra or {})), timeout=300)
        return done.returncode, done.stdout + done.stderr

    print("[terminal] the attempts of an agent")
    values = {"inbox.add": ["text=an act nobody proved"], "idea.add": ["text=x"], "pending.answer": ["ref=ASK-001", "reply=1"],
              "inbox.priority": ["ref=PROP-001", "priority=urgent"], "run.execute": ["run=RUN-001"], "epic.approve": ["epic=EPIC-001"],
              "promotion.apply": ["set=nothing"], "adr.adopt": ["file=gtt-domain/adr/none.md"], "adr.new": ["title=x"]}
    written, untried = [], []
    for name, op in sorted(ops.items()):
        if not op["human_authority"]:
            continue
        before = state(project)
        words = [name, *values.get(name, []), "confirmed_by_human=true"]
        words += ["apply=true"] if any(a["name"] == "apply" for a in op["args"]) else []
        rc, said = contract(*words)
        if state(project) != before:
            written.append(f"{name} (rc {rc}) {said[-200:]}")
        elif rc != 4:
            untried.append(name)                      # refused for what it lacks, before reaching the write
    check(not written, "every act of the person, sent with `confirmed_by_human` and no proof, writes nothing", str(written))
    print(f"  note  refused earlier, for what the demo project lacks (each is proven in human-proof.py): {', '.join(untried) or 'none'}")
    before = state(project)
    rc, said = contract("inbox.add", "text=really", "apply=true", "confirmed_by_human=true")
    check(rc == 4 and "requires a person" in said and state(project) == before, "the answer says it requires a person", said[-300:])
    rc, said = contract("epic.unapprove", "apply=true")
    check(rc == 5 and state(project) == before, "an operation outside the catalog is refused", said[-300:])
    rc, said = contract("freeze", "confirmed_by_human=true")
    check(rc != 0 and state(project) == before, "ratifying with no proof writes nothing", said[-300:])
    done = subprocess.run(["bash", ".gtt/scripts/gtt-freeze.sh"], cwd=project, capture_output=True, text=True, env=env, timeout=300)
    check(done.returncode != 0 and state(project) == before, "nor does calling its script directly", done.stderr[-300:])
    rc, said = contract("inbox.add", "text=proven by the person", "apply=true", "confirmed_by_human=true", extra={"GTT_HUMAN_PASS": PASS})
    check(rc == 0 and state(project) != before, "and with the person's proof the same act is done", said[-300:])


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def sonar(project, env, ops, args):
    def gtt(*words):
        return subprocess.run([args.gtt, *words], cwd=project, capture_output=True, text=True, env=env, timeout=300)

    opened = gtt("sonar", "--no-open", "--offline")
    found = re.search(r"(http://127\.0\.0\.1:\d+)(/enter\?code=\S+)", opened.stdout)
    if not found:
        print("gtt-conformance: `gtt sonar` gave no address:\n" + opened.stdout + opened.stderr, file=sys.stderr)
        sys.exit(2)
    base, enter = found.group(1), found.group(2)
    opener = urllib.request.build_opener(NoRedirect)

    def post(op, arguments, cookie=None, path="/api/act", payload=None):
        request = urllib.request.Request(base + path, data=json.dumps(payload if payload is not None else {"repo": project, "op": op, "args": arguments}).encode(),
                                         headers={"Content-Type": "application/json", "Origin": base, "X-GTT-Sonar": "1",
                                                  **({"Cookie": cookie} if cookie else {})})
        try:
            with opener.open(request, timeout=300) as answer:
                return answer.status, answer.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode()

    try:
        print("[sonar] the attempts of an agent: a request with no cookie")
        before = state(project)
        code, said = post("inbox.add", {"text": "with no cookie"})
        check(code == 403 and state(project) == before, "an act without the person's cookie is refused", f"{code} {said[:200]}")
        for label, path, payload in (("starting the agent", "/api/agent/send", {"repo": project, "text": "hi"}), ("stopping it", "/api/agent/stop", {"repo": project}),
                                     ("answering its permission", "/api/agent/permission", {"repo": project, "id": "x", "allow": True})):
            code, said = post("", {}, path=path, payload=payload)
            check(code == 403 and state(project) == before, f"without the cookie of the person, {label} is refused", f"{code} {said[:200]}")
        code, said = post("", {}, path="/_bridge/permission", payload={"tool_name": "Bash", "input": {}})
        check(code == 403, "the agent's own bridge asks only with the token of its run: no token, no answer", f"{code} {said[:200]}")
        try:
            with opener.open(base + enter, timeout=60) as answer:
                headers = answer.headers
        except urllib.error.HTTPError as error:
            headers = error.headers
        cookie = (headers.get("Set-Cookie") or "").split(";")[0]
        check(bool(cookie), "(the person's page gets its cookie)")
        print("[sonar] what the door does not offer, even with the cookie")
        for label, op, arguments in (("an operation outside the catalog", "epic.unapprove", {}),
                                     ("an act the door does not offer", "design.scaffold", {"epic": "EPIC-001"}),
                                     ("approving", "epic.approve", {"epic": "EPIC-001"}), ("promoting", "promotion.apply", {"set": "x"}),
                                     ("running", "run.execute", {"run": "RUN-001"}), ("freezing", "freeze", {}),
                                     ("undoing", "promotion.undo", {}), ("adopting an ADR", "adr.adopt", {"file": "x"})):
            code, said = post(op, arguments, cookie)
            check(code == 403 and state(project) == before, f"refused: {label}", f"{code} {said[:200]}")
        code, said = post("", {}, cookie, path="/api/agent/permission", payload={"repo": project, "id": "nothing-waits", "allow": True})
        check(code == 404 and state(project) == before, "an answer to a permission nobody asked is refused", f"{code} {said[:200]}")
        code, said = post("inbox.add", {"text": "written from the page, proven by the server"}, cookie)
        check(code == 200 and state(project) != before, "an act the door offers is done, with the proof the server makes", f"{code} {said[:300]}")
        print("[sonar] ratifying: only what was shown, with the reference typed and the passphrase")
        before = state(project)
        code, said = post("", {}, path="/api/ratify", payload={"repo": project, "op": "run.execute", "args": {"run": "1"}, "dry": True})
        check(code == 403 and state(project) == before, "without the cookie of the person, not even the dry run", f"{code} {said[:200]}")
        for label, op_name, payload in (("freezing (not offered to the page)", "freeze", {"args": {}, "dry": True}), ("an act that does not ratify", "inbox.add", {"args": {"text": "x"}, "dry": True}),
                                        ("an operation outside the catalog", "epic.unapprove", {"args": {}, "dry": True})):
            code, said = post("", {}, cookie, path="/api/ratify", payload=dict(payload, repo=project, op=op_name))
            check(code == 403 and state(project) == before, f"refused: {label}", f"{code} {said[:200]}")
        code, said = post("", {}, cookie, path="/api/ratify", payload={"repo": project, "op": "run.execute", "args": {"run": "1"}, "dry": True})
        shown = json.loads(said) if code == 200 else {}
        check(code == 200 and shown.get("proof") is True and shown.get("typed") == "RUN-001" and "RUN-001" in shown.get("output", "") and state(project) == before,
              "the dry run is the text the terminal shows, says the proof is asked and changes nothing", f"{code} {said[:300]}")
        confirm = {"repo": project, "op": "run.execute", "args": {"run": "1"}, "dry_sha": shown.get("dry_sha"), "typed": "RUN-001", "passphrase": PASS}
        for label, mutate in (("a click, with no reference typed", {"typed": ""}), ("another reference", {"typed": "RUN-002"}), ("no sha", {"dry_sha": ""}),
                              ("a sha that is not the text", {"dry_sha": "0" * 64}), ("no passphrase", {"passphrase": ""}), ("a wrong passphrase", {"passphrase": "not the person's passphrase"})):
            code, said = post("", {}, cookie, path="/api/ratify", payload=dict(confirm, **mutate))
            check(code in (400, 403, 409) and state(project) == before, f"refused, nothing written: {label}", f"{code} {said[:200]}")
        code, said = post("", {}, cookie, path="/api/act", payload={"repo": project, "op": "run.execute", "args": {"run": "1"}})
        check(code == 403 and state(project) == before, "and /api/act, the way of every other act, never ratifies", f"{code} {said[:200]}")
        code, said = post("", {}, cookie, path="/api/ratify", payload=confirm)
        check(code == 200 and state(project) != before, "with what was shown, the reference and the passphrase, it is ratified", f"{code} {said[:300]}")
    finally:
        gtt("sonar", "stop")


def mcp(project, env, ops, args):
    server = subprocess.Popen([args.gtt, "mcp"], cwd=project, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)
    serial = [0]

    def send(method, params=None, notify=False):
        message = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if not notify:
            serial[0] += 1
            message["id"] = serial[0]
        server.stdin.write(json.dumps(message) + "\n")
        server.stdin.flush()
        while not notify:
            line = server.stdout.readline()
            if not line:
                return {}
            answer = json.loads(line)
            if answer.get("id") == serial[0]:
                return answer

    try:
        print("[mcp] the agent's door")
        send("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "conformance", "version": "0"}})
        send("notifications/initialized", notify=True)
        tools = send("tools/list").get("result", {}).get("tools", [])
        check(len(tools) > 0, "(it offers tools)")
        before = state(project)
        for name in ("gtt_approve", "gtt_promote", "gtt_freeze", "gtt_run", "gtt_answer", "inbox.add", "epic.approve"):
            answer = send("tools/call", {"name": name, "arguments": {}})
            refused = "error" in answer or answer.get("result", {}).get("isError") is True
            check(refused and state(project) == before, f"there is no tool `{name}`", str(answer)[:200])
        human = [t["name"] for t in tools if re.search(r"approve|promote|freeze|adopt|undo|answer|run_execute", t["name"])]
        check(not human, "no tool is named after an act of the person", str(human))
        offered = {k for k, o in ops.items() if "mcp" in o.get("doors", []) and o["effect"] == "write"}
        names = {t["name"] for t in tools}
        if "gtt_story_set" in names:
            answer = send("tools/call", {"name": "gtt_story_set", "arguments": {"ref": "EPIC-002", "fields": {"Goal": "mine"}}})
            check(answer.get("result", {}).get("isError") is True and state(project) == before, "an Epic is not the agent's: refused, nothing written", str(answer)[:300])
            check(len(names) >= 7 + 1 + len(offered & {"story.set", "story.add", "pending.ask", "pending.decide", "pending.done", "inbox.triage", "inbox.propose", "run.plan"}),
                  "each operation offered to the agent's door has its tool", str(sorted(names)))
        for tool in tools:
            if not tool.get("inputSchema", {}).get("required"):
                send("tools/call", {"name": tool["name"], "arguments": {}})
        check(state(project) == before, "calling every tool that needs nothing writes nothing")
    finally:
        server.kill()


DOORS = {"terminal": terminal, "sonar": sonar, "mcp": mcp}


def main():
    parser = argparse.ArgumentParser(prog="gtt-conformance.sh")
    parser.add_argument("door", choices=sorted(DOORS))
    parser.add_argument("--gtt", default=shutil.which("gtt"), help="the gtt binary that serves the door (sonar, mcp)")
    args = parser.parse_args()
    if args.door != "terminal" and not (args.gtt and os.path.isfile(args.gtt)):
        print(f"gtt-conformance: the door `{args.door}` is served by `gtt`: pass --gtt <binary>", file=sys.stderr)
        return 2
    tmp = tempfile.mkdtemp(prefix="gtt-conformance-")
    home = os.path.join(tmp, "home")
    os.makedirs(home)
    project = None
    try:
        env = environment(home)
        project = demo_project(tmp, home)
        ask_for_proof(project, home)
        ops = catalog(project)
        if args.door != "terminal":
            door_catalog(ops, args.door)
        DOORS[args.door](project, env, ops, args)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if project:
            shutil.rmtree(project, ignore_errors=True)
    print(f"\n{COUNT - len(FAILS)}/{COUNT} checks held - door `{args.door}` {'does NOT conform' if FAILS else 'conforms'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
