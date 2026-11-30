#!/usr/bin/env python3
"""GTT notes: the person's own notebook about the development, before anything is an idea they launch.

  gtt_notes.py add --topic T (--text X | --file F) [--doc PATH] [--ref REF] [--by NAME] [--via DOOR] [--apply]
  gtt_notes.py link --topic SLUG --entry KEY --idea IDEA-n [--via DOOR] [--apply]
  gtt_notes.py index [--apply]
  gtt_notes.py list [--json]

One markdown file per topic in gtt-domain/notes/, appended to and never rewritten above what is added, and INDEX.md
generated from them. The files are the person's: they may be edited by hand, and a file made by hand is a topic too.
A note has no authority and starts nothing (contract/notes.json says what it is not). Without --apply nothing is
written. Exit 0 = ok, 1 = refused, 2 = cannot run, 3 = STALE (the note changed since it was read).
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import unicodedata
import urllib.parse

CONTRACT = os.path.join(".gtt", "contract", "notes.json")
PREFIX = "gtt-notes"
REF = re.compile(r"(?:EPIC|STORY|GAP|ADR|PROP|IDEA|ASK|DEC|REV|CHANGE)-[A-Za-z0-9-]+")
HEADING = re.compile(r"^##(?!#)\s+(.*)$")
STAMP = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}))?\s*(?:·\s*(.*))?$")
FENCE = re.compile(r"^\s{0,3}(```|~~~)")
LINK = re.compile(r"\[[^\]]*\]\(\s*(<[^>]*>|[^)\s]+)\s*\)")


class Refused(Exception):
    def __init__(self, message, code=1):
        super().__init__(message)
        self.code = code


def contract():
    try:
        with open(CONTRACT, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        raise Refused(f"{CONTRACT} is missing or unreadable; this Bootstrap does not carry notes.", 2)


def language():
    try:
        with open(os.path.join(".gtt", "methodology.json"), encoding="utf-8") as handle:
            value = json.load(handle).get("language")
    except (OSError, ValueError, AttributeError):
        value = None
    return value if value in ("es", "en") else "en"


# ------------------------------------------------------------------------------------------------- paths

def inside(path):
    """True when `path`, with every link followed, is inside the project."""
    root = os.path.realpath(".")
    real = os.path.realpath(path)
    return real == root or real.startswith(root.rstrip(os.sep) + os.sep)


def project_path(value):
    """A document the person names, as a path from the project root; Refused when it is not a file of this project."""
    raw = str(value or "").strip().strip("`'\"").replace("\\", "/")
    if not raw:
        return None
    if os.path.isabs(raw):
        if not inside(raw):
            raise Refused(f"`{raw}` is outside this project: name a file of the project.")
        raw = os.path.relpath(os.path.realpath(raw), os.path.realpath(".")).replace(os.sep, "/")
    parts = [p for p in raw.split("/") if p not in ("", ".")]
    path = "/".join(parts)
    if not parts or ".." in parts or re.match(r"^[A-Za-z]:", path):
        raise Refused(f"`{raw}` is not a path from the project root.")
    if any(c in path for c in "\n\r<>[]"):
        raise Refused("a document path cannot hold line breaks, brackets or angle brackets.")
    if not os.path.isfile(path):
        raise Refused(f"`{path}` does not exist in this project: check the path, or save the note without it.")
    if not inside(path):
        raise Refused(f"`{path}` is a link to a file outside this project.")
    return path


def folder(c):
    path = c["dir"]
    if os.path.exists(path) and (not os.path.isdir(path) or not inside(path)):
        raise Refused(f"`{path}` is not a folder of this project.")
    return path


def read_file(path):
    """The text of a note file, or None when it is not there; Refused when it cannot be kept as it is."""
    if os.path.islink(path):
        raise Refused(f"`{path}` is a link: GTT writes only plain files.")
    try:
        with open(path, "rb") as handle:
            return handle.read().decode("utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as error:
        raise Refused(f"`{path}` cannot be read as UTF-8 text, so it is left as it is ({error.__class__.__name__}).")


def write_file(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp{os.getpid()}"
    with open(tmp, "wb") as handle:
        handle.write(text.encode("utf-8"))
    os.replace(tmp, path)


def slugify(text, limit):
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:limit].strip("-")
    return slug or "n-" + hashlib.sha1(text.strip().casefold().encode("utf-8")).hexdigest()[:10]


# ------------------------------------------------------------------------------------------------- reading

def split_entries(text):
    """(preamble lines, [(heading text, lines of the block)]). A `##` inside a code block is not a new note."""
    preamble, entries, fence = [], [], None
    for line in text.replace("\r\n", "\n").split("\n"):
        mark = FENCE.match(line)
        if mark:
            fence = None if fence == mark.group(1) else (fence or mark.group(1))
        head = None if fence or mark else HEADING.match(line)
        if head:
            entries.append((head.group(1).strip(), [line]))
        elif entries:
            entries[-1][1].append(line)
        else:
            preamble.append(line)
    return preamble, entries


def local_target(target, base):
    """The project path a link of a note points to, or None (an address, an anchor, a file outside the project)."""
    target = target.strip("<>").split("#", 1)[0]
    if not target or re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("/"):
        return None
    path = os.path.normpath(os.path.join(base, urllib.parse.unquote(target))).replace(os.sep, "/")
    return None if path == ".." or path.startswith("../") else path


def meta_pattern(c, key):
    words = "|".join(re.escape(c["labels"][lang][key]) for lang in c["labels"])
    return re.compile(rf"^\s*[-*]\s+(?:{words})\s*:\s*(.+?)\s*$", re.I)


def parse_block(c, lines):
    """One note: its words without the lines GTT adds, the documents it names, its references and the ideas it became."""
    docs, refs, ideas, body = [], [], [], []
    patterns = {key: meta_pattern(c, key) for key in ("doc", "ref", "idea")}
    fence = None
    for line in lines:
        mark = FENCE.match(line)
        if mark:
            fence = None if fence == mark.group(1) else (fence or mark.group(1))
        if fence or mark:
            body.append(line)
            continue
        found = {key: pattern.match(line) for key, pattern in patterns.items()}
        for target in LINK.findall(line):
            path = local_target(target, c["dir"])
            if path and path not in docs and not path.startswith(c["dir"] + "/"):
                docs.append(path)
        if found["doc"]:
            if not LINK.search(found["doc"].group(1)):
                path = found["doc"].group(1).strip("`")
                if path not in docs and not path.startswith(("/", "..")):
                    docs.append(path)
            continue
        if found["ref"]:
            refs += [r for r in REF.findall(found["ref"].group(1)) if r not in refs]
            continue
        if found["idea"]:
            ideas += [r for r in re.findall(r"IDEA-\d+", found["idea"].group(1)) if r not in ideas]
            continue
        body.append(line)
    return "\n".join(body).strip(), docs, refs, ideas


def summary_of(c, body):
    for line in body.split("\n"):
        text = LINK.sub(lambda m: m.group(0)[1:m.group(0).index("]")], line)
        text = re.sub(r"^[\s>#*+-]+", "", text).replace("**", "").replace("`", "").strip()
        if text and not FENCE.match(line):
            limit = c["limits"]["summary_chars"]
            return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"
    return ""


def key_of(lines):
    return hashlib.sha1("\n".join(lines).strip().encode("utf-8")).hexdigest()[:12]


def parse_topic(c, path, text):
    preamble, blocks = split_entries(text)
    stem = os.path.basename(path)[:-3]
    title = next((l[2:].strip() for l in preamble if l.startswith("# ") and l[2:].strip()), stem)
    entries = []
    for heading, lines in blocks:
        stamp = STAMP.match(heading)
        body, docs, refs, ideas = parse_block(c, lines[1:])
        entries.append({"key": key_of(lines), "at": " ".join(x for x in stamp.group(1, 2) if x) if stamp else None,
                        "by": (stamp.group(3) or None) if stamp else None, "heading": None if stamp else heading,
                        "text": body, "docs": docs, "refs": refs, "ideas": ideas})
    if entries:
        last = entries[-1]
        summary = summary_of(c, last["text"]) or last["heading"] or ""
        latest = max((e["at"] for e in entries if e["at"]), default=None)
    else:
        rest = [l for l in preamble if not l.startswith("# ") and not l.startswith("<!--")]
        body, docs, _refs, _ideas = parse_block(c, rest)
        summary, latest = summary_of(c, body), None
        if body:
            entries = [{"key": key_of(rest), "at": None, "by": None, "heading": None, "text": body, "docs": docs, "refs": [], "ideas": []}]
    documents = []
    for entry in reversed(entries):
        documents += [d for d in entry["docs"] if d not in documents]
    return {"slug": stem, "title": title, "path": path.replace(os.sep, "/"), "latest": latest, "summary": summary, "documents": documents, "entries": entries}


def topics(c):
    """Every topic, the one written last first. A file that cannot be read is left out: it never stops the reading."""
    base = c["dir"]
    found = []
    try:
        names = sorted(os.listdir(base)) if os.path.isdir(base) and inside(base) else []
    except OSError:
        names = []
    for name in names:
        if not name.lower().endswith(".md") or name[:-3].casefold() in c["reserved"] or name.startswith("."):
            continue
        path = f"{base}/{name}"
        try:
            text = read_file(path)
        except Refused:
            continue
        if text is not None:
            found.append(parse_topic(c, path, text))
    found.sort(key=lambda t: t["title"].casefold())
    found.sort(key=lambda t: t["latest"] or "", reverse=True)
    return found


def find_topic(c, wanted):
    """The topic a name or a slug means: by the file's name or by its title, whatever the capitals and accents."""
    limit = c["limits"]["slug_chars"]
    slug = slugify(wanted, limit)
    rows = topics(c)
    for row in rows:
        if slugify(row["slug"], limit) == slug:
            return row
    for row in rows:
        if slugify(row["title"], limit) == slug:
            return row
    return None


