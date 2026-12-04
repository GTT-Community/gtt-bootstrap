#!/usr/bin/env python3
"""GTT - the agent's work on its own plan, as declared operations with a schema (not edits to markdown).

  gtt_agent.py story-set REF --sha SHA --fields JSON [--via V] [--ade A] [--apply]
  gtt_agent.py story-add --epic EPIC-n --title T [--estimate E] [--implements I] [--done-when D] [--blocked-by B]
                         [--status S] [--origin O] [--via V] [--ade A] [--apply]

A Story is the agent's working plan: it writes, rewrites, orders and closes Stories without asking. An Epic is the
person's (its goal, its scope and its approval), so these commands refuse one. Each applied act leaves one line in
the activity journal with the door it came by (`via`) and the ADE, never its content. A dry run writes nothing.

Exit 0 done (or would be), 1 refused, 3 the backlog changed since the block was read.
"""
import argparse
import json
import os
import re
import sys

import gtt_activity
import gtt_backlog as bl

STORY_FIELDS = ("Status", "Estimate", "Implements", "Done when", "Blocked by", "Closed", "Front", "Release")
STATUSES = ("Planned", "In Progress", "Blocked", "Done", "Cancelled")
FIELD_MAX = 600
SLOT = re.compile(r"[A-Za-z0-9._:/@-]{1,40}")


def one_line(value):
    return " ".join(str(value).replace("\r", " ").replace("\n", " ").split())


def reply(ok, **fields):
    print(json.dumps(dict({"ok": ok}, **fields), ensure_ascii=False))


def refuse(code, message, **fields):
    reply(False, error=message, **fields)
    print(f"gtt-agent: {message}", file=sys.stderr)
    return code


def log(op, ref, via, ade):
    """One line in the journal: who came by which door and did what, never its content."""
    stories = gtt_activity.in_progress()
    gtt_activity.write({"t": gtt_activity.stamp(), "actor": "agent", "source": via or "cli", "via": via or "cli",
                        "ade": ade or None, "op": op, "ref": ref, "tool": None, "path": None, "stories": stories})


def clean_fields(fields):
    clean = {}
    for name, value in fields.items():
        if name not in STORY_FIELDS:
            return None, f"`{name}` is not a field of a Story you write ({', '.join(STORY_FIELDS)}). Origin is set when a Story is made"
        text = one_line(value)
        if not text or len(text) > FIELD_MAX or any(ord(c) < 32 for c in text):
            return None, f"`{name}` is empty, too long or has control characters"
        if name == "Status" and text not in STATUSES:
            return None, f"`Status` is one of {', '.join(STATUSES)}"
        clean[name] = text
    return clean, None


def specialist_gate(ref, clean):
    """(what closing the Story lacks, what the profile does about it): the specialists' verdicts are asked only when the Status goes to Done."""
    if str(clean.get("Status", "")).strip().lower() != "done":
        return [], None
    try:
        import gtt_specialists as sp
        return sp.gate(ref), sp.gate_mode()
    except (Exception, SystemExit):
        return [], None


def cmd_story_set(args):
    try:
        fields = json.loads(args.fields)
    except (TypeError, ValueError):
        return refuse(1, "--fields is a JSON object of field names and values")
    if not isinstance(fields, dict) or not fields:
        return refuse(1, "--fields is a JSON object of field names and values")
    loaded = bl.load(bl.DEFAULT)
    if loaded is None:
        return refuse(2, f"cannot read {bl.DEFAULT}")
    stories, _epics = loaded
    if not args.ref.startswith("STORY-"):
        return refuse(1, f"{args.ref} is not a Story: an Epic's goal, scope and approval are the person's. Propose the change with the inbox")
    item = next((s for s in stories if s["id"] == args.ref), None)
    if item is None:
        return refuse(1, f"{args.ref} is not in {bl.DEFAULT}")
    clean, problem = clean_fields(fields)
    if problem:
        return refuse(1, problem)
    if (bl.block_sha(bl.DEFAULT, args.ref) or "") != (args.sha or ""):
        return refuse(3, f"STALE: the block of {args.ref} is not the one you read; read it again", ref=args.ref, stale=True)
    lacks, mode = specialist_gate(args.ref, clean)
    if lacks and mode == "refuse":
        return refuse(5, f"{args.ref} cannot be closed yet: " + "; ".join(lacks) + ". The person can close it anyway with a reason (gtt-specialists.sh override).", ref=args.ref, lacks=lacks)
    if not args.apply:
        reply(True, ref=args.ref, changed=sorted(clean), dry_run=True, **({"notice": lacks} if lacks else {}))
        return 0
    changed = [name for name, value in clean.items() if bl.set_field(bl.DEFAULT, args.ref, name, value)]
    log("story.set", args.ref, args.via, args.ade)
    left = ""
    try:
        import gtt_findings as gf
        left = "; ".join(f["text"] for f in gf.report()["findings"] if f["ref"] == args.ref and f["plane"] == "definition")
    except (Exception, SystemExit):
        pass
    reply(True, ref=args.ref, changed=changed, left=left, sha=bl.block_sha(bl.DEFAULT, args.ref), **({"notice": lacks} if lacks else {}))
    return 0


