#!/usr/bin/env python3
"""GTT - backlog engine for gtt-domain/backlog.md.

The backlog has two kinds of entry and they are not governed alike (AGENTS.md -> Backlog):

  Epic    intent and scope. Governed: the human approves it. An Epic that is Planned, In Progress or
          Completed carries its Goal and `Approved` (who, YYYY-MM-DD); until then it stays Proposed.
  Story   the operating plan of whoever does the work. NOT governed: the ADE creates, splits,
          rewrites, implements and closes Stories on its own, with no approval.

  check   [backlog.md]   the structural rules below
  summary [backlog.md]   one line: Stories by status, and the Epics still waiting for approval
  json    [backlog.md]   the same, structured
  set REF --sha SHA --fields JSON [--via sonar] [--apply]   write the fields a person could write by hand (the human's act, from Sonar), refusing a stale block
  reorder [backlog.md] [--apply]   order the Stories of each Epic by `Priority`: urgent first, then normal, then low;
                         stable, never past what is In Progress. Never moves an Epic: their order is `execution_order` (gtt-domain/order.md). A dry run until --apply.

What fails (structure that tooling and people rely on, never a judgment):

  * an Epic that is Planned, In Progress or Completed without its Goal or its `Approved`
  * an Epic marked Completed while one of its Stories is neither Done nor Cancelled
  * a Story that implements anchors that do not exist, or that is being worked without executable evidence in
    `Done when` (a test file, or `run: <command>` for content and other work without tests), or whose
    `Done when` names an example (E-n) that is in none of the designs the Story cites

What is only reported, and never stops anything:

  * a Done Story without `Closed` (the date and what closed it: commit or PR, tests passed)
  * Stories being worked under an Epic that is still Proposed
  * an Epic whose Stories are all closed but is not marked Completed

Whether a Story is well written, or whether an approval really happened, is not checked here.
What the work actually does to the governed design is watched by observation
(.gtt/scripts/gtt-observe.sh), not by approving Stories in advance.

Exit 0 = ok (warnings allowed), 1 = violation, 2 = cannot determine.
"""

import glob
import json
import os
import re
import sys

import gtt_human

DEFAULT = "gtt-domain/backlog.md"
APPROVED_STATES = ("Planned", "In Progress", "Completed")
ACTIVE = ("In Progress", "Done")
LEGACY = {"Proposed": "Planned", "Undesigned": "Planned", "Ready": "Planned"}   # earlier vocabulary, still read

EPIC = re.compile(r"^### (EPIC-\d+)\b(.*)$")
EPIC_FIELD = re.compile(r"^\*\*([^*:]+):\*\*\s*(.*?)\s*$")
STORY = re.compile(r"^##### (STORY-\d+)\b(.*)$")
FIELD = re.compile(r"^- \*\*([^*:]+):\*\*\s*(.*)$")
PLACEHOLDER = re.compile(r"<[^<>]*>")
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
EMPTY = {"", "-", "tbd", "todo", "pending", "pendiente", "none"}
SEPARATORS = " -—–,;:."


def blank(text):
    """True when the text says nothing: empty, a template placeholder, or a to-do stub."""
    return PLACEHOLDER.sub("", text).strip(SEPARATORS).lower() in EMPTY


def heading_title(rest):
    """The text after `EPIC-001 — `: the title of an entry, or None."""
    return rest.strip().lstrip("-—–:").strip() or None


def parse(path):
    """(stories, epics). Story: id, line, title, status, epic, fields. Epic: id, line, title, fields. Template
    examples (a heading that still holds a <placeholder>) are skipped."""
    with open(path, encoding="utf-8") as handle:
        lines = handle.read().replace("\r\n", "\n").split("\n")
    stories, epics, story, epic, field = [], [], None, None, None
    for number, line in enumerate(lines, 1):
        head = STORY.match(line)
        if head:
            story = None
            if not PLACEHOLDER.search(line):
                story = {"id": head.group(1), "line": number, "title": heading_title(head.group(2)), "status": "", "fields": {},
                         "epic": epic["id"] if epic else None}
                stories.append(story)
            field = None
            continue
        epic_head = EPIC.match(line)
        if epic_head:
            story = field = epic = None
            if not PLACEHOLDER.search(line):
                epic = {"id": epic_head.group(1), "line": number, "title": heading_title(epic_head.group(2)), "fields": {}}
                epics.append(epic)
            continue
        if line.startswith("#") or line.startswith("---"):
            if not line.startswith("####"):                  # `#### Stories` stays inside its Epic
                epic = None
            story = field = None
            continue
        if story is None:
            own = EPIC_FIELD.match(line)
            if epic is not None and own and own.group(1).strip() not in epic["fields"]:
                epic["fields"][own.group(1).strip()] = own.group(2)
            continue
        top = FIELD.match(line)
        if top:
            field = top.group(1).strip()
            story["fields"][field] = top.group(2).strip()
            if field == "Status":
                story["status"] = top.group(2).strip()
        elif field and line.strip():
            story["fields"][field] = (story["fields"][field] + " " + line.strip()).strip()
    for item in epics:
        item["status"] = item["fields"].get("Status", "")
        item["group"] = epic_group(item["title"])
    return stories, epics


def load(path):
    try:
        return parse(path)
    except OSError as error:
        print(f"gtt-backlog: cannot read {path}: {error}", file=sys.stderr)
        return None


def normal(status):
    return LEGACY.get(status, status)