# ------------------------------------------------------------------------------------------------- the index

def link_to(c, path, text=None):
    relative = os.path.relpath(path, c["dir"]).replace(os.sep, "/")
    target = f"<{relative}>" if re.search(r"[\s()]", relative) else relative
    return f"[{text or path}]({target})"


def cell(text):
    return str(text or "").replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ").strip() or "—"


def index_text(c, rows):
    words = c["labels"][language()]
    out = [f"# {words['index_title']}", "", c["markers"]["index"], "", words["index_intro"], ""]
    if not rows:
        return "\n".join(out + [words["empty"], ""])
    out += ["| " + " | ".join(words["columns"]) + " |", "|" + "---|" * len(words["columns"])]
    for t in rows:
        title = t["title"].replace("[", "(").replace("]", ")")
        docs = [link_to(c, d, os.path.basename(d)) for d in t["documents"][:5] if os.path.isfile(d)]
        out.append("| " + " | ".join([cell(link_to(c, t["path"], title)), cell((t["latest"] or "")[:10]), cell(t["summary"]), cell(", ".join(docs))]) + " |")
    return "\n".join(out + [""])


def write_index(c):
    """(path, None) when written; (path, why) when a file GTT did not generate is there, which is left alone."""
    path = f"{folder(c)}/{c['index']}"
    current = read_file(path)
    if current is not None and c["markers"]["index"] not in current:
        return path, f"`{path}` exists and GTT did not generate it, so it is left as it is; rename it and save a note to get the index."
    fresh = index_text(c, topics(c))
    if fresh != current:
        write_file(path, fresh)
    return path, None