def next_story():
    """The next free STORY id: the highest one in the backlog or ever registered, plus one."""
    taken = set()
    try:
        import gtt_project
        taken = set(gtt_project.occupied_ids("STORY"))
    except (Exception, SystemExit):
        pass
    stories, _ = bl.parse(bl.DEFAULT)
    taken |= {int(s["id"].split("-")[1]) for s in stories}
    return max(taken, default=0) + 1


def cmd_story_add(args):
    loaded = bl.load(bl.DEFAULT)
    if loaded is None:
        return refuse(2, f"cannot read {bl.DEFAULT}")
    _stories, epics = loaded
    epic = next((e for e in epics if e["id"] == args.epic), None)
    if epic is None:
        return refuse(1, f"{args.epic} is not in {bl.DEFAULT}")
    if epic.get("status") in ("Cancelled", "Completed", "Done"):
        return refuse(1, f"{args.epic} is {epic.get('status')}: no Story is added to it")
    title = one_line(args.title)
    if not title or len(title) > 120 or title.startswith("-"):
        return refuse(1, "the title is one line of up to 120 characters")
    fields = {"Status": args.status or "Planned", "Implements": args.implements, "Estimate": args.estimate,
              "Done when": args.done_when, "Blocked by": args.blocked_by, "Origin": args.origin}
    clean = {}
    for name, value in fields.items():
        if value is None:
            continue
        text = one_line(value)
        if not text or len(text) > FIELD_MAX:
            return refuse(1, f"`{name}` is empty or too long")
        if name == "Status" and text not in STATUSES:
            return refuse(1, f"`Status` is one of {', '.join(STATUSES)}")
        if name == "Origin" and not re.fullmatch(r"(?:IDEA|PROP|STORY|EPIC|GAP|ADR)-[A-Za-z0-9-]+", text):
            return refuse(1, "`Origin` is a reference such as IDEA-004")
        clean[name] = text
    number = next_story()
    ref = f"STORY-{number:03d}"
    if not args.apply:
        reply(True, ref=ref, epic=args.epic, dry_run=True)
        return 0
    with open(bl.DEFAULT, encoding="utf-8", newline="") as handle:
        lines = handle.read().replace("\r\n", "\n").split("\n")
    stories, epics = bl.parse_lines(lines)
    epic = next(e for e in epics if e["id"] == args.epic)
    end = bl._span(lines, epic["line"] - 1, re.compile(r"^(#{1,3}\s|---)"))[1]
    own = [s for s in stories if s["epic"] == args.epic]
    at = end
    while at > epic["line"] and not lines[at - 1].strip():
        at -= 1                                                          # after the last line with content, before the blank ones
    if own:
        last = max(own, key=lambda s: s["line"])
        stop = next((i for i in range(last["line"], end) if re.match(r"^#{1,5}\s", lines[i])), at)
        at = stop
        while at > last["line"] and not lines[at - 1].strip():
            at -= 1
    block = ["", f"##### {ref} — {title}"] + [f"- **{name}:** {value}" for name, value in clean.items()]
    if not own and not any(re.match(r"^#{4}\s+Stories\b", l) for l in lines[epic["line"]:end]):
        block = ["", "#### Stories"] + block
    lines[at:at] = block
    with open(bl.DEFAULT, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines))
    log("story.add", ref, args.via, args.ade)
    reply(True, ref=ref, epic=args.epic, sha=bl.block_sha(bl.DEFAULT, ref))
    return 0


def main(argv):
    parser = argparse.ArgumentParser(prog="gtt-agent.sh", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("story-set", "story-add"):
        p = sub.add_parser(name)
        p.add_argument("--via")
        p.add_argument("--ade")
        p.add_argument("--apply", action="store_true")
        if name == "story-set":
            p.add_argument("ref")
            p.add_argument("--sha", required=True)
            p.add_argument("--fields", required=True)
            p.set_defaults(func=cmd_story_set)
        else:
            p.add_argument("--epic", required=True)
            p.add_argument("--title", required=True)
            for flag in ("estimate", "implements", "done-when", "blocked-by", "status", "origin"):
                p.add_argument("--" + flag)
            p.set_defaults(func=cmd_story_add)
    args = parser.parse_args(argv[1:])
    if not os.path.isdir(".gtt"):
        return refuse(2, "run from the project root (no .gtt/ directory here)")
    args.done_when = getattr(args, "done_when", None)
    args.blocked_by = getattr(args, "blocked_by", None)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
