#!/usr/bin/env python3
"""GTT - hand a human act over with ONE message and a command that was built and checked, not typed.

  gtt_handoff.py ACT [ARGUMENT...] [--json]

ACT is one of the acts in .gtt/contract/handoff.json (promote, approve, accept, reject, defer, freeze, run). The message
always has the same shape, in the project's language:

  @gtt · Para ti
  Qué:     what is being asked
  Cambia:  what it changes
  Bloquea: what waits for it (only when something does)
  Ejecuta:
    <the exact command>

The command comes from the contract with the arguments filled in; before the message is shown, this script checks that
what it names exists (the promotion set, the Epic, the observation, the run plan, the script) and that the script
parses. A command that cannot work is never shown: the problem is said instead, and the exit is 1.

Deterministic: no model writes the command, the wording or the order. An agent shows this output and adds nothing.

What is handed over is also noted in .gtt/local/handoffs.json (per user, outside git), with the time, so Sonar keeps it
in what waits for the person, and shows it first as just asked, instead of leaving it in the chat. gtt_pending.py notes
the same way each question, review and decision it creates (`pending`, which is not an act of this script). A note is
never a decision and nobody marks it done: it stays only while the project is still as it was when it was asked
(`still_waiting`). A run gets no row from its note: its plan already shows by itself; the note only says when it was asked.

Exit 0 = the message, 1 = the act cannot be handed over, 2 = cannot run.
"""

import datetime
import getpass
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

from gtt_bash import bash_executable  # noqa: E402

CONTRACT = ".gtt/contract/handoff.json"
STAGED = "gtt-domain/proposals/staged"
LEDGER = "gtt-domain/governance-backlog.json"
RUN_DIR = "gtt-domain/run"
BACKLOG = "gtt-domain/backlog.md"
FROZEN = "gtt-domain/.frozen"
LOCAL = ".gtt/local"
NOTES = ".gtt/local/handoffs.json"
NOTES_LIMIT = 200