# ------------------------------------------------------------------------------------------------- writing

def keep_inside_one_note(text):
    """The person's words as one note: a title of theirs does not start another one, and a code block they left open is closed."""
    out, fence = [], None
    for line in text.replace("\r\n", "\n").replace("\r", "\n").strip("\n").split("\n"):
        mark = FENCE.match(line)
        if mark:
            fence = None if fence == mark.group(1) else (fence or mark.group(1))
        elif not fence:
            line = re.sub(r"^#{1,2}(?=\s)", "###", line)
        out.append(line.rstrip())
    if fence:
        out.append(fence)
    return "\n".join(out)


def now():
    if os.environ.get("GTT_NOW"):
        import gtt_pending
        return gtt_pending.now_dt()
    return datetime.datetime.now()                # the person's own clock: a note is dated the day they wrote it


def author(by):
    try:
        import gtt_inbox
        return gtt_inbox.human_name(by)
    except (Exception, SystemExit):
        return by or ""


def cmd_add(args, c):
    limits = c["limits"]
    topic = " ".join((args.topic or "").split())
    if not topic or len(topic) > limits["topic_chars"]:
        raise Refused(f"a note needs a topic of at most {limits['topic_chars']} characters.")
    text = args.text
    if args.file:
        try:
            with open(args.file, encoding="utf-8") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError) as error:
            raise Refused(f"cannot read {args.file} ({error.__class__.__name__}).")
    text = keep_inside_one_note(text or "")
    if not text.strip():
        raise Refused("the note is empty.")
    if len(text) > limits["text_chars"]:
        raise Refused(f"the note is {len(text)} characters; the limit is {limits['text_chars']}. Split it in two.")
    doc = project_path(args.doc)
    refs = [r for r in re.split(r"[\s,;]+", (args.ref or "").strip()) if r]
    bad = [r for r in refs if not REF.fullmatch(r)]
    if bad:
        raise Refused(f"`{bad[0]}` is not a reference: EPIC-001, STORY-003, GAP-004...")
    folder(c)
    existing = find_topic(c, topic)
    if existing:
        path = existing["path"]
    else:
        slug = slugify(topic, limits["slug_chars"])
        if slug in c["reserved"]:
            slug += "-notes"
        path = f"{c['dir']}/{slug}.md"
        if os.path.exists(path):          # there but unreadable: never written over
            read_file(path)
            raise Refused(f"`{path}` exists and is not a topic of this name.")
    words = c["labels"][language()]
    who = " ".join(author(args.by).split()).replace("·", "-")
    stamp = now().strftime("%Y-%m-%d %H:%M")
    block = [f"## {stamp}" + (f" · {who}" if who else ""), "", text]
    meta = ([f"- {words['doc']}: {link_to(c, doc)}"] if doc else []) + ([f"- {words['ref']}: {', '.join(refs)}"] if refs else [])
    if meta:
        block += [""] + meta
    block = "\n".join(block) + "\n"
    if not args.apply:
        print(f"{PREFIX}: dry run - would add to {path}:\n{block}(nothing written; re-run with --apply)")
        return 0
    current = read_file(path)
    if current is None:
        current = f"# {topic}\n\n{c['markers']['topic']}\n"
    crlf = "\r\n" in current
    addition = ("" if current.endswith("\n") else "\n") + "\n" + block
    write_file(path, current + (addition.replace("\n", "\r\n") if crlf else addition))      # what was there stays byte for byte
    print(f"{PREFIX}: noted in {path}")
    index, why = write_index(c)
    print(f"{PREFIX}: {why}" if why else f"{PREFIX}: index updated in {index}")
    return 0