def cmd_check(path):
    loaded = load(path)
    if loaded is None:
        return 2
    stories, epics = loaded
    failed = 0
    for epic in epics:
        own = [s for s in stories if s["epic"] == epic["id"]]
        pending = [s["id"] for s in own if s["status"] not in ("Done", "Cancelled")]
        if epic["status"] in APPROVED_STATES:
            approved = epic["fields"].get("Approved", "")
            missing = [name for name, bad in (("Goal", blank(epic["fields"].get("Goal", ""))),
                                              ("Approved", blank(approved) or not DATE.search(approved)
                                               or blank(DATE.sub("", approved)))) if bad]
            if missing:
                failed += 1
                print(f"gtt-check-backlog: FAILED - {epic['id']} is `{epic['status']}` without "
                      f"{' or '.join('`' + m + '`' for m in missing)} ({path}:{epic['line']}). An Epic is intent and "
                      "scope: the human approves it (`**Approved:** who - YYYY-MM-DD`); until then it stays `Proposed`.",
                      file=sys.stderr)
        if epic["status"] == "Completed" and pending:
            failed += 1
            print(f"gtt-check-backlog: FAILED - {epic['id']} is `Completed` but {len(pending)} of its Story(ies) "
                  f"are neither Done nor Cancelled ({path}:{epic['line']}): {', '.join(pending)}", file=sys.stderr)
        elif own and not pending and epic["status"] not in ("Completed", "Cancelled"):
            print(f"gtt-check-backlog: NOTE - every Story of {epic['id']} is Done or Cancelled but the Epic is "
                  f"`{epic['status']}`: mark it Completed if it is")
        working = [s["id"] for s in own if s["status"] in ACTIVE]
        if epic["status"] == "Proposed" and working:
            print(f"gtt-check-backlog: NOTE - {epic['id']} is still `Proposed` (nobody approved its scope) while "
                  f"{', '.join(working)} is being worked")
    for story in stories:
        closed = story["fields"].get("Closed", "")
        if story["status"] == "Done" and (blank(closed) or not DATE.search(closed) or blank(DATE.sub("", closed))):
            print(f"gtt-check-backlog: NOTE - {story['id']} is `Done` without `Closed` (a YYYY-MM-DD date and what "
                  f"closed it: commit or PR, tests passed) ({path}:{story['line']})")
    failed += check_trace(path, stories, epics)
    inbox_notes(stories, epics)
    return 1 if failed else 0


PRIORITIES = {"urgent": "urgent", "urgente": "urgent", "normal": "normal", "low": "low", "baja": "low"}
RANK = {"urgent": 0, "normal": 1, "low": 2}
ORIGIN_REF = re.compile(r"\b(?:IDEA|PROP)-\d+\b")


def priority_of(item):
    """urgent | normal | low, from the `Priority` field (the Spanish words are read too). Without one: normal."""
    raw = (item["fields"].get("Priority") or "").strip().strip("`").split(" ")[0].lower()
    return PRIORITIES.get(raw, "normal")


def inbox_notes(stories, epics):
    """`Origin` pointing at an entry of the inbox that does not exist, and a `Priority` outside the vocabulary: a note,
    never a failure (section 8.5 of the change-flow order)."""
    try:
        import gtt_inbox
        c = gtt_inbox.contract() if os.path.isfile(gtt_inbox.CONTRACT) else None
    except SystemExit:
        c = None
    except Exception:
        c = None
    for kind, items in (("Epic", epics), ("Story", stories)):
        for item in items:
            origin = item["fields"].get("Origin", "")
            if c is not None:
                for ref in ORIGIN_REF.findall(origin):
                    if not gtt_inbox.path_of(ref, c):
                        print(f"gtt-check-backlog: NOTE - {item['id']} cites `Origin: {ref}`, which is not in the inbox ({DEFAULT}:{item['line']})")
            value = (item["fields"].get("Priority") or "").strip().strip("`")
            if value and not blank(value) and value.split(" ")[0].lower() not in PRIORITIES:
                print(f"gtt-check-backlog: NOTE - {item['id']} has `Priority: {value}`; it is urgent, normal or low ({DEFAULT}:{item['line']})")


DESIGN_DIR = "gtt-domain/context/design"
DESIGN_REF = re.compile(r"(?:design/(EPIC-\d+))?#((?:AC|[RFIED])-\d+)")
TEST_PATH = re.compile(r"[\w./-]*(?:tests?|specs?|__tests__|e2e)/[\w./-]+|[\w/-]+[._](?:test|spec)\.\w+|\b[\w/-]+\.(?:py|ts|tsx|js|jsx|java|cs|go|rb|kt|rs|php|feature)\b")
RUN_EVIDENCE = re.compile(r"(?i)\brun:\s*\S+")
SCENARIO = re.compile(r"(?i)\b(given|dado)\b.*\b(when|cuando)\b.*\b(then|entonces)\b")


def design_anchors(epic_id, cache={}):
    """The item ids (R-1, F-2, E-3, D-1 ...) of an Epic's design, or None when it has no design file."""
    if epic_id not in cache:
        try:
            with open(os.path.join(DESIGN_DIR, epic_id + ".md"), encoding="utf-8") as handle:
                cache[epic_id] = set(re.findall(r"\*\*((?:AC|[RFIED])-\d+)\*\*", handle.read()))
        except OSError:
            cache[epic_id] = None
    return cache[epic_id]