def read(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        return None


def load():
    try:
        return json.loads(read(CONTRACT) or "")
    except ValueError:
        print(f"gtt-handoff: {CONTRACT} is missing or unreadable; this Bootstrap does not carry the hand-over format.", file=sys.stderr)
        sys.exit(2)


def language():
    try:
        value = json.loads(read(".gtt/methodology.json") or "{}").get("language")
    except ValueError:
        value = None
    return value if value in ("en", "es") else "en"


def who():
    try:
        done = subprocess.run(["git", "config", "user.name"], capture_output=True, text=True, timeout=5)
        if done.returncode == 0 and done.stdout.strip():
            return done.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        return getpass.getuser()
    except Exception:
        return os.environ.get("USER") or os.environ.get("USERNAME") or "me"


# ----------------------------------------------------------------------------- the words a person reads
# What waits for a person is stored and said in their words: a question and what it is about. The agent's own line (a `reason`,
# a rule's detail) is kept apart as technical detail. The console message and Sonar take both from here.

def one(text, limit=420):
    """One line of at most `limit` characters; None when empty or still a template placeholder."""
    flat = " ".join(str(text or "").replace("**", "").replace("`", "").split())
    if not flat or re.fullmatch(r"<[^<>]*>|[-—–]", flat):
        return None
    return flat if len(flat) <= limit else flat[:limit - 1].rstrip() + "…"


def entry_words(ref):
    """(title, `In plain words`) of an inbox entry; (None, None) when it cannot be read."""
    try:
        import gtt_inbox
        c = gtt_inbox.contract()
        entry = next((e for e in gtt_inbox.entries(c) if e["ref"] == ref), None)
        field = (c.get("plain") or {}).get("field")
    except (Exception, SystemExit):
        return None, None
    if entry is None:
        return None, None
    lines = (entry.get("body") or "").splitlines()
    for i, line in enumerate(lines):
        found = re.match(rf"^\s*{re.escape(field or '')}\s*:\s*(.*)$", line, re.IGNORECASE) if field else None
        if found:
            value = found.group(1).strip() or next((l.strip() for l in lines[i + 1:] if l.strip()), "")
            if re.match(r"^[A-Z][A-Za-z ?]{1,45}:", value):
                value = ""
            return one(entry.get("title"), 90), one(value)
    return one(entry.get("title"), 90), None


def epic_goal(epic):
    block = re.search(rf"^###\s+{re.escape(epic)}\s+[—-].*?(?=^###?\s|\Z)", read(BACKLOG) or "", re.MULTILINE | re.DOTALL)
    goal = re.search(r"^\*\*Goal:\*\*[ \t]*(.+?)\s*$", block.group(0), re.MULTILINE) if block else None
    return one(goal.group(1)) if goal else None


def run_words(number):
    """(what the plan does, why) as the plan says it."""
    try:
        import gtt_run
        c = gtt_run.contract()
        row = next((r for r in gtt_run.listing(c) if r["number"] == number), None)
    except (Exception, SystemExit):
        return None, None
    return (one(row["what"] or row["title"], 90), one(row["why"])) if row else (None, None)


# ----------------------------------------------------------------------------- checks: what the command names must exist

def epic_title(epic):
    found = re.search(rf"^###\s+{re.escape(epic)}\s+[—-]\s+(.+?)\s*$", read(BACKLOG) or "", re.MULTILINE)
    return found.group(1) if found else None


def run_number(text):
    found = re.fullmatch(r"(?:RUN-)?0*(\d+)", text.strip(), re.IGNORECASE)
    return int(found.group(1)) if found else None


def check(kind, values):
    """(problem or None, extra values)."""
    extra = {}
    if kind == "staged-set":
        name = values["set"]
        spec = None
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
            try:
                spec = json.loads(read(os.path.join(STAGED, name, "promote.json")) or "")
            except ValueError:
                spec = None
        if not isinstance(spec, dict) or not spec.get("files"):
            sets = sorted(d for d in (os.listdir(STAGED) if os.path.isdir(STAGED) else [])
                          if os.path.isfile(os.path.join(STAGED, d, "promote.json")))
            return f"there is no promotion set `{name}` in {STAGED}/" + (f" (there is: {', '.join(sets)})" if sets else ""), extra
        gone = [f["from"] for f in spec["files"] if not os.path.isfile(os.path.join(STAGED, name, str(f.get("from", ""))))]
        if gone:
            return f"the set `{name}` is incomplete: {', '.join(gone)} is missing", extra
        extra["reason"] = str(spec.get("reason") or "").strip() or name
        title, plain = entry_words(str(spec.get("origin") or "")) if spec.get("origin") else (None, None)
        extra["plain"] = one(spec.get("plain")) or plain                  # a set staged before `plain` existed may have neither
        extra["subject"] = one(spec.get("topic"), 90) or title or name     # the topic as it was stored, never the agent's reason
        extra["files"] = ", ".join(str(f["to"]) for f in spec["files"])
    elif kind == "epic":
        epic = values["epic"]
        title = epic_title(epic) if re.fullmatch(r"EPIC-\d+", epic) else None
        if title is None:
            return f"`{epic}` is not an Epic in {BACKLOG}", extra
        extra["title"] = f" ({title})"
        extra["subject"] = one(title, 90)
        extra["plain"] = epic_goal(epic)
    elif kind == "observation":
        obs = values["observation"]
        try:
            items = json.loads(read(LEDGER) or "{}").get("items", [])
        except ValueError:
            items = []
        found = [i for i in items if i.get("id") == obs]
        if not found:
            ids = [i["id"] for i in items if i.get("status") in ("open", "deferred")][:6]
            return f"there is no observation `{obs}`" + (f" (open: {', '.join(ids)})" if ids else " (none is open)"), extra
        if found[0].get("status") not in ("open", "deferred"):
            return f"{obs} is already {found[0].get('status')}; there is nothing left to decide", extra
        extra["seen"] = ": ".join(str(found[0][k]) for k in ("rule", "detail") if found[0].get(k))
        extra["observed"] = str(found[0].get("rule") or "")
    elif kind == "run":
        number = run_number(values["run"])
        pending = [n for n in (re.fullmatch(r"RUN-(\d+)-.*\.md", f) for f in (os.listdir(RUN_DIR) if os.path.isdir(RUN_DIR) else [])) if n]
        if number is None or number not in {int(m.group(1)) for m in pending}:
            return f"there is no pending run `{values['run']}` in {RUN_DIR}/", extra
        values["run"] = f"RUN-{number:03d}"
        values["n"] = str(number)
        extra["subject"], extra["plain"] = run_words(number)
        extra["subject"] = extra["subject"] or values["run"]
    return None, extra


def command_problem(command):
    """The script a `bash .gtt/scripts/...` command runs must exist and parse. `gtt ...` is the installed CLI."""
    words = shlex.split(command)
    if words[:1] == ["bash"] and len(words) > 1:
        script = words[1]
        if not os.path.isfile(script):
            return f"`{script}` does not exist in this project"
        done = subprocess.run([bash_executable(), "-n", script], capture_output=True, text=True)
        if done.returncode != 0:
            return f"`{script}` does not parse: {(done.stderr.strip().splitlines() or ['syntax error'])[-1][:120]}"
    return None


# ----------------------------------------------------------------------------- the message

def build(act_name, arguments, contract):
    acts = contract["acts"]
    if act_name not in acts:
        return None, f"`{act_name}` is not a human act (one of: {', '.join(acts)})"
    act = acts[act_name]
    if len(arguments) != len(act["args"]):
        usage = " ".join(f"<{a}>" for a in act["args"])
        return None, f"usage: gtt-handoff.sh {act_name} {usage}".rstrip()
    values = dict(zip(act["args"], arguments))
    problem, extra = check(act["check"], values) if act["check"] else (None, {})
    if problem:
        return None, problem
    values.update(extra)
    values.setdefault("title", "")
    values["by"] = who().replace('"', "")
    template = act["command"]
    lang = language()
    words = contract.get("observations", {})
    seen = words.get(values.get("observed"), words.get("default")) if act["check"] == "observation" else None
    ask = (seen or act).get("ask", {}).get(lang)
    plain = (seen or act).get("plain", {}).get(lang) if (seen or not values.get("plain")) else values["plain"]
    ask = ask.format(**values) if ask else None
    if act.get("script") and not shutil.which("gtt"):
        template = act["script"]
    command = template.format(**values)
    problem = command_problem(command)
    if problem:
        return None, problem
    labels = contract["labels"][lang]
    lines = [contract["heading"][lang], f"{labels['what']}: {act['what'][lang].format(**values)}"]
    if plain:
        lines.append(f"{labels['plain']}: {plain}")
    lines.append(f"{labels['changes']}: {act['changes'][lang].format(**values)}")
    if act.get("blocks"):
        lines.append(f"{labels['blocks']}: {act['blocks'][lang].format(**values)}")
    where = contract.get("where")
    if where:
        lines.append(f"{labels['where']}: {where['terminal'][lang]}" + (f" {where['confirm'][lang]}" if command.startswith("gtt ") else ""))
    lines += [f"{labels['run']}:", f"  {command}"]
    if act.get("optional"):
        lines.append(f"({labels['optional']}: {act['optional'][lang]})")
    return {"act": act_name, "what": act["what"][lang].format(**values), "ask": ask, "plain": plain, "detail": values.get("seen"),
            "changes": act["changes"][lang].format(**values), "blocks": act["blocks"][lang].format(**values) if act.get("blocks") else None,
            "command": command, "message": "\n".join(lines)}, None


# ----------------------------------------------------------------------------- the notes: what was handed over and still waits

def state_of(act_name, arguments):
    """What the project says today about what an act touches; None when there is nothing left for the person to do."""
    if act_name == "promote":
        name = arguments[0]
        if check("staged-set", {"set": name})[0]:
            return None
        return hashlib.sha256((read(os.path.join(STAGED, name, "promote.json")) or "").encode("utf-8")).hexdigest()[:16]
    if act_name == "approve":
        block = re.search(rf"^###\s+{re.escape(arguments[0])}\s+[—-].*?(?=^###?\s|\Z)", read(BACKLOG) or "", re.MULTILINE | re.DOTALL)
        status = re.search(r"^\*\*Status:\*\*\s*(.+?)\s*$", block.group(0), re.MULTILINE) if block else None
        return "Proposed" if status and status.group(1) == "Proposed" else None
    if act_name in ("accept", "reject", "defer"):
        if check("observation", {"observation": arguments[0]})[0]:
            return None
        items = json.loads(read(LEDGER) or "{}").get("items", [])
        return next((str(i.get("status")) for i in items if i.get("id") == arguments[0]), None)
    if act_name == "freeze":
        try:
            return str(os.stat(FROZEN).st_mtime_ns)
        except OSError:
            return "unfrozen"
    if act_name == "run":
        return None if check("run", {"run": arguments[0]})[0] else "pending"
    if act_name == "pending":                           # ASK, REV or DEC: waits while its event is open
        import gtt_pending
        c = gtt_pending.contract()
        path = os.path.join(gtt_pending.folder(c), arguments[0] + ".md")
        if not os.path.isfile(path):
            return None
        return "open" if gtt_pending.state_of(gtt_pending.parse(path, c)) == "open" else None
    return None


def note_key(act_name, arguments):
    return " ".join([act_name, *arguments])


def notes():
    """The notes as written; a missing or damaged file holds none."""
    try:
        found = json.loads(read(NOTES) or "{}").get("notes", [])
    except (ValueError, AttributeError):
        return []
    return [n for n in found if isinstance(n, dict) and isinstance(n.get("act"), str) and isinstance(n.get("args"), list)] if isinstance(found, list) else []


def still_waiting(note):
    """True while the project is as it was when the act was handed over."""
    try:
        now = state_of(note["act"], note["args"])
    except (KeyError, IndexError, TypeError, ValueError, AttributeError, ImportError, OSError, SystemExit):
        return False
    return now is not None and now == note.get("state")


def remember(act_name, arguments):
    """Notes what was just asked for Sonar, dropping what no longer waits. It never stands between the person and the message."""
    try:
        state = state_of(act_name, arguments)
        if state is None:
            return
        key = note_key(act_name, arguments)
        kept = [n for n in notes() if note_key(n["act"], n["args"]) != key and still_waiting(n)]
        # Only which act and on what: whoever reads the note builds and checks the command again, never trusts a stored one.
        kept.append({"act": act_name, "args": list(arguments), "state": state,
                     "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
        os.makedirs(LOCAL, exist_ok=True)
        ignore = os.path.join(LOCAL, ".gitignore")
        if not os.path.exists(ignore):
            with open(ignore, "w", encoding="utf-8", newline="\n") as handle:
                handle.write("*\n")                 # .gtt/local/ is per-user state, never versioned
        tmp = f"{NOTES}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
            json.dump({"schema": 1, "notes": kept[-NOTES_LIMIT:]}, handle, indent=2, ensure_ascii=False)
        os.replace(tmp, NOTES)
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, ImportError, SystemExit) as problem:
        print(f"gtt-handoff: not noted for Sonar ({type(problem).__name__}); what was asked is complete.", file=sys.stderr)


def sonar_place(act_name, argument):
    """The line that takes the person to the card of an act in Sonar (the address when it runs, else the command that opens it), or None."""
    try:
        import gtt_link
        prefix, served = gtt_link.base()
        if prefix:
            url = gtt_link.url_for(argument, prefix, served)
            return url
        return f"gtt sonar --at {argument}" if gtt_link.route(argument) else None
    except Exception:
        return None


def steps(items, contract):
    """Several acts as ONE message: how many, where they are done, then each step in the order given with what it does, what it changes and
    its command. The count, the order and the words are the engine's; an agent shows this and writes no summary of its own."""
    lang = language()
    labels = contract["labels"][lang]
    built = []
    for item in items:
        name, _, argument = item.partition(":")
        one_built, problem = build(name, [argument] if argument else [], contract)
        if problem:
            return None, f"{item}: {problem}"
        built.append((one_built, argument))
    where = contract["where"]
    uniform = all(b["command"].startswith("gtt ") for b, _ in built)
    lines = [f"{contract['heading'][lang]} · {len(built)} {labels['steps']}", f"{labels['where']}: {where['terminal'][lang]}" + (f" {where['confirm'][lang]}" if uniform else ""), ""]
    for number, (one_built, argument) in enumerate(built, 1):
        lines.append(f"{number}. {one_built['what']}")
        if one_built.get("plain"):
            lines.append(f"   {labels['plain']}: {one_built['plain']}")
        lines.append(f"   {labels['changes']}: {one_built['changes']}")
        if one_built.get("blocks"):
            lines.append(f"   {labels['blocks']}: {one_built['blocks']}")
        lines.append(f"   {labels['run']}: {one_built['command']}")
        if one_built["act"] in where.get("sonar_acts", []):
            place = sonar_place(one_built["act"], argument)
            if place:
                lines.append(f"   {labels['sonar']}: {place}")
    lines += ["", f"{labels['after']}: {where['after'][lang]}"]
    return {"steps": [b for b, _ in built], "message": "\n".join(lines)}, None


def main(argv):
    contract = load()
    args = [a for a in argv if a != "--json"]
    if not args:
        print("usage: gtt-handoff.sh " + " | ".join(contract["acts"]) + " [arguments] [--json]  |  gtt-handoff.sh steps ACT:ARGUMENT ... [--json]", file=sys.stderr)
        return 2
    if args[0] == "steps":
        if len(args) < 3:
            print("usage: gtt-handoff.sh steps ACT:ARGUMENT ACT:ARGUMENT ... (two or more; one act is handed over with `gtt-handoff.sh ACT ARGUMENT`)", file=sys.stderr)
            return 2
        many, problem = steps(args[1:], contract)
        if problem:
            print(f"gtt-handoff: cannot hand this over - {problem}.", file=sys.stderr)
            return 1
        print(json.dumps({"schema": 1, **many}, indent=2, ensure_ascii=False) if "--json" in argv else many["message"])
        for item in args[1:]:
            name, _, argument = item.partition(":")
            remember(name, [argument] if argument else [])
        return 0
    built, problem = build(args[0], args[1:], contract)
    if problem:
        print(f"gtt-handoff: cannot hand this over - {problem}.", file=sys.stderr)
        return 1
    if "--json" in argv:
        print(json.dumps({"schema": 1, **built}, indent=2, ensure_ascii=False))
    else:
        print(built["message"])
    remember(built["act"], args[1:])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