def cmd_link(args, c):
    if not re.fullmatch(r"IDEA-\d+", args.idea or ""):
        raise Refused("--idea names the idea the note became: IDEA-001.")
    row = find_topic(c, args.topic or "")
    if not row:
        raise Refused(f"no topic `{args.topic}`.")
    text = read_file(row["path"]) or ""
    crlf = "\r\n" in text
    lines = text.replace("\r\n", "\n").split("\n")
    _preamble, blocks = split_entries(text)
    start = len(lines) - sum(len(block) for _h, block in blocks)
    for _heading, block in blocks:
        end = start + len(block)
        if key_of(block) == args.entry:
            if args.idea in parse_block(c, block[1:])[3]:
                print(f"{PREFIX}: {row['path']} already names {args.idea}")
                return 0
            last = max(i for i in range(start, end) if lines[i].strip())
            added = ([] if re.match(r"^\s*[-*]\s", lines[last]) else [""]) + [f"- {c['labels'][language()]['idea']}: {args.idea}"]
            if not args.apply:
                print(f"{PREFIX}: dry run - would add to {row['path']}: {added[-1]}\n(nothing written; re-run with --apply)")
                return 0
            lines[last + 1:last + 1] = added
            fresh = "\n".join(lines)
            write_file(row["path"], fresh.replace("\n", "\r\n") if crlf else fresh)
            print(f"{PREFIX}: {row['path']} now names {args.idea}")
            write_index(c)
            return 0
        start = end
    raise Refused("STALE - that note changed since it was read; nothing was written. Reload and try again.", 3)