def context_lines(path, story):
    """The physical lines of a Story's `Context:` field."""
    with open(path, encoding="utf-8") as handle:
        lines = handle.read().replace("\r\n", "\n").split("\n")
    out, inside = [], False
    for line in lines[story["line"]:]:
        if line.startswith("#") or line.startswith("---"):
            break
        top = FIELD.match(line)
        if top:
            inside = top.group(1).strip() == "Context"
            if inside and top.group(2).strip():
                out.append(top.group(2).strip())
        elif inside and line.strip():
            out.append(line.strip())
    return out


def check_trace(path, stories, epics):
    """Story -> design -> source. An Epic names its design; a Story points at the parts of the design it
    builds, distils them with their anchors and takes the design's examples as its acceptance criteria.
    A backlog cites; it never decides. What predates this - an approved Epic with no design, a Story with
    no `Implements:` - is a warning, never a failure, except for a Story that is being worked."""
    failed = 0

    def fail(message):
        nonlocal failed
        failed += 1
        print(f"gtt-check-backlog: FAILED - {message}", file=sys.stderr)

    declared = {}
    for epic in epics:
        design = epic["fields"].get("Design", "").strip().strip("`")
        if design and not blank(design):
            declared[epic["id"]] = design
            if not os.path.isfile(design):
                fail(f"{epic['id']} names a design that does not exist: {design} ({path}:{epic['line']})")
        elif epic["status"] in APPROVED_STATES:
            print(f"gtt-check-backlog: WARN - {epic['id']} is `{epic['status']}` and names no `Design:` "
                  f"({DESIGN_DIR}/{epic['id']}.md); the next freeze needs it complete and approved")
    for story in stories:
        if not story["epic"] or normal(story["status"]) == "Cancelled":
            continue
        where = f"{path}:{story['line']}"
        implements = story["fields"].get("Implements", "")
        if blank(implements):
            if story["epic"] in declared and normal(story["status"]) == "In Progress":
                fail(f"{story['id']} is `In Progress` without `Implements:` - say which parts of design/{story['epic']} it builds ({where})")
            elif story["epic"] in declared:
                print(f"gtt-check-backlog: WARN - {story['id']} has no `Implements:` (the parts of its Epic's design it builds) ({where})")
            continue
        last, cited, designs = story["epic"], 0, {story["epic"]}
        for epic_id, item in DESIGN_REF.findall(implements):
            last = epic_id or last
            designs.add(last)
            anchors = design_anchors(last)
            cited += 1
            if anchors is None:
                fail(f"{story['id']} implements design/{last}#{item}, and {DESIGN_DIR}/{last}.md does not exist ({where})")
            elif item not in anchors:
                fail(f"{story['id']} implements design/{last}#{item}, which is not in that design ({where})")
        for adr in re.findall(r"\bADR-\d{3,}\b", implements):
            cited += 1
            if not glob.glob(f"gtt-domain/adr/{adr}*.md"):
                fail(f"{story['id']} implements {adr}, which does not exist ({where})")
        if not cited:
            fail(f"{story['id']}: `Implements:` cites nothing - point at the design (design/{story['epic']}#R-1) ({where})")
        # An example may belong to any design the Story cites (a Story can build parts of two Epics), so it
        # is looked up in all of them: the parent Epic's, those in `Implements`, and any `design/EPIC-n` it names.
        done = story["fields"].get("Done when", "")
        designs.update(re.findall(r"design/(EPIC-\d+)", done))
        anchors = set()
        for epic_id in designs:
            anchors |= design_anchors(epic_id) or set()
        examples = re.findall(r"\bE-\d+\b", done)
        problems = [f"{e} is not an example of the design it cites" for e in dict.fromkeys(examples) if e not in anchors]
        if not (TEST_PATH.search(done) or RUN_EVIDENCE.search(done)):
            problems.append("it names no executable evidence (a test file, or `run: <command>`)")
        for problem in problems:
            message = f"{story['id']} `Done when:` - {problem} ({where})"
            if normal(story["status"]) in ACTIVE:
                fail(message)
            else:
                print(f"gtt-check-backlog: WARN - {message}")
        # Which example proves it is good practice, not a gate: the link (anchors) and the evidence are what is checked.
        if not examples and not (SCENARIO.search(done) and re.search(r"#(?:AC|[RFIED])-\d+", done)) and normal(story["status"]) in ACTIVE:
            print(f"gtt-check-backlog: NOTE - {story['id']} `Done when:` names no example of the design (E-n) ({where})")
        # `Context:` is optional and never fails: the design is the source, a copy of it is drift and costs tokens.
        lines = context_lines(path, story)
        if len(lines) > 5:
            print(f"gtt-check-backlog: WARN - {story['id']} `Context:` has {len(lines)} lines - the design is the source; "
                  f"point at it with `Implements:` and drop the copy ({where})")
    return failed


# ----------------------------------------------------------------------------------------------- order by priority (5.7)

BLOCK_END = re.compile(r"^(#{1,3}\s|---)")


def _span(lines, start, stop_pattern):
    end = start + 1
    while end < len(lines) and not stop_pattern.match(lines[end]):
        end += 1
    return start, end


def _split_tail(block):
    body = list(block)
    tail = []
    while body and not body[-1].strip():
        tail.insert(0, body.pop())
    return body, tail


def _ordered(items, status_of, movable_status, prio_of):
    """The stable order of `items` (in file order): what is still waiting, after the last one In Progress, goes by
    priority; nothing else moves. Returns (movable positions, their new order) over the list indexes."""
    last = max([i for i, it in enumerate(items) if status_of(it) == "In Progress"] + [-1])
    slots = [i for i, it in enumerate(items) if i > last and status_of(it) in movable_status]
    order = sorted(slots, key=lambda i: RANK[prio_of(items[i])])      # sorted is stable: a tie keeps the file order
    return slots, order


