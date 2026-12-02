#!/usr/bin/env python3
"""GTT - preflight: what the person's promotion or approval would be refused for, seen before it is handed to them.

  gtt_preflight.py [SET] [--approve EPIC-n ...] [--json]

In a throwaway copy of the project it applies the promotion set and then each approval, in that order, and after each step
runs what the person's act would run (the design's and the method's checks, and every gate of the freeze with
`gtt-freeze.sh --check`). It has no rules of its own. It approves, promotes and freezes nothing, and writes nothing in the
project: the agent may run it.

Exit 0 nothing would be refused, 1 something would be, 2 cannot run.
"""
import argparse
import json
import os
import re
import shutil
import sys

import gtt_act
import gtt_design
import gtt_flow

NOT_A_REASON = re.compile(r"^(gtt-freeze: (FAILED|already frozen|added the canonical|the freeze will add|check passed)|\s+state has not changed)|: OK\b")
RECAP = "To fix, then try again:"
REASON = re.compile(r"^(FAIL\s|gtt-[a-z-]+: |\s+\S+:\d+:)")


def reasons(text):
    """The lines of a refusal that say why: every FAIL, what each gate says, and the places it points at."""
    out = []
    for line in text.split(RECAP)[0].split("\n"):      # the recap says again what the lines above it already said
        line = line.rstrip()
        if line and REASON.match(line) and not NOT_A_REASON.match(line) and line not in out:
            out.append(line)
    if out:
        return out
    return [l.rstrip() for l in text.split("\n") if l.strip()][-8:]      # a gate that says it another way is never silenced


def frozen_gates():
    """[reason] the freeze would give for the state of the working directory; [] when it would pass or there is nothing to freeze."""
    result = gtt_act.freeze_check()
    if result is None or gtt_act.ok(result[0]):
        return []
    return reasons(result[1])


def approval(epic_id):
    """[reason] the approval of one Epic would be refused for here, and the approval applied here so that what follows sees it."""
    _, epics = gtt_design.backlog()
    epic = next((e for e in epics if e["id"] == epic_id), None)
    if epic is None:
        return [f"FAIL  {gtt_design.BACKLOG}: {epic_id} is not in it"]
    path = gtt_design.epic_design(epic)
    design = gtt_design.parse_design(path)
    if design is None:
        return [f"FAIL  {path}: {epic_id} has no design"]
    out = [f"FAIL  {where}: {message}" for level, where, message in gtt_design.check_all(epic_id, approval=True) if level == "FAIL"]
    try:
        gtt_design.write_approval(epic, design, path, f"preflight — {gtt_design.today()}")
    except (OSError, ValueError) as error:
        return out + [f"FAIL  {path}: {error}"]
    return out + frozen_gates()


def run(name, approvals):
    """{result, steps, fails, notes}; raises ValueError when it cannot run."""
    root = os.getcwd()
    folder = spec = None
    fails, steps, notes = [], [], []
    if name:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
            raise ValueError(f"`{name}` is not the name of a set")
        folder, spec, problem = gtt_flow.load_set(name)
        if problem:
            raise ValueError(problem)
    writes = [e["to"] for e in spec["files"]] if spec else []
    with gtt_act.rehearsal(writes) as copy:
        if copy is None:
            raise ValueError("no throwaway copy of the project could be made, so nothing was rehearsed")
        seen = set()

        def add(step, lines):
            steps.append({"step": step, "ok": not [l for l in lines if l not in seen]})
            for line in lines:
                if line not in seen:
                    seen.add(line)
                    fails.append({"step": step, "message": line})

        if spec:
            step, lines = f"promote {name}", []
            for entry in spec["files"]:
                if entry["from"] is not None and gtt_flow.sha256(os.path.join(root, entry["to"])) != entry.get("sha_before"):
                    lines.append(f"FAIL  {entry['to']}: it changed since this set was prepared; restage the set")
            governed = os.path.isfile(gtt_flow.FROZEN) and any(e["to"].startswith(gtt_flow.GOVERNED_DIRS) for e in spec["files"])
            adr = any(re.match(r"^gtt-domain/adr/ADR-\d+.*\.md$", e["to"]) for e in spec["files"])
            architectural = gtt_flow.architectural_reasons(os.path.join(root, folder), spec) if governed else []
            if architectural and not adr:
                lines.append("FAIL  " + name + ": it changes the architecture (" + "; ".join(architectural) + ") and carries no ADR")
            for entry in spec["files"]:
                if entry["from"] is not None:
                    os.makedirs(os.path.dirname(entry["to"]) or ".", exist_ok=True)
                    shutil.copyfile(os.path.join(root, folder, entry["from"]), entry["to"])
            if governed and not adr and not architectural:                 # the row the promotion itself would add to the map
                gtt_flow.log_change(f"CHANGE-preflight-{name}", spec.get("reason", ""))
            add(step, lines + (frozen_gates() if governed else []))
        for epic_id in approvals:
            add(f"approve {epic_id}", approval(epic_id))
        if not os.path.isfile(gtt_act.FROZEN):
            notes.append("the project is not frozen yet: the freeze's own gates were not rehearsed")
    return {"schema": 1, "kind": "gtt-preflight", "set": name, "approvals": list(approvals),
            "result": "fail" if fails else "pass", "steps": steps, "fails": fails, "notes": notes}


def report(data, out=print):
    for step in data["steps"]:
        mine = [f["message"] for f in data["fails"] if f["step"] == step["step"]]
        if mine:
            out(f"{step['step']}: would be REFUSED")
            for line in mine:
                out("  " + line)
        else:
            out(f"{step['step']}: rehearsed, nothing new would be refused")
    for note in data["notes"]:
        out("note: " + note)
    out("gtt-preflight: " + ("something would be REFUSED (above). Fix it before handing it over." if data["fails"]
                             else "rehearsed - the person's act would not be refused for what is on disk now."))


def main(argv):
    if not os.path.isdir(".gtt"):
        print("gtt-preflight: run from the project root (no .gtt/ directory here)", file=sys.stderr)
        return 2
    parser = argparse.ArgumentParser(prog="gtt-preflight.sh", description=__doc__.split("\n")[0])
    parser.add_argument("set", nargs="?")
    parser.add_argument("--approve", action="append", default=[], help="an Epic whose approval goes after the set; repeat it, or separate with commas")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv[1:])
    approvals = [a for item in args.approve for a in item.split(",") if a]
    if any(not re.fullmatch(r"EPIC-\d+", a) for a in approvals):
        print("gtt-preflight: --approve takes Epic ids (EPIC-001)", file=sys.stderr)
        return 2
    if not args.set and not approvals:
        parser.print_usage(sys.stderr)
        return 2
    try:
        data = run(args.set, approvals)
    except ValueError as error:
        print(f"gtt-preflight: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        report(data)
    return 1 if data["fails"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