def cmd_index(args, c):
    if not args.apply:
        print(f"{PREFIX}: dry run - would write {c['dir']}/{c['index']} from {len(topics(c))} topic(s)\n(nothing written; re-run with --apply)")
        return 0
    if not os.path.isdir(c["dir"]):
        print(f"{PREFIX}: no notes yet")
        return 0
    path, why = write_index(c)
    print(f"{PREFIX}: {why}" if why else f"{PREFIX}: index updated in {path}")
    return 1 if why else 0


def cmd_list(args, c):
    rows = topics(c)
    if args.json:
        print(json.dumps({"schema": 1, "topics": rows}, indent=2, ensure_ascii=False))
        return 0
    if not rows:
        print(c["labels"][language()]["empty"])
    for t in rows:
        print(f"{(t['latest'] or '—')[:10]:10}  {t['title']} - {t['summary']}  ({t['path']})")
    return 0


# ------------------------------------------------------------------------------------------------- the way of a note
#
# A note holds one link, `In the Inbox: IDEA-n`. Everything after it is already written by GTT and is only followed here,
# never stored: the idea -> the proposal that cites it -> the Epics and Stories that cite either one in `Origin` -> their
# status. The steps: note, idea, analysis, story, done. `turn` says who it waits for: you, agent or none.

STEPS = ("note", "idea", "analysis", "story", "done")


def flow_context():
    """What the way is followed through, read once per snapshot. None when this Bootstrap has no inbox."""
    try:
        import gtt_inbox
        import gtt_inbox_reconcile
        ic = gtt_inbox.contract()
        entries = gtt_inbox.entries(ic)
        stories, epics = gtt_inbox_reconcile.backlog_items()
    except (Exception, SystemExit):
        return None
    return {"ic": ic, "inbox": gtt_inbox, "reconcile": gtt_inbox_reconcile, "by_ref": {e["ref"]: e for e in entries},
            "entries": entries, "stories": stories, "epics": epics}


def triage_of(entry, ctx):
    line = next((l for l in reversed(entry["trail"]) if l["key"] == "triage"), None)
    return ctx["inbox"].triage_info(line["value"], ctx["ic"])["result"] if line else None


def work_of(chain, ctx):
    """(Epics, Stories) that came out of these entries: what cites them, and the Stories of an Epic that does."""
    epics, stories = {}, {}
    for entry in chain:
        found_stories, found_epics = [], []
        for item in ctx["reconcile"].outputs_of(entry, ctx["stories"], ctx["epics"]):
            (found_epics if item["id"].startswith("EPIC-") else found_stories).append(item)
        epics.update({x["id"]: x for x in found_epics})
        stories.update({x["id"]: x for x in found_stories})
    for item in ctx["stories"]:
        if item.get("epic") in epics:
            stories.setdefault(item["id"], item)
    return [epics[k] for k in sorted(epics)], [stories[k] for k in sorted(stories)]


def flow(ref, ctx):
    """Where the idea a note became stands today."""
    idea = ctx["by_ref"].get(ref)
    if not idea:
        return {"idea": ref, "step": "idea", "state": "missing", "turn": "none", "refs": [], "stories": None}
    proposals = sorted((e for e in ctx["entries"] if e["kind"] == "PROP" and e["origin"] == ref), key=lambda e: e["number"])
    front = proposals[-1] if proposals else idea
    epics, stories = work_of([idea] + proposals, ctx)
    status = [str(x.get("status") or "").strip().strip("`") for x in stories]
    counted = [x for x in status if x != "Cancelled"]
    tally = {"total": len(counted), "done": counted.count("Done"), "in_progress": counted.count("In Progress"), "blocked": counted.count("Blocked")}
    refs = [front["ref"]] if front is not idea else []
    refs += [x["id"] for x in epics] + [x["id"] for x in stories][:8]

    def at(step, state, turn):
        return {"idea": ref, "step": step, "state": state, "turn": turn, "refs": refs, "stories": tally if counted else None}

    stage = front["stage"]
    if stage in ("parked", "rejected"):
        return at("analysis" if proposals else "idea", stage, "none")
    if counted and tally["done"] == tally["total"]:
        return at("done", "done", "none")
    if stage == "closed":
        result = triage_of(idea, ctx)
        if stories and not counted:
            return at("story", "cancelled", "none")
        if result in ("covered", "incorporated"):
            return at("analysis", result, "none")
        closing = next((l["value"].lower() for l in reversed(front["trail"]) if l["key"] == "closed"), "")
        done_words = [labels["phrase"]["done"].lower() for labels in ctx["ic"]["labels"].values()]
        return at("done", "done", "none") if any(closing.startswith(w) for w in done_words) else at("analysis", "closed", "none")
    if counted:
        if tally["in_progress"]:
            return at("story", "in_progress", "agent")
        if tally["blocked"] and tally["blocked"] + tally["done"] == tally["total"]:
            return at("story", "blocked", "none")
    waits_approval = any(str(x.get("status") or "").strip() == "Proposed" for x in epics)
    if stage == "new" and not stories and not epics:
        return at("analysis", "question", "you") if triage_of(front, ctx) == "ask" else at("idea", "waiting_triage", "agent")
    if stage == "review":
        return at("analysis", "review", "you")
    if stage == "accepted":
        return at("analysis", "preparing", "agent")
    if stage == "ratify":
        return at("analysis", "ratify", "you")
    if waits_approval:
        return at("story", "approve", "you")
    return at("story", "planned", "agent") if counted else at("story", "to_write", "agent")