def reorder_text(text):
    """(new text, [(id, moved from, to)]) after ordering the Stories inside each Epic by priority. It never moves an Epic:
    the order of the Epics is the person's (gtt-domain/order.md) or is computed by `execution_order`, never written into the file.
    Never moves what is In Progress, Blocked, Done or Cancelled; stable."""
    lines = text.replace("\r\n", "\n").split("\n")
    moved = []
    stories, _epics = parse_lines(lines)
    groups = {}
    for story in stories:
        groups.setdefault(story["epic"], []).append(story)
    stop = re.compile(r"^(#|---)")
    status_of = lambda s: normal(s["status"])
    movable = ("Planned",)
    spans = {}
    for group in groups.values():
        for item in group:
            spans[item["id"]] = _span(lines, item["line"] - 1, stop)
    replace = {}
    for group in groups.values():
        slots, order = _ordered(group, status_of, movable, priority_of)
        if order == slots:
            continue
        blocks = []
        for i in order:
            start, end = spans[group[i]["id"]]
            blocks.append(_split_tail(lines[start:end])[0])
        for slot, body in zip(slots, blocks):
            start, end = spans[group[slot]["id"]]
            replace[start] = (end, body + _split_tail(lines[start:end])[1])
        for slot, i in zip(slots, order):
            if slot != i:
                moved.append((group[i]["id"], group[slot]["id"]))
    if replace:
        out, index = [], 0
        while index < len(lines):
            if index in replace:
                end, block = replace[index]
                out.extend(block)
                index = end
            else:
                out.append(lines[index])
                index += 1
        lines = out
    return "\n".join(lines), moved


def parse_lines(lines):
    import tempfile
    handle = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8", newline="\n")
    try:
        handle.write("\n".join(lines))
        handle.close()
        return parse(handle.name)
    finally:
        try:
            os.unlink(handle.name)
        except OSError:
            pass


def cmd_reorder(path, apply=False):
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            text = handle.read()
    except OSError as error:
        print(f"gtt-backlog: cannot read {path}: {error}", file=sys.stderr)
        return 2
    new, moved = reorder_text(text)
    if not moved:
        print("gtt-backlog: the order already follows the priorities; nothing to move")
        return 0
    for ident, before in moved:
        print(f"  {ident} goes where {before} stood")
    if not apply:
        print("(dry run - nothing written; re-run with --apply)")
        return 0
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(new)
    print(f"gtt-backlog: {len(moved)} entr{'y' if len(moved) == 1 else 'ies'} moved by priority")
    return 0


def set_field(path, ident, name, value):
    """Write `Priority`-like field of one Epic or Story: replace its line, or add it after `Status`. True when the file changed."""
    with open(path, encoding="utf-8", newline="") as handle:
        text = handle.read().replace("\r\n", "\n")
    lines = text.split("\n")
    stories, epics = parse_lines(lines)
    item = next((i for i in stories + epics if i["id"] == ident), None)
    if item is None:
        return False
    is_story = ident.startswith("STORY-")
    end = _span(lines, item["line"] - 1, re.compile(r"^(#|---)") if is_story else re.compile(r"^(#{1,3}\s|---|####\s)"))[1]
    pattern = re.compile((r"^- \*\*" if is_story else r"^\*\*") + re.escape(name) + r":\*\*")
    new = (f"- **{name}:** {value}" if is_story else f"**{name}:** {value}")
    for index in range(item["line"], end):
        if pattern.match(lines[index]):
            if lines[index] == new:
                return False
            lines[index] = new
            break
    else:
        at = next((i for i in range(item["line"], end) if re.match((r"^- \*\*" if is_story else r"^\*\*") + r"Status:\*\*", lines[i])), None)
        if at is None:
            return False
        lines.insert(at + 1, new)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines))
    return True


def block_text(path, ident):
    """The lines of one Epic or Story as written in the file (its heading to the line before the next heading), or None.
    What `block_sha` hashes: the form of Sonar sends it back, and a change made meanwhile is refused."""
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            lines = handle.read().replace("\r\n", "\n").split("\n")
    except OSError:
        return None
    stories, epics = parse_lines(lines)
    item = next((i for i in stories + epics if i["id"] == ident), None)
    if item is None:
        return None
    is_story = ident.startswith("STORY-")
    end = _span(lines, item["line"] - 1, re.compile(r"^(#|---)") if is_story else re.compile(r"^(#{1,3}\s|---|####\s)"))[1]
    return "\n".join(lines[item["line"] - 1:end]).rstrip("\n")


def block_shas(path):
    """{ref: sha256} of every Epic and Story in one pass (a page with 200 Stories cannot parse the file 200 times)."""
    import hashlib
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            lines = handle.read().replace("\r\n", "\n").split("\n")
    except OSError:
        return {}
    stories, epics = parse_lines(lines)
    out = {}
    for item in stories + epics:
        is_story = item["id"].startswith("STORY-")
        end = _span(lines, item["line"] - 1, re.compile(r"^(#|---)") if is_story else re.compile(r"^(#{1,3}\s|---|####\s)"))[1]
        out[item["id"]] = hashlib.sha256("\n".join(lines[item["line"] - 1:end]).rstrip("\n").encode("utf-8")).hexdigest()
    return out


def block_sha(path, ident):
    import hashlib
    text = block_text(path, ident)
    return hashlib.sha256(text.encode("utf-8")).hexdigest() if text is not None else None


# ----------------------------------------------------------------------------------------------- set: what the human fills in from Sonar

STORY_FIELDS = ("Estimate", "Implements", "Done when", "Blocked by")
EPIC_FIELDS = ("Goal", "Scope", "Out of Scope", "Estimate", "Priority", "Lane", "Depends on")
FIELD_MAX = 600


def cmd_set(path, ref, sha, fields_json, via, apply):
    """`set REF --sha SHA --fields '{"Estimate": "1h"}'`: writes only the fields a person could write by hand, in the item they saw.
    The guards of section 2.2: only the fields of the table; an Epic only while it is `Proposed`; never Status, Approved, Design, Closed or Origin;
    and the sha of the block must still be the one the page showed (a backlog that changed meanwhile is refused and nothing is written).
    Prints one JSON line: {ok, ref, changed, left}. Exit 0 = written (or would be, without --apply), 1 = refused, 3 = the backlog changed."""
    def refuse(code, message):
        print(json.dumps({"ok": False, "ref": ref, "error": message}, ensure_ascii=False))
        print(f"gtt-backlog: {message}", file=sys.stderr)
        return code
    try:
        fields = json.loads(fields_json)
    except (TypeError, ValueError):
        return refuse(1, "--fields is a JSON object of field names and values")
    if not isinstance(fields, dict) or not fields:
        return refuse(1, "--fields is a JSON object of field names and values")
    loaded = load(path)
    if loaded is None:
        return refuse(2, f"cannot read {path}")
    stories, epics = loaded
    item = next((i for i in stories + epics if i["id"] == ref), None)
    if item is None:
        return refuse(1, f"{ref} is not in {path}")
    is_story = ref.startswith("STORY-")
    allowed = STORY_FIELDS if is_story else EPIC_FIELDS
    if not is_story and item.get("status") != "Proposed":
        return refuse(1, f"{ref} is `{item.get('status')}`: the fields of an Epic are written only while it is Proposed. To change an approved Epic, leave your input about it (`gtt idea add --about {ref}`)")
    clean = {}
    for name, value in fields.items():
        if name not in allowed:
            return refuse(1, f"`{name}` is not a field Sonar writes (" + ", ".join(allowed) + "). Status, Approved, Design, Closed and Origin are never written from here")
        text = " ".join(str(value).replace("\r", " ").replace("\n", " ").split())
        if not text:
            return refuse(1, f"`{name}` is empty")
        if len(text) > FIELD_MAX or any(ord(c) < 32 for c in text):
            return refuse(1, f"`{name}` is too long or has control characters")
        if name == "Priority" and text.split(" ")[0].lower() not in PRIORITIES:
            return refuse(1, "`Priority` is urgent, normal or low")
        clean[name] = text
    if (block_sha(path, ref) or "") != (sha or ""):
        print(json.dumps({"ok": False, "ref": ref, "stale": True, "error": "STALE: the backlog changed while you typed"}))
        print("gtt-backlog: STALE - the block of " + ref + " is not the one that was shown; nothing was written.", file=sys.stderr)
        return 3
    if not apply:
        print(json.dumps({"ok": True, "ref": ref, "changed": sorted(clean), "dry_run": True}, ensure_ascii=False))
        return 0
    gtt_human.require("backlog.set", bind={"ref": ref, "sha": sha, "fields": fields_json})
    changed = [name for name, value in clean.items() if set_field(path, ref, name, value)]
    try:
        import gtt_activity
        gtt_activity.human(via or "cli", "backlog.set", ref)
    except Exception:
        pass
    left = ""
    try:
        import gtt_findings as gf
        left = "; ".join(f["text"] for f in gf.report()["findings"] if f["ref"] == ref and f["plane"] == "definition")
    except (Exception, SystemExit):
        pass
    print(json.dumps({"ok": True, "ref": ref, "changed": changed, "left": left, "sha": block_sha(path, ref)}, ensure_ascii=False))
    return 0


def facts(path):
    loaded = load(path)
    if loaded is None:
        return None
    stories, epics = loaded
    by_status = {}
    for story in stories:
        by_status.setdefault(normal(story["status"]) or "no status", []).append(story["id"])
    return {"stories": len(stories), "by_status": by_status,
            "epics": len(epics), "epics_awaiting_approval": [e["id"] for e in epics if e["status"] == "Proposed"]}


def cmd_summary(path):
    data = facts(path)
    if data is None:
        return 2
    order = ("In Progress", "Blocked", "Planned", "Done", "Cancelled", "no status")
    parts = [f"{len(data['by_status'][s])} {s}" for s in order if s in data["by_status"]]
    waiting = data["epics_awaiting_approval"]
    print(f"{data['stories']} Story(ies)" + (": " + ", ".join(parts) if parts else "")
          + f"; {data['epics']} Epic(s)" + (f", awaiting approval: {', '.join(waiting)}" if waiting else ""))
    return 0


def cmd_json(path):
    data = facts(path)
    if data is None:
        return 2
    print(json.dumps(data, indent=2, sort_keys=True))
    return 0


# ----------------------------------------------------------------------------------------------- findings (sections 4.1 and 4.3 of the Sonar order)

GROUP = re.compile(r"\s*([A-Z]{1,4}\d{0,3})\s*[·—–:|-]\s")
HOURS_EMPTY = ("?", "")