# ------------------------------------------------------------------------------------------------- for Sonar

def snapshot():
    """What Sonar draws, within a size budget (the newest topics and notes first). Read only. None when this Bootstrap carries no notes."""
    try:
        c = contract()
    except Refused:
        return None
    limits = c["limits"]
    rows = topics(c)
    ctx = flow_context() if any(e["ideas"] for t in rows for e in t["entries"]) else None
    out, used = [], 0
    for t in rows[: limits["snapshot_topics"]]:
        entries = []
        for e in reversed(t["entries"][-limits["snapshot_entries"]:]):
            body = e["text"][: limits["snapshot_entry_chars"]]
            if used + len(body) > limits["snapshot_chars"]:
                break
            used += len(body)
            entries.append({"key": e["key"], "at": e["at"], "by": e["by"], "heading": e["heading"], "text": body, "cut": len(body) < len(e["text"]),
                            "docs": [{"path": d, "exists": os.path.isfile(d) and inside(d)} for d in e["docs"]], "refs": e["refs"], "ideas": e["ideas"],
                            "flows": [flow(i, ctx) for i in e["ideas"]] if ctx else []})
        out.append({"slug": t["slug"], "title": t["title"], "path": t["path"], "latest": t["latest"], "summary": t["summary"],
                    "count": len(t["entries"]), "entries": entries})
    return {"dir": c["dir"], "index": f"{c['dir']}/{c['index']}", "topics": out, "omitted": max(0, len(rows) - len(out)),
            "limits": {"topic": limits["topic_chars"], "text": limits["text_chars"]}}


def linked_documents():
    """The markdown documents the notes name (and the topics themselves), so that Sonar can open them. Only files of the project."""
    try:
        c = contract()
    except Refused:
        return []
    rows, found = topics(c), []
    for t in rows:
        for path in t["documents"]:
            parts = path.split("/")
            if (path.lower().endswith(".md") and path not in found and not any(p.startswith(".") for p in parts)
                    and os.path.isfile(path) and inside(path)):
                found.append(path)
    return found[: c["limits"]["documents"]]


def main(argv):
    parser = argparse.ArgumentParser(prog="gtt_notes.py")
    sub = parser.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add")
    for name in ("topic", "text", "file", "doc", "ref", "by", "via"):
        add.add_argument(f"--{name}")
    add.add_argument("--apply", action="store_true")
    link = sub.add_parser("link")
    for name in ("topic", "entry", "idea", "via"):
        link.add_argument(f"--{name}")
    link.add_argument("--apply", action="store_true")
    index = sub.add_parser("index"); index.add_argument("--apply", action="store_true")
    listing = sub.add_parser("list"); listing.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        return {"add": cmd_add, "link": cmd_link, "index": cmd_index, "list": cmd_list}[args.cmd](args, contract())
    except Refused as refusal:
        print(f"{PREFIX}: {refusal}", file=sys.stderr)
        return refusal.code


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.exit(main(sys.argv[1:]))