def epic_group(title):
    """An upper-case prefix (`E2`, `TX`, `PL1`) before the first separator of a title, or None. It is data of the Epic;
    a page decides whether two Epics sharing it make a group."""
    found = GROUP.match(title or "")
    return found.group(1) if found else None


def planning_declared():
    """True when the project declared delivery planning: its Stories and Epics then owe an estimate."""
    return os.path.isfile(".gtt/delivery.json")


def _value(item, name):
    return (item["fields"].get(name) or "").strip().strip("`")


def _placeholder(text):
    text = PLACEHOLDER.sub("", text).strip().strip(SEPARATORS)
    return text.lower() in ("", "?", "tbd", "todo")


# ----------------------------------------------------------------------------------------------- what comes next (one function)

ORDER_FILE = "gtt-domain/order.md"
ORDER_BLOCK = re.compile(r"```gtt-order[ \t]*\n(.*?)\n?```", re.S)
ORDER_REF = re.compile(r"^EPIC-\d+$")
CLOSED_EPIC = ("Completed", "Cancelled")
EPIC_REF = re.compile(r"\bEPIC-\d+\b")


def order_list(path=ORDER_FILE):
    """The refs of the `gtt-order` block of gtt-domain/order.md, in the person's order, without repeats. [] when there is no file or no list."""
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read().replace("\r\n", "\n")
    except OSError:
        return []
    found = ORDER_BLOCK.search(text)
    out = []
    for line in (found.group(1).split("\n") if found else []):
        ref = line.strip().strip("`").split("#")[0].strip().upper()
        if ORDER_REF.match(ref) and ref not in out:
            out.append(ref)
    return out


def order_sha(refs):
    """The sha the person's list is saved against: what was seen is what is replaced."""
    import hashlib
    return hashlib.sha256("\n".join(refs).encode("utf-8")).hexdigest()


def execution_order(loaded=None, order=None, hypothetical=None, waits=None):
    """THE function that says what comes next, for every part of GTT. One entry per open Epic, in the order the work is taken:

      1. the Epics under way that the person did not place (their Stories are being worked), in file order;
      2. the Epics with `Priority: urgent` that the person did not place (`via` urgent): before the list, and nothing is written;
      3. the person's list (gtt-domain/order.md), as it is; refs that are closed or do not exist are ignored;
      4. the rest, by `Priority` (normal, then low), then the Epics that unblock others, then file order, each after the Epics it depends on.

    Entry: ref, pos (1..), via (in_progress | urgent | list | backlog), listed, lane, in_progress, can_start, why_not, next_story, ready_stories,
    depends. `why_not` is a list: proposed | depends:EPIC-n | blocked | no_ready_story | waits_human:STORY-n (each stops the Epic) and
    unknown_dep:EPIC-n (says a `Depends on` names an Epic that does not exist, and stops nothing). A dependency that is Completed or
    Cancelled is satisfied. `loaded` is (stories, epics) already parsed; `order` replaces the file's list; `hypothetical` is
    {"order": [...], "urgent": [ref...]}: what the plan would be if (it writes nothing); `waits` is {story: why} of Stories that wait for the
    human (the caller reads the findings: this function does not, because the findings call it)."""
    if loaded is None:
        loaded = load(DEFAULT)
        if loaded is None:
            return []
    stories, epics = loaded
    hypothetical = hypothetical or {}
    if order is None:
        order = order_list()
    if hypothetical.get("order") is not None:
        order = list(hypothetical["order"])
    urgent = {r.upper() for r in (hypothetical.get("urgent") or [])}
    waits = waits or {}
    known = {e["id"]: e for e in epics}
    own = {}
    for s in stories:
        own.setdefault(s["epic"], []).append(s)
    openish = [e for e in epics if normal(e["status"]) not in CLOSED_EPIC]
    rows = {}
    for index, e in enumerate(openish):
        mine = [s for s in own.get(e["id"], []) if normal(s["status"]) != "Cancelled"]
        states = [normal(s["status"]) for s in mine]
        started = e["status"] == "In Progress" or "In Progress" in states or ("Done" in states and any(x != "Done" for x in states))
        why = []
        if e["status"] == "Proposed":
            why.append("proposed")
        depends = []
        for d in EPIC_REF.findall(e["fields"].get("Depends on", "")):
            if d == e["id"] or d in depends:
                continue
            depends.append(d)
            if d not in known:
                why.append(f"unknown_dep:{d}")
            elif normal(known[d]["status"]) not in CLOSED_EPIC:
                why.append(f"depends:{d}")
        planned = [s["id"] for s in mine if normal(s["status"]) == "Planned"]
        ready = [i for i in planned if i not in waits]
        if not ready:
            if planned:
                why.append(f"waits_human:{planned[0]}")
            elif "Blocked" in states:
                why.append("blocked")
            else:
                why.append("no_ready_story")
        stops = [w for w in why if not w.startswith("unknown_dep:")]
        rows[e["id"]] = {"ref": e["id"], "index": index, "lane": _value(e, "Lane") or "main", "in_progress": started or "In Progress" in states,
                         "working": "In Progress" in states, "priority": priority_of(e) if e["id"] not in urgent else "urgent",
                         "listed": False, "via": "backlog", "can_start": not stops, "why_not": why,
                         "next_story": ready[0] if ready and not stops else None, "ready_stories": ready, "depends": depends}
    placed = []
    for ref in order:
        if ref in rows and ref not in placed:
            placed.append(ref)
            rows[ref]["listed"] = True
    rest = [r for r in rows.values() if not r["listed"]]
    unblocks = {}
    for r in rows.values():
        for d in r["depends"]:
            unblocks[d] = unblocks.get(d, 0) + 1
    backlog = sorted((r for r in rest if not r["in_progress"] and r["priority"] != "urgent"),
                     key=lambda r: (RANK[r["priority"]], -unblocks.get(r["ref"], 0), r["index"]))
    sequence = ([r for r in rest if r["in_progress"]]
                + [r for r in rest if not r["in_progress"] and r["priority"] == "urgent"]
                + [rows[ref] for ref in placed]
                + _deps_first(backlog, rows))
    for pos, row in enumerate(sequence, 1):
        row["pos"] = pos
        if row["listed"]:
            row["via"] = "list"
        elif row["in_progress"]:
            row["via"] = "in_progress"
        elif row["priority"] == "urgent":
            row["via"] = "urgent"
    return sequence


def _deps_first(sequence, rows):
    """`sequence` with every Epic after the Epics it depends on (when those are in it): stable, and a cycle keeps its order."""
    left, out, seen = list(sequence), [], set()
    inside = {r["ref"] for r in sequence}
    while left:
        pick = next((r for r in left if all(d in seen or d not in inside or d == r["ref"] for d in r["depends"])), left[0])
        left.remove(pick)
        out.append(pick)
        seen.add(pick["ref"])
    return out


def busy_fronts(loaded=None):
    """The fronts (`Lane`, `main` when none) that have a Story In Progress in an open Epic: each works one Story at a time."""
    if loaded is None:
        loaded = load(DEFAULT)
        if loaded is None:
            return set()
    stories, epics = loaded
    lane = {e["id"]: (_value(e, "Lane") or "main") for e in epics if normal(e["status"]) not in CLOSED_EPIC}
    return {lane[s["epic"]] for s in stories if s["epic"] in lane and normal(s["status"]) == "In Progress"}


def next_story_ref(front=None, loaded=None, waits=None, rows=None):
    """The Story that comes next: the first of the first Epic that can start, on a front with no Story In Progress (`front` limits it to one front).
    None when every candidate front is busy or nothing can start."""
    if loaded is None:
        loaded = load(DEFAULT)
        if loaded is None:
            return None
    rows = rows if rows is not None else execution_order(loaded, waits=waits)
    busy = busy_fronts(loaded)
    for row in rows:
        if row["can_start"] and row["lane"] not in busy and (front is None or row["lane"] == front):
            return row["next_story"]
    return None


def next_refs(per_front=2, loaded=None):
    """The Stories that come next, with the Epics that own them: the ones In Progress and, on each front, the first `per_front` ready ones
    of the Epics that can start, in `execution_order`."""
    if loaded is None:
        loaded = load(DEFAULT)
        if loaded is None:
            return set()
    stories, epics = loaded
    state = {e["id"]: normal(e["status"]) for e in epics}
    rows = execution_order(loaded)
    out, taken = set(), {}
    for s in stories:
        if s["epic"] and state.get(s["epic"]) not in CLOSED_EPIC and normal(s["status"]) == "In Progress":
            out.add(s["id"])
            out.add(s["epic"])
    for row in rows:
        if not row["can_start"]:
            continue
        for ref in row["ready_stories"]:
            if taken.get(row["lane"], 0) < per_front:
                taken[row["lane"]] = taken.get(row["lane"], 0) + 1
                out.add(ref)
                out.add(row["ref"])
    return out


def ready_planned(loaded=None, waits=None):
    """The Planned Stories that can start, in the order they will be taken (those of the Epics `execution_order` says can start)."""
    return [ref for row in execution_order(loaded, waits=waits) if row["can_start"] for ref in row["ready_stories"]]


def _open_asks():
    """{story or epic id: ASK ref} for the open questions that block something."""
    try:
        import gtt_pending
        return {b: r.get("ref") or r.get("id") for r in gtt_pending.summary()["blocking"] for b in (re.findall(r"(?:STORY|EPIC)-\d+", str(r.get("blocks") or "")))}
    except (Exception, SystemExit):
        return {}


def _gaps():
    try:
        import gtt_provenance as pv
        found = pv.Findings() if hasattr(pv, "Findings") else None
        gaps, _ = pv.load_gaps(found)
        return {g["id"]: g for g in gaps}
    except (Exception, SystemExit):
        return None


def findings(path=DEFAULT):
    """The definition findings of the plan: what an Epic or a Story still lacks, with the reference it sticks to."""
    import gtt_findings as gf
    cfg = gf.contract()
    loaded = load(path)
    if loaded is None:
        return []
    stories, epics = loaded
    out, src = [], "gtt_backlog"
    planning = planning_declared()
    deferred = [d.lower() for d in cfg.get("deferred_done_when", [])]
    gap_re = re.compile(cfg.get("gap_cite", r"GAP-\d{3,}"))
    gaps, asks = _gaps(), _open_asks()
    declared = {e["id"] for e in epics if _value(e, "Design") and not blank(_value(e, "Design"))}
    for e in epics:
        raw = e.get("status", "")
        where = f"{path}:{e['line']}"
        if raw in ("Completed", "Cancelled"):
            continue
        missing = []
        if raw == "Proposed":
            missing = [n for n in ("Goal", "Scope", "Out of Scope") if blank(e["fields"].get(n, ""))]
            if missing:
                out.append(gf.make("DEF-EPIC-INTENT", e["id"], where, src, epic=e["id"], what=", ".join(missing)))
        est = e["fields"].get("Estimate", "")
        if planning and (blank(est) or _placeholder(est)):
            out.append(gf.make("DEF-EPIC-ESTIMATE", e["id"], where, src, epic=e["id"]))
        if raw == "Proposed" and not missing and not (planning and (blank(est) or _placeholder(est))):
            out.append(gf.make("DEF-EPIC-PROPOSED", e["id"], where, src, epic=e["id"]))
    epic_status = {e["id"]: e.get("status", "") for e in epics}
    for s in stories:
        st = normal(s["status"])
        if st in ("Done", "Cancelled") or epic_status.get(s["epic"]) in ("Completed", "Cancelled"):
            continue
        where, ref, epic = f"{path}:{s['line']}", s["id"], s["epic"]
        f = s["fields"]
        if "Estimate" in f:
            if blank(f["Estimate"]) or _placeholder(f["Estimate"]):
                out.append(gf.make("DEF-STORY-ESTIMATE", ref, where, src, epic=epic))
        elif planning:
            out.append(gf.make("DEF-STORY-ESTIMATE", ref, where, src, epic=epic))
        if epic in declared and blank(f.get("Implements", "")):
            out.append(gf.make("DEF-STORY-IMPLEMENTS", ref, where, src, epic=epic))
        done = f.get("Done when", "")
        why = None
        if blank(done):
            why = "empty" if gf.language() == "en" else "vacío"
        elif any(d in done.lower() for d in deferred):
            why = "deferred" if gf.language() == "en" else "diferido"
        elif not (TEST_PATH.search(done) or RUN_EVIDENCE.search(done)):
            why = "without executable evidence" if gf.language() == "en" else "sin evidencia ejecutable"
        if why:
            out.append(gf.make("DEF-STORY-DONE-WHEN", ref, where, src, epic=epic, what=why))
        for gid in dict.fromkeys(gap_re.findall(" ".join(v for k, v in f.items() if k not in ("Closed",)))):
            known = (gaps or {}).get(gid)
            if gaps is None:
                break
            if known and known["kind"] in ("OPEN", "BLOCKING"):
                out.append(gf.make("DEF-STORY-GAP", ref, where, src, epic=epic, gap=gid, state=known["kind"]))
            else:
                out.append(gf.make("DEF-STORY-GAP-STALE", ref, where, src, epic=epic, gap=gid, state="RESOLVED" if known else ("not in the register" if gf.language() == "en" else "fuera del registro")))
        if st == "Blocked":
            if ref in asks:
                out.append(gf.make("DEF-STORY-BLOCKED", ref, where, src, epic=epic, ask=asks[ref]))
            elif blank(f.get("Blocked by", "")):
                out.append(gf.make("DEF-STORY-BLOCKED-NOCAUSE", ref, where, src, epic=epic))
    out.extend(_notes(path, stories, gf, src))
    return out


NOTE_SECTIONS = (("Current Focus", ("In Progress",)), ("Next Work", ("Planned", "In Progress")), ("Blocked", ("Blocked",)))


def _notes(path, stories, gf, src):
    """*Current Focus*, *Next Work* and *Blocked* name a Story that is in another state."""
    try:
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().replace("\r\n", "\n").split("\n")
    except OSError:
        return []
    state = {s["id"]: normal(s["status"]) for s in stories}
    out, current = [], None
    for number, line in enumerate(lines, 1):
        head = re.match(r"^##\s+(.*?)\s*$", line)
        if head:
            current = next(((n, ok) for n, ok in NOTE_SECTIONS if head.group(1).lower().startswith(n.lower())), None)
            continue
        if line.startswith("#") and not line.startswith("##"):
            current = None
        if current is None:
            continue
        for ref in dict.fromkeys(re.findall(r"STORY-\d+", line)):
            if ref in state and state[ref] not in current[1]:
                out.append(gf.make("DEF-NOTES-STALE", ref, f"{path}:{number}", src, section=current[0], story=ref, state=state[ref]))
    return out


def main(argv):
    if len(argv) >= 3 and argv[1] == "check" and "--json" in argv[2:]:
        rest = [a for a in argv[2:] if a != "--json"]
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        print(json.dumps({"schema": 1, "kind": "gtt-backlog-findings", "findings": findings(rest[0] if rest else DEFAULT)}, indent=2, ensure_ascii=False))
        return 0
    commands = {"check": cmd_check, "summary": cmd_summary, "json": cmd_json}
    if len(argv) >= 3 and argv[1] == "set":
        import argparse
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        sp = argparse.ArgumentParser(prog="gtt_backlog.py set")
        sp.add_argument("ref")
        sp.add_argument("--sha", required=True)
        sp.add_argument("--fields", required=True)
        sp.add_argument("--via", default="cli")
        sp.add_argument("--backlog", default=DEFAULT)
        sp.add_argument("--apply", action="store_true")
        a = sp.parse_args(argv[2:])
        return cmd_set(a.backlog, a.ref, a.sha, a.fields, a.via, a.apply)
    if len(argv) >= 2 and argv[1] == "reorder":
        rest = [a for a in argv[2:] if a != "--apply"]
        return cmd_reorder(rest[0] if rest else DEFAULT, "--apply" in argv[2:])
    if len(argv) < 2 or argv[1] not in commands:
        print("usage: gtt_backlog.py check|summary|json [backlog.md] | reorder [backlog.md] [--apply]", file=sys.stderr)
        return 2
    return commands[argv[1]](argv[2] if len(argv) > 2 else DEFAULT)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
