#!/usr/bin/env python3
"""GTT - the specialists: reviewers that look at work from one angle and hand back a verdict.

  gtt_specialists.py list [--json]                       the roles, whether each is on, its level and what it may do, per ADE where it lands
  gtt_specialists.py show ROLE [--json]                  one role: its base text, the project's own layer and what is in force
  gtt_specialists.py context ROLE [REF] [--json]         what the role needs from GTT and nothing more, each piece with file:line
  gtt_specialists.py need ROLE REF [--json]              a pass per version: the verdict in force for what is there now, or "run"
  gtt_specialists.py record ROLE REF --verdict W --sha S [--findings N] [--report-file F] [--ade A] [--model M] [--source S]
  gtt_specialists.py verdicts [REF] [--json]             the verdicts, newest last, and whether the ledger is intact
  gtt_specialists.py gate REF [--json]                   what closing a Story still lacks (the profile decides what is asked)
  gtt_specialists.py build [--apply]                     write the file each ADE reads, from the base plus the project's layer
  gtt_specialists.py check                               the generated files say what the sources say (part of gtt-validate.sh)
  gtt_specialists.py propose ROLE --file F               stage a draft of the project's layer (nothing in the repo changes)
  gtt_specialists.py apply ROLE [--dry-sha S] [--confirmed-by-human] [--confirmed]   the person's act: draft -> the layer, then build
  gtt_specialists.py override STORY --reason R --confirmed-by-human [--confirmed]   the person closes a Story without the verdicts

Three layers, and only one of them is the project's: the base (`.gtt/specialists/<id>.<lang>.md`, `.gtt/contract/specialists.json`, replaced by
`gtt update`), the project's layer (`gtt-domain/specialists/<id>.md` + `settings.json`, versioned by the project, never touched by an update) and
the generated files (`.claude/agents/gtt-<id>.md` and the other ADEs', never hand-edited). The project's layer can add rules, narrow what a role
may do, change its level or turn it off. It can never widen what a role may do beyond the contract's ceiling (`capabilities_max`): an agent that
could rewrite its own reviewer would make the review mean nothing.

A verdict is an assertion: it never ratifies anything. It is stored one per line in gtt-domain/verdicts.jsonl, each line chained to the one before
(a broken chain is a finding), with the report in gtt-domain/verdicts/<REF>/<role>.md. A verdict is for the work as it was when it was
reviewed (`sha`); the same sha is not reviewed again.
"""
import argparse
import datetime
import difflib
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True

CONTRACT = ".gtt/contract/specialists.json"
DEFS = ".gtt/specialists"
LAYER = "gtt-domain/specialists"
SETTINGS = LAYER + "/settings.json"
DRAFTS = ".gtt/local/specialist-drafts"
LEDGER = "gtt-domain/verdicts.jsonl"
REPORTS = "gtt-domain/verdicts"
STACK = "gtt-domain/context/stack.md"
LAYER_MAX = 4000
CTX_PIECE = 1500
MARK = "gtt:generated"
CANON = "> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md"
LANGS = ("es", "en")
# What a verdict's `sha` leaves out: GTT's own bookkeeping, which changes when a verdict is recorded or a Story is closed.
SUBJECT_SKIP = ("gtt-domain/", ".gtt/", ".claude/agents/", ".kiro/agents/", ".codex/agents/", ".cursor/agents/", ".github/agents/", ".agents/agents/")
_cache = {}


# ---------------------------------------------------------------------------------------------------------------- small helpers

def read(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read().replace("\r\n", "\n")
    except OSError:
        return None


def read_json(path):
    text = read(path)
    try:
        return json.loads(text) if text is not None else None
    except ValueError:
        return None


def write_atomic(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    os.replace(temp, path)


def sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def today():
    return datetime.date.today().isoformat()


def one_line(text):
    return " ".join(str(text).replace("\r", " ").replace("\n", " ").split())


def contract():
    if "c" not in _cache:
        _cache["c"] = read_json(CONTRACT) or {"roles": {}, "ades": {}, "levels": {}, "capabilities": {}, "gates": {}}
    return _cache["c"]


LANG_OVERRIDE = []       # a language being tried (what a file would say in the other one): the project's is untouched


def language():
    if LANG_OVERRIDE:
        return LANG_OVERRIDE[-1]
    value = (read_json(".gtt/methodology.json") or {}).get("language")
    return value if value in LANGS else "en"


def tr(pair, lang=None):
    if isinstance(pair, dict):
        return pair.get(lang or language()) or pair.get("en") or ""
    return str(pair)


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def git(*args):
    try:
        done = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 else None


def front(text):
    """(front matter dict, body) of a file that may start with a small `key: value` block."""
    found = re.match(r"^---\n(.*?)\n---\n?(.*)$", text or "", re.S)
    if not found:
        return {}, text or ""
    meta = {}
    for line in found.group(1).split("\n"):
        key, _, value = line.partition(":")
        value = value.strip()
        if key.strip() and value:
            if value[:1] in "\"'" and value[-1:] == value[:1] and len(value) > 1:
                try:
                    value = json.loads(value) if value[0] == '"' else value[1:-1]
                except ValueError:
                    value = value[1:-1]
            meta[key.strip()] = value
    return meta, found.group(2)


# ------------------------------------------------------------------------------------------------------ the layers and what is in force

def roles():
    return list(contract()["roles"])


def definition(role, lang=None):
    """(description, body) of the base text, in the project's language, else the other one."""
    for code in ([lang or language()] + [x for x in LANGS if x != (lang or language())]):
        text = read(f"{DEFS}/{role}.{code}.md")
        if text is not None:
            meta, body = front(text)
            body = "\n".join(l for l in body.splitlines() if not l.startswith("> **Canonical reference:**")).strip()
            return meta.get("description", ""), body
    return "", ""


def settings():
    data = read_json(SETTINGS)
    return data if isinstance(data, dict) else {}


LAYER_OVERRIDE = {}      # a draft being previewed: the layer as it would be, without writing it


def layer(role):
    """The project's own layer of a role: (meta, body, path) or ({}, "", None)."""
    path = f"{LAYER}/{role}.md"
    text = LAYER_OVERRIDE[role] if role in LAYER_OVERRIDE else read(path)
    if text is None:
        return {}, "", None
    meta, body = front(text)
    return meta, body.strip(), path


def profile():
    chosen = (read_json(".gtt/methodology.json") or {}).get("profile")
    known = (read_json(".gtt/contract/profiles.json") or {}).get("profiles") or {}
    return chosen if chosen in known else (read_json(".gtt/contract/profiles.json") or {}).get("default", "medium")


def effective(role):
    """What is in force for a role: the base, narrowed or switched by the project's layer, never widened past the ceiling."""
    spec = contract()["roles"][role]
    meta, body, path = layer(role)
    notes, ignored = [], []
    ceiling = spec["capabilities_max"]
    caps = [c for c in spec["capabilities"] if c in ceiling]
    if meta.get("capabilities"):
        asked = [c.strip() for c in meta["capabilities"].split(",") if c.strip()]
        for item in asked:
            if item not in contract()["capabilities"]:
                ignored.append(f"capabilities: `{item}` is not a capability")
            elif item not in caps:
                ignored.append(f"capabilities: `{item}` is beyond what {role} may ever do: ignored")
        narrowed = [c for c in caps if c in asked]
        if narrowed:
            caps = narrowed
    level = spec["level"]
    if meta.get("level"):
        if meta["level"] in contract()["levels"]:
            level = meta["level"]
        else:
            ignored.append(f"level: `{meta['level']}` is not a level")
    enabled = str(meta.get("enabled", "true")).lower() not in ("false", "no", "off", "0")
    if len(body) > LAYER_MAX:
        notes.append(f"the project's rules are {len(body)} characters: only the first {LAYER_MAX} reach the agent")
        body = body[:LAYER_MAX].rstrip()
    ade = meta.get("ade") or None
    return {"id": role, "label": tr(spec["label"]), "enabled": enabled, "level": level, "capabilities": caps, "ceiling": ceiling,
            "background": bool(spec.get("background")), "ade": ade, "project_body": body, "project_path": path, "ignored": ignored, "notes": notes,
            "locked": tr(spec["locked"]), "when": tr(spec["when"]), "phases": spec.get("phases", [])}


def participating():
    data = read_json(".gtt/ade.json") or {}
    return [a for a in (data.get("participating") or []) if a in contract()["ades"]]


def model_for(ade, level):
    """The model of a level in an ADE: the project's choice first, the contract's default after. Never a name in the code."""
    chosen = ((settings().get("models") or {}).get(ade) or {}).get(level)
    return chosen or (contract()["ades"][ade].get("models") or {}).get(level)


# ---------------------------------------------------------------------------------------------------------------------- the rigor zones

def zones_block():
    """(zones [(zone, glob, [roles])], commands [(what, command)], line of the block) from the `gtt-specialists` block of stack.md."""
    text = read(STACK) or ""
    found = re.search(r"```" + re.escape(contract().get("zones", {}).get("block", "gtt-specialists")) + r"\r?\n(.*?)```", text, re.S)
    if not found:
        return [], [], None
    line = text[:found.start()].count("\n") + 2
    zones, commands = [], []
    for raw in found.group(1).splitlines():
        parts = [p.strip() for p in raw.split("|")]
        if raw.strip().startswith("#") or len(parts) < 3 or "<" in raw:
            continue
        if parts[0] == "command":
            commands.append((parts[1], parts[2]))
        else:
            zones.append((parts[0], parts[1], [r.strip() for r in parts[2].split(",") if r.strip() in contract()["roles"]]))
    return zones, commands, line


def roles_for_files(files):
    """{role: [zone names]} that the files touch and that ask for that specialist."""
    out = {}
    zones, _, _ = zones_block()
    for zone, glob, who in zones:
        pattern = glob.replace("**", "*")
        if any(fnmatch.fnmatch(f, pattern) or fnmatch.fnmatch(f, glob) for f in files):
            for role in who:
                out.setdefault(role, []).append(zone)
    return out


# ------------------------------------------------------------------------------------------------------------- what a verdict is about

def backlog():
    try:
        import gtt_backlog as bl
        loaded = bl.load(bl.DEFAULT)
        return bl, loaded
    except (Exception, SystemExit):
        return None, None


def story_of(ref):
    bl, loaded = backlog()
    if not loaded:
        return None
    return next((s for s in loaded[0] if s["id"] == ref), None)


def work_files(skip=SUBJECT_SKIP):
    """The files that differ from the last commit (changed and new), without GTT's own bookkeeping."""
    names = set()
    changed = git("diff", "HEAD", "--name-only") if git("rev-parse", "--verify", "HEAD") is not None else git("diff", "--name-only")
    for name in (changed or "").splitlines():
        names.add(name)
    for name in (git("ls-files", "--others", "--exclude-standard") or "").splitlines():
        names.add(name)
    return sorted(n for n in names if n and not n.startswith(skip))


def work_sha():
    """The sha of the work as it is now: the diff of what is not committed, plus the content of the new files, minus GTT's bookkeeping."""
    if git("rev-parse", "--git-dir") is None:
        return None
    files = work_files()
    parts = []
    for name in files:
        tracked = git("ls-files", "--error-unmatch", name) is not None
        if tracked:
            diff = git("diff", "HEAD", "--no-color", "--no-ext-diff", "--", name) or git("diff", "--no-color", "--no-ext-diff", "--", name) or ""
            parts.append("D " + name + "\n" + "\n".join(l for l in diff.splitlines() if not l.startswith("index ")))
        else:
            parts.append("N " + name + "\n" + (read(name) or ""))
    return sha256("\n".join(parts)) if parts else sha256("clean")


def artifact_path(ref):
    if re.match(r"^EPIC-\d+$", ref):
        path = f"gtt-domain/context/design/{ref}.md"
        return path if os.path.isfile(path) else None
    if re.match(r"^PROP-\d+$", ref):
        for base in ("gtt-domain/proposals",):
            if os.path.isdir(base):
                for name in sorted(os.listdir(base)):
                    if name.startswith(ref) and name.endswith(".md"):
                        return f"{base}/{name}"
        return None
    if re.match(r"^ADR-\d+", ref):
        for name in sorted(os.listdir("gtt-domain/adr")) if os.path.isdir("gtt-domain/adr") else []:
            if name.startswith(ref):
                return f"gtt-domain/adr/{name}"
        return None
    if os.path.isfile(ref) and not ref.startswith(("/", "..")) and ".." not in ref.split("/"):
        return ref
    return None


def subject(ref):
    """What a verdict on REF is about: kind, a sha that changes when the work changes, and the files."""
    if re.match(r"^STORY-\d+$", ref):
        story = story_of(ref)
        return {"kind": "story", "ref": ref, "exists": story is not None, "sha": work_sha(), "files": work_files()}
    path = artifact_path(ref)
    if path:
        return {"kind": "artifact", "ref": ref, "exists": True, "sha": sha256(read(path) or ""), "files": [path], "path": path}
    return {"kind": "unknown", "ref": ref, "exists": False, "sha": None, "files": []}


# ---------------------------------------------------------------------------------------------------------------------- the verdict ledger

def chain_hash(prev, entry):
    body = {k: v for k, v in entry.items() if k != "h"}
    return sha256(prev + json.dumps(body, sort_keys=True, ensure_ascii=False))[:20]


def ledger():
    """(entries, first broken line or None). A line whose chain does not hold, and every one after it, is not trusted."""
    entries, broken, prev = [], None, ""
    text = read(LEDGER) or ""
    for number, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        try:
            entry = json.loads(raw)
        except ValueError:
            broken = broken or number
            continue
        if entry.get("prev") != prev or entry.get("h") != chain_hash(prev, entry):
            broken = broken or number
        entry["_line"] = number
        entries.append(entry)
        prev = entry.get("h", "")
    return entries, broken


def level_of(role, word):
    """ok / notes / high of a word, in either language, case and accents aside; None if it is not that role's."""
    if role == "override":
        return "ok"
    spec = contract()["roles"].get(role)
    if not spec:
        return None
    wanted = _fold(word)
    for code in LANGS:
        for lvl, label in spec["words"][code].items():
            if _fold(label) == wanted:
                return lvl
    return None


def _fold(text):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", one_line(text).upper()) if unicodedata.category(c) != "Mn")


def verdicts_of(ref=None, role=None):
    entries, _ = ledger()
    return [e for e in entries if (ref is None or e.get("ref") == ref) and (role is None or e.get("role") == role)]


def current(role, ref, sha):
    """The verdict in force for REF as it is now: the last one of the role for this sha, or None."""
    mine = [e for e in verdicts_of(ref, role) if e.get("sha") == sha]
    return mine[-1] if mine else None


def row(e):
    return {k: v for k, v in e.items() if k not in ("_line", "prev", "h")}


def append(entry):
    entries, broken = ledger()
    if broken:
        raise SystemExit(f"gtt-specialists: the ledger {LEDGER} is not intact (line {broken}): it was edited. Restore it from Git before recording anything.")
    prev = entries[-1]["h"] if entries else ""
    entry = dict(entry, prev=prev)
    entry["h"] = chain_hash(prev, entry)
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    return entry


def adopted():
    return settings().get("adopted")


# ------------------------------------------------------------------------------------------------------------------------- the gate

def required_roles(ref, files):
    """{role: why} that closing REF asks for: the closer always, the zone's specialists when the work touches their zone."""
    closer = contract()["gates"].get("closer", "inspector")
    need = {closer: "every Story is looked at by a reviewer who did not build it"}
    for role, zones in roles_for_files(files).items():
        need.setdefault(role, "it touches " + ", ".join(sorted(set(zones))))
    return {r: why for r, why in need.items() if r in contract()["roles"] and effective(r)["enabled"]}


def overridden(ref):
    return next((e for e in reversed(verdicts_of(ref, "override"))), None)


def gate(ref):
    """What closing a Story lacks, as lines; [] when nothing is lacking or the specialists are not adopted here."""
    if not adopted():
        return []
    if overridden(ref):
        return []
    subj = subject(ref)
    if not subj["exists"] or subj["sha"] is None:
        return []
    lacks = []
    for role, why in required_roles(ref, subj["files"]).items():
        v = current(role, ref, subj["sha"])
        label = effective(role)["label"]
        if v is None:
            lacks.append(f"{label} has not reviewed {ref} as it is now ({why}): ask for it with `bash .gtt/scripts/gtt-specialists.sh need {role} {ref}`")
        elif v.get("level") == "high":
            lacks.append(f"{label} said \"{v.get('word')}\" about {ref}: fix what it found, or the person decides")
    return lacks


def gate_mode():
    return contract()["gates"]["profiles"].get(profile(), "refuse")


# ----------------------------------------------------------------------------------------------------------------------------- context

def piece(title, source, text, empty="empty: GTT has nothing here"):
    text = (text or "").strip()
    if not text:
        return {"title": title, "source": source, "empty": True, "text": empty}
    if len(text) > CTX_PIECE:
        text = text[:CTX_PIECE].rstrip() + f"\n… (continues in {source})"
    return {"title": title, "source": source, "empty": False, "text": text}


def file_piece(title, path):
    text = read(path)
    if text is None:
        return piece(title, path, "", "empty: the file does not exist")
    body = "\n".join(l for l in text.splitlines() if not l.startswith("> **Canonical") and not l.startswith("<!--")).strip()
    first = next((i for i, l in enumerate(text.splitlines(), 1) if l.strip() and not l.startswith(("#", ">"))), 1)
    return piece(title, f"{path}:{first}", body)


def section_piece(title, path, heading):
    text = read(path) or ""
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if re.match(r"^##\s+" + heading, l)), None)
    if start is None:
        return piece(title, path, "", "empty: no such section")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return piece(title, f"{path}:{start + 1}", "\n".join(lines[start:end]))


def findings_for(ref):
    try:
        import gtt_findings as gf
        found, _ = gf.collect()
    except (Exception, SystemExit):
        return []
    return [f for f in found if f["ref"] == ref or (f.get("epic") and f["epic"] == ref)]


def story_pieces(ref):
    out = []
    bl, loaded = backlog()
    story = story_of(ref)
    if story and bl:
        out.append(piece(f"{ref} (the Story)", f"{bl.DEFAULT}:{story['line']}", bl.block_text(bl.DEFAULT, ref) or ""))
        design = f"gtt-domain/context/design/{story['epic']}.md"
        if os.path.isfile(design):
            anchors = story["fields"].get("Implements", "")
            out.append(piece(f"{story['epic']} design (the Story implements: {anchors or 'not said'})", design, read(design)))
        else:
            out.append(piece(f"{story['epic']} design", design, "", "empty: the Epic has no design"))
    else:
        out.append(piece(ref, "gtt-domain/backlog.md", "", "empty: no such Story"))
    return out


def context_for(role, ref=None):
    """What the role needs from GTT, and nothing more. A piece GTT has nothing for says so: `empty`."""
    spec = contract()["roles"][role]
    pieces, kind = [], None
    subj = subject(ref) if ref else None
    if subj:
        kind = subj["kind"]
    zones, commands, line = zones_block()
    wants = {
        "designer": ["findings", "asks", "next", "vision", "constraints", "glossary"],
        "challenger": ["artifact", "vision", "principles", "constraints", "adrs"],
        "arch-reviewer": ["architecture", "stack", "adrs", "story", "artifact", "diff", "findings", "workflow"],
        "tester": ["story", "commands", "zones", "workflow"],
        "inspector": ["story", "diff", "findings", "workflow", "zones", "commands", "verdicts"],
        "security": ["constraints", "stack", "zones", "diff", "story", "artifact", "findings"],
    }[role]
    for want in wants:
        if want == "vision":
            pieces.append(file_piece("Vision and non-goals", "gtt-domain/context/solution-vision.md"))
        elif want == "principles":
            pieces.append(file_piece("Principles", "gtt-domain/context/principles.md"))
        elif want == "constraints":
            pieces.append(file_piece("Hard constraints", "gtt-domain/context/constraints.md"))
        elif want == "glossary":
            pieces.append(file_piece("Glossary", "gtt-domain/context/glossary.md"))
        elif want == "architecture":
            pieces.append(file_piece("Architecture", "gtt-domain/context/architecture.md"))
        elif want == "stack":
            pieces.append(section_piece("Stack at a glance", STACK, r"1\."))
            pieces.append(section_piece("Dependency rules", STACK, r"5\."))
            pieces.append(section_piece("Gap register", STACK, r"8\."))
        elif want == "workflow":
            pieces.append(file_piece("How the project works (workflow)", "gtt-domain/workflow.md"))
        elif want == "adrs":
            names = sorted(n for n in os.listdir("gtt-domain/adr") if n.endswith(".md")) if os.path.isdir("gtt-domain/adr") else []
            pieces.append(piece("ADRs", "gtt-domain/adr/", "\n".join(names)))
        elif want == "story" and ref and kind == "story":
            pieces.extend(story_pieces(ref))
        elif want == "artifact" and ref and kind == "artifact":
            pieces.append(piece(f"{ref} (what is reviewed)", subj["path"], read(subj["path"])))
        elif want == "diff" and ref and kind == "story":
            stat = git("diff", "HEAD", "--stat") or ""
            names = "\n".join(subj["files"])
            pieces.append(piece("The change (files; run `git diff HEAD` for the text)", "git diff HEAD", (stat.strip() + "\n\nnew or changed:\n" + names).strip(),
                                "empty: nothing differs from the last commit"))
        elif want == "findings" and ref:
            got = findings_for(ref)
            pieces.append(piece(f"What GTT already found about {ref} (cite, do not redo)", "gtt findings",
                                "\n".join(f"- {f['code']} {f['level']}: {f['text']} ({f['where']})" for f in got), "empty: GTT found nothing"))
        elif want == "asks":
            try:
                import gtt_pending as gp
                asks = [e for e in gp.events(gp.contract()) if e["kind"] == "ASK" and not e["attended"] and not e["answered"]]
                pieces.append(piece("Open questions for the person", "gtt-domain/pending/", "\n".join(f"- {a['ref']}: {a['title']}" for a in asks), "empty: none open"))
            except (Exception, SystemExit):
                pieces.append(piece("Open questions for the person", "gtt-domain/pending/", "", "empty: unreadable"))
        elif want == "next":
            bl, loaded = backlog()
            lines = []
            if bl and loaded:
                ahead = bl.next_refs(5)
                by_id = {s["id"]: s for s in loaded[0]}
                sequence = [s["id"] for s in loaded[0] if bl.normal(s["status"]) == "In Progress"] + bl.ready_planned(loaded)
                for s in (by_id[i] for i in dict.fromkeys(sequence) if i in ahead and i in by_id):
                    if bl.normal(s["status"]) in ("Planned", "In Progress"):
                        lines.append(f"{s['id']} [{s['status']}] {s['title']} — {bl.DEFAULT}:{s['line']} (Done when: {s['fields'].get('Done when', '-')[:160]})")
            pieces.append(piece("The next Stories, in plan order", "gtt-domain/backlog.md", "\n".join(lines), "empty: nothing planned"))
        elif want == "zones":
            pieces.append(piece("Rigor zones", f"{STACK}:{line}" if line else STACK, "\n".join(f"{z} | {g} | {', '.join(w)}" for z, g, w in zones),
                                "empty: no rigor zones declared (the block `gtt-specialists` in stack.md)"))
        elif want == "commands":
            pieces.append(piece("Commands (tests, lint)", f"{STACK}:{line}" if line else STACK, "\n".join(f"{w}: {c}" for w, c in commands),
                                "empty: no commands declared; look in the project's build files"))
        elif want == "verdicts" and ref:
            mine = verdicts_of(ref)
            pieces.append(piece(f"Verdicts already given about {ref}", LEDGER, "\n".join(f"- {e['role']}: {e.get('word')} ({e.get('level')}) {e.get('t')}" for e in mine), "empty: none"))
    eff = effective(role)
    layer_note = eff["project_body"]
    cur = current(role, ref, subj["sha"]) if subj and subj.get("sha") else None
    return {"role": role, "label": eff["label"], "ref": ref, "subject": ({k: v for k, v in subj.items() if k != "files"} if subj else None),
            "level": eff["level"], "capabilities": eff["capabilities"], "enabled": eff["enabled"], "project_rules": layer_note,
            "current": row(cur) if cur else None, "pieces": pieces}


def render_context(ctx):
    lines = [f"# Context for {ctx['label']}" + (f" on {ctx['ref']}" if ctx["ref"] else "")]
    subj = ctx["subject"]
    if subj:
        lines.append(f"- subject: {subj['kind']} {subj['ref']}" + (f", sha {subj['sha'][:12]}" if subj.get("sha") else ", no sha (no Git here)") + ("" if subj["exists"] else ", NOT FOUND"))
    if ctx["current"]:
        c = ctx["current"]
        lines.append(f"- a verdict is already in force for this exact version: {c['word']} ({c['level']}), {c['t']}. Do not run again: hand that one back.")
    lines.append(f"- level: {ctx['level']}; may: {', '.join(ctx['capabilities'])}")
    for p in ctx["pieces"]:
        lines += ["", f"## {p['title']}  [{p['source']}]", ("(" + p["text"] + ")") if p["empty"] else p["text"]]
    if ctx["project_rules"]:
        lines += ["", "## This project's rules for you", ctx["project_rules"]]
    return "\n".join(lines)


# ------------------------------------------------------------------------------------------------------------------- generating the files

def role_text(role, ade, lang):
    """The body every ADE gets for a role: the base text, the project's rules, the limits that cannot be changed and how to start and hand back."""
    spec = contract()["roles"][role]
    eff = effective(role)
    _, body = definition(role, lang)
    words = spec["words"][lang]
    scale = " / ".join(f"{words[k]}" for k in ("ok", "notes", "high") if words.get(k))
    es = lang == "es"
    parts = [body, ""]
    if eff["project_body"]:
        parts += ["## " + ("Reglas de este proyecto" if es else "This project's rules"), "", eff["project_body"], ""]
    parts += ["## " + ("Límites que ninguna regla del proyecto cambia" if es else "Limits no project rule changes"), "", f"- {eff['locked']}"]
    adespec = contract()["ades"][ade]
    if adespec["restricts_tools"] is not True:
        parts.append("- " + (f"En {adespec['name']} este límite es una instrucción: el ADE no restringe las herramientas de un agente. Si cambias archivos, tu veredicto no vale."
                             if es else f"In {adespec['name']} this limit is an instruction: the ADE does not restrict an agent's tools. If you change files, your verdict does not count."))
    parts.append("")
    can_run = "run" in eff["capabilities"]
    parts += ["## " + ("Cómo empezar" if es else "How to start"), ""]
    if can_run:
        parts.append((f"Empieza por `bash .gtt/scripts/gtt-specialists.sh context {role} <REF>`: es todo lo que GTT sabe para tu trabajo, cada dato con su `archivo:línea`. "
                      "Lo que dice «empty» no existe: no lo inventes.") if es else
                     (f"Start with `bash .gtt/scripts/gtt-specialists.sh context {role} <REF>`: it is everything GTT knows for your work, each piece with its `file:line`. "
                      "What says «empty» does not exist: do not invent it."))
    else:
        parts.append("Quien te llama te pasa tu contexto en el mensaje (la salida de `gtt-specialists.sh context`). Si falta, dilo en la primera línea y trabaja con lo que puedas leer."
                     if es else "Whoever calls you passes your context in the message (the output of `gtt-specialists.sh context`). If it is missing, say so on the first line and work with what you can read.")
    parts += ["", "## " + ("Cómo entregas" if es else "How you hand back"), "",
              ("Tu informe termina con tres líneas exactas, para que se registre tu veredicto:" if es else "Your report ends with three exact lines so your verdict is recorded:"),
              "", "```", f"VERDICT: <{scale}>", "FINDINGS: <n>", "SHA: <" + ("el sha del contexto" if es else "the sha of the context") + ">", "```", "",
              ("Un veredicto es una afirmación tuya: no aprueba ni ratifica nada. La persona decide." if es else "A verdict is your assertion: it approves and ratifies nothing. The person decides."), ""]
    return "\n".join(parts)


def marker(role, ade, lang):
    eff = effective(role)
    source = sha256(json.dumps([definition(role, lang), eff["project_body"], eff["level"], eff["capabilities"], model_for(ade, eff["level"])], ensure_ascii=False, sort_keys=True))[:12]
    return source


def tools_for(ade, caps):
    out = []
    for cap in caps:
        for tool in contract()["ades"][ade]["tools"].get(cap, []):
            if tool not in out:
                out.append(tool)
    return out


def generate(role, ade, lang):
    """(path, text) of the file `ade` reads for `role`."""
    spec = contract()["ades"][ade]
    eff = effective(role)
    description, _ = definition(role, lang)
    name = f"gtt-{role}"
    path = f"{spec['dir']}/{spec['file'].format(id=role)}"
    body = role_text(role, ade, lang)
    model = model_for(ade, eff["level"])
    tools = tools_for(ade, eff["capabilities"])
    mark = f"{MARK} role={role} ade={ade} from={marker(role, ade, lang)}: edit gtt-domain/specialists/{role}.md or use Sonar; gtt-specialists.sh build rewrites this file"
    q = json.dumps
    if ade == "claude":
        head = ["---", f"name: {name}", f"description: {q(description, ensure_ascii=False)}", "tools: " + ", ".join(tools)]
        if model:
            head.append(f"model: {model}")
        head.append("---")
        return path, "\n".join(head) + f"\n\n{CANON}\n<!-- {mark} -->\n\n" + body
    if ade == "copilot":
        head = ["---", f"name: {name}", f"description: {q(description, ensure_ascii=False)}", "tools: " + q(tools)]
        if model:
            head.append(f"model: {q(model)}")
        head.append("---")
        return path, "\n".join(head) + f"\n\n{CANON}\n<!-- {mark} -->\n\n" + body
    if ade == "kiro":
        head = ["---", f"name: {name}", f"description: {q(description, ensure_ascii=False)}", "tools: " + q(tools)]
        if model:
            head.append(f"model: {q(model)}")
        head.append("---")
        return path, "\n".join(head) + f"\n\n{CANON}\n<!-- {mark} -->\n\n" + body
    if ade == "codex":
        instructions = body.replace("'''", "'' '")
        lines = [f"# {mark}", f"name = {q(name)}", f"description = {q(description, ensure_ascii=False)}"]
        if model:
            lines.append(f"model = {q(model)}")
        lines += ["developer_instructions = '''", instructions.rstrip(), "'''", ""]
        return path, "\n".join(lines)
    if ade == "cursor":
        readonly = "write-tests" not in eff["capabilities"]
        head = ["---", f"name: {name}", f"description: {q(description, ensure_ascii=False)}", f"model: {model or 'inherit'}", f"readonly: {'true' if readonly else 'false'}", "---"]
        return path, "\n".join(head) + f"\n\n{CANON}\n<!-- {mark} -->\n\n" + body
    if ade == "antigravity":
        head = ["---", f"name: {name}", f"description: {q(description, ensure_ascii=False)}", "tools: " + q(tools), f"model: {model or 'inherit'}", "---"]
        return path, "\n".join(head) + f"\n\n{CANON}\n<!-- {mark} -->\n\n" + body
    if ade == "openhands":
        note = ("Se instala como una habilidad y corre en la misma sesión, sin aislamiento: OpenHands no tiene aquí agentes propios verificados." if lang == "es"
                else "Installed as a skill; it runs in the same session, without isolation: OpenHands has no verified agents of its own here.")
        head = ["---", f"name: {name}", f"description: {q(description, ensure_ascii=False)}", "---"]
        return path, "\n".join(head) + f"\n\n{CANON}\n<!-- {mark} -->\n\n> {note}\n\n" + body
    raise SystemExit(f"gtt-specialists: no generator for {ade}")


def wanted_files():
    """{path: text} of every file the participating ADEs should have."""
    lang, out = language(), {}
    for ade in participating():
        for role in roles():
            if effective(role)["enabled"]:
                path, text = generate(role, ade, lang)
                out[path] = text
    return out


def other_language_texts():
    """What the generated files would say in the other language: a file that matches one of them was only built before the language was chosen."""
    if "other" not in _cache:
        lang, texts = language(), set()
        for code in LANGS:
            if code == lang:
                continue
            LANG_OVERRIDE.append(code)
            try:
                for ade in participating():
                    for role in roles():
                        if effective(role)["enabled"]:
                            texts.add(generate(role, ade, code)[1])
            finally:
                LANG_OVERRIDE.pop()
        _cache["other"] = texts
    return _cache["other"]


def every_possible_path():
    return {f"{contract()['ades'][a]['dir']}/{contract()['ades'][a]['file'].format(id=r)}" for a in contract()["ades"] for r in roles()}


def cmd_build(args):
    want = wanted_files()
    changes, removals, conflicts = [], [], []
    for path, text in sorted(want.items()):
        have = read(path)
        if have is not None and MARK not in have:
            conflicts.append(path)                                   # the project's own file: never overwritten, never merged
        elif have != text:
            changes.append(path)
    for path in sorted(every_possible_path() - set(want)):
        text = read(path)
        if text is not None and MARK in text:
            removals.append(path)                                    # a role turned off, or an ADE no longer taking part: only files GTT wrote
    for path in changes:
        print(f"  {'WRITE' if args.apply else 'WOULD WRITE'}  {path}")
        if args.apply:
            write_atomic(path, want[path])
    for path in removals:
        print(f"  {'REMOVE' if args.apply else 'WOULD REMOVE'}  {path}")
        if args.apply:
            os.remove(path)
    for path in conflicts:
        print(f"  CONFLICT  {path} exists and GTT did not write it: rename it or the specialist keeps no file for that ADE")
    if args.apply and not adopted():
        data = settings()
        data["adopted"] = today()
        write_atomic(SETTINGS, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
        print(f"  WRITE  {SETTINGS} (adopted {data['adopted']})")
    print(f"gtt-specialists: {len(changes)} file(s) " + ("written" if args.apply else "out of date (dry run - re-run with --apply)") + f", {len(removals)} removed; "
          f"{len(participating())} ADE(s), {sum(1 for r in roles() if effective(r)['enabled'])} role(s) on.")
    return 1 if conflicts else 0


NOTES = []              # what check says without failing: a generated file that only needs to be rebuilt


def check_problems():
    problems = []
    for role in roles():
        for code in LANGS:
            if not definition(role, code)[1]:
                problems.append(f"{DEFS}/{role}.{code}.md is missing or empty")
    if not participating() and not read_json(".gtt/ade.json"):
        return problems
    if not adopted():
        return problems         # not built yet (an update brought the files, the ADE install/update writes the agents): nothing to compare, nothing failing
    for path, text in sorted(wanted_files().items()):
        have = read(path)
        if have is None:
            problems.append(f"{path} is missing (run: bash .gtt/scripts/gtt-specialists.sh build --apply)")
        elif MARK not in have:
            problems.append(f"{path} exists and GTT did not write it: the specialist has no file for that ADE")
        elif have != text and have not in other_language_texts():
            problems.append(f"{path} differs from its sources (run: bash .gtt/scripts/gtt-specialists.sh build --apply)")
        elif have != text:
            NOTES.append(f"{path} is not what its sources say now (the language or the project's text changed): `bash .gtt/scripts/gtt-specialists.sh build --apply` rewrites it")
    entries, broken = ledger()
    if broken:
        problems.append(f"{LEDGER}: the chain breaks at line {broken}: the ledger was edited by hand")
    for role in roles():
        for line in effective(role)["ignored"]:
            problems.append(f"{LAYER}/{role}.md: {line}")
    return problems


def cmd_check(args):
    problems = check_problems()
    for p in problems:
        print(f"FAIL  {p}", file=sys.stderr)
    for n in NOTES:
        print(f"NOTE  {n}", file=sys.stderr)
    if not problems:
        print(f"gtt-specialists: OK - {len(roles())} roles, {len(participating())} ADE(s)." +
              ("" if adopted() or not participating() else " Not built yet: `bash .gtt/scripts/gtt-specialists.sh build --apply` writes them into your ADEs."))
    return 1 if problems else 0


# ----------------------------------------------------------------------------------------------------------------------------- commands

def where_lands(role):
    out = []
    for ade in participating():
        spec = contract()["ades"][ade]
        out.append({"ade": ade, "name": spec["name"], "path": f"{spec['dir']}/{spec['file'].format(id=role)}", "native": spec["native"],
                    "restricts_tools": spec["restricts_tools"], "same_session": not spec["native"]})
    return out


def summary(role):
    eff = effective(role)
    last = (verdicts_of(role=role) or [None])[-1]
    return {"id": role, "label": eff["label"], "enabled": eff["enabled"], "level": eff["level"], "capabilities": eff["capabilities"], "ceiling": eff["ceiling"],
            "when": eff["when"], "locked": eff["locked"], "phases": eff["phases"], "project_rules": bool(eff["project_body"]), "ignored": eff["ignored"], "notes": eff["notes"],
            "lands": where_lands(role), "last_verdict": row(last) if last else None,
            "subject": contract()["roles"][role].get("subject"), "verdict_words": contract()["roles"][role].get("words") or {}}


def cmd_list(args):
    rows = [summary(r) for r in roles()]
    if args.json:
        emit({"schema": 1, "adopted": adopted(), "profile": profile(), "gate": gate_mode(), "ades": participating(), "roles": rows})
        return 0
    print(f"Specialists (profile {profile()}: closing a Story {gate_mode()}s) - " + ("adopted " + adopted() if adopted() else "not built yet: gtt-specialists.sh build --apply"))
    for r in rows:
        print(f"  {r['id']:14} {'on ' if r['enabled'] else 'OFF'} {r['level']:9} may: {', '.join(r['capabilities'])}")
    return 0


def cmd_show(args):
    if args.role not in contract()["roles"]:
        print(f"gtt-specialists: `{args.role}` is not a specialist ({', '.join(roles())})", file=sys.stderr)
        return 1
    eff = effective(args.role)
    out = {"role": summary(args.role), "base": {lang: dict(zip(("description", "body"), definition(args.role, lang))) for lang in LANGS},
           "project": {"path": eff["project_path"], "body": eff["project_body"], "raw": read(f"{LAYER}/{args.role}.md") or ""},
           "draft": read(f"{DRAFTS}/{args.role}.md"), "files": {ade["ade"]: ade["path"] for ade in where_lands(args.role)}}
    if args.json:
        emit(out)
    else:
        print(f"{eff['label']} ({args.role}) - level {eff['level']}, may: {', '.join(eff['capabilities'])}\n\n{definition(args.role)[1]}")
        if eff["project_body"]:
            print("\n--- this project's rules ---\n" + eff["project_body"])
    return 0


def cmd_context(args):
    if args.role not in contract()["roles"]:
        print(f"gtt-specialists: `{args.role}` is not a specialist ({', '.join(roles())})", file=sys.stderr)
        return 1
    ctx = context_for(args.role, args.ref)
    if args.json:
        emit(ctx)
    else:
        print(render_context(ctx))
    return 0


def cmd_need(args):
    """A pass per version: the verdict in force, or `run`; after two stops in a row, the person."""
    subj = subject(args.ref)
    if not subj["exists"] or subj["sha"] is None:
        out = {"action": "unknown", "why": f"{args.ref} is not something to review here, or there is no Git to tell what changed"}
    else:
        mine = verdicts_of(args.ref, args.role)
        v = current(args.role, args.ref, subj["sha"])
        last_two = [e for e in mine[-2:]]
        if len(last_two) == 2 and all(e.get("level") == "high" for e in last_two) and (not v or v.get("level") == "high"):
            out = {"action": "ask-the-person", "why": "two stops in a row on this work: it is the person's to decide, not a third round", "verdict": row(mine[-1])}
        elif v:
            out = {"action": "current", "why": "the work has not changed since this verdict", "verdict": row(v)}
        else:
            out = {"action": "run", "why": "no verdict for the work as it is now", "sha": subj["sha"]}
    if args.json:
        emit(out)
    else:
        print(f"{out['action']}: {out['why']}" + (f" - {out['verdict']['word']} ({out['verdict']['t']})" if out.get("verdict") else ""))
    return 0


def parse_report_tail(text):
    """The three exact lines a specialist ends with: (word, findings, sha)."""
    word = findings = sha = None
    for line in (text or "").splitlines():
        found = re.match(r"^\s*VERDICT:\s*(.+?)\s*$", line)
        if found:
            word = found.group(1).strip("<>` ")
        found = re.match(r"^\s*FINDINGS:\s*(\d+)", line)
        if found:
            findings = int(found.group(1))
        found = re.match(r"^\s*SHA:\s*([0-9a-f]{8,64})", line)
        if found:
            sha = found.group(1)
    return word, findings, sha


def journal(op, ref, via, ade, actor="agent"):
    """One line in the activity journal: who came by which door and did what, never its content."""
    try:
        import gtt_activity
        gtt_activity.write({"t": gtt_activity.stamp(), "actor": actor, "source": via or "cli", "via": via or "cli", "ade": ade or None, "op": op, "ref": ref,
                            "tool": None, "path": None, "stories": gtt_activity.in_progress()})
    except (Exception, SystemExit):
        pass


def cmd_record(args):
    if args.role not in contract()["roles"]:
        print(f"gtt-specialists: `{args.role}` is not a specialist ({', '.join(roles())})", file=sys.stderr)
        return 1
    if args.report_file and (os.path.isabs(args.report_file) or ".." in args.report_file.replace("\\", "/").split("/")):
        print("gtt-specialists: the report file is a path inside the project", file=sys.stderr)
        return 1
    report = read(args.report_file) if args.report_file else None
    word, findings, sha = args.verdict, args.findings, args.sha
    if report and not (word and sha):
        w, f, s = parse_report_tail(report)
        word, findings, sha = word or w, findings if findings is not None else f, sha or s
    level = level_of(args.role, word or "")
    if level is None:
        words = contract()["roles"][args.role]["words"]
        print(f"gtt-specialists: `{word}` is not a verdict of {args.role} ({' / '.join(words[language()].values())})", file=sys.stderr)
        return 1
    subj = subject(args.ref)
    if not subj["exists"]:
        print(f"gtt-specialists: {args.ref} is not something GTT can show a verdict on", file=sys.stderr)
        return 1
    if subj["sha"] is None:
        print("gtt-specialists: there is no Git here, so there is no telling what the verdict is about", file=sys.stderr)
        return 1
    if not sha or not subj["sha"].startswith(sha):
        print(f"gtt-specialists: STALE - the work changed since it was reviewed (it is {subj['sha'][:12]} now, the review said {sha[:12] if sha else 'nothing'}): review it again", file=sys.stderr)
        return 3
    entry = {"t": stamp(), "role": args.role, "ref": args.ref, "sha": subj["sha"], "word": word.upper(), "level": level, "findings": findings or 0,
             "ade": args.ade or None, "model": args.model or None, "via": args.via or "cli", "source": args.source or "relayed"}
    prior = [e for e in verdicts_of(args.ref, args.role)]
    if not args.apply:
        print(f"gtt-specialists: dry run - would record {args.role} {word.upper()} ({level}) on {args.ref}. Re-run with --apply.")
        return 0
    entry = append(entry)
    journal("verdict.record", args.ref, args.via, args.ade)
    if report:
        write_atomic(f"{REPORTS}/{args.ref}/{args.role}.md", report.strip() + "\n")
    print(f"gtt-specialists: recorded {args.role} {word.upper()} ({level}) on {args.ref}")
    if level == "high" and prior and prior[-1].get("level") == "high":
        asked = escalate(args.role, args.ref)
        print("gtt-specialists: two stops in a row: " + (asked or "the person decides now; no third round"))
    return 0


def escalate(role, ref):
    """Two stops in a row on a Story: one question for the person instead of a third round. Returns what was said, or None."""
    if not ref.startswith("STORY-"):
        return None
    label = effective(role)["label"]
    argv = ["bash", ".gtt/scripts/gtt-pending.sh", "ask", "--type", "product", "--header", f"{ref} stopped twice"[:24],
            "--question", f"{label} stopped {ref} twice. Do you want to decide, instead of a third round?",
            "--why", f"Two reviews in a row of {ref} ended in a stop; a third automatic round would not settle it.",
            "--context", f"{label} reviewed {ref} twice and each time said stop. The reports are in {REPORTS}/{ref}/{role}.md. "
                         "Only you can decide whether the work goes on as it is, changes, or the criterion is wrong.",
            "--option", "Fix and review again | the agent fixes what the report says and asks again",
            "--option", "Close it anyway | you close it with your reason (gtt-specialists.sh override)",
            "--recommended", "1", "--blocks", ref, "--apply"]
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip().splitlines()[-1] if done.returncode == 0 and done.stdout.strip() else None


def next_hint(story_id, planned):
    """One line for the next action when a Story is about to start: the tester first, and the designer ahead of the next ones. Empty when the project has
    no specialists, at the light profile, or when the work was already looked at. An offer, never an obstacle: nothing waits for it."""
    if not adopted() or gate_mode() == "notice":
        return ""
    lines = []
    if current_for("tester", story_id) is None and any(a for a in participating()):
        lines.append(tr({"es": f"Si quieres pruebas antes del código: el probador (`bash .gtt/scripts/gtt-specialists.sh context tester {story_id}`).",
                         "en": f"If you want tests before the code: the tester (`bash .gtt/scripts/gtt-specialists.sh context tester {story_id}`)."}))
    ahead = [r for r in planned[:5] if current_for("designer", r) is None]
    if len(planned) >= 3 and len(ahead) >= 3:
        lines.append(tr({"es": "Si quieres revisar las próximas historias antes de programarlas: el diseñador (`gtt-specialists.sh context designer`).",
                         "en": "If you want the next Stories reviewed before they are built: the designer (`gtt-specialists.sh context designer`)."}))
    return " ".join(lines)


def current_for(role, ref):
    """The verdict in force of ROLE on REF for the work as it is now, or None."""
    try:
        return current(role, ref, (subject(ref) or {}).get("sha"))
    except (Exception, SystemExit):
        return None


def standing_lines(refs=None):
    """What the reviewers said about what the person is about to ratify, to print above a dry run. It never stops anything: the person decides.
    REFS None means every Epic, proposal and ADR with a verdict (a freeze). Empty when the project has no specialists or nobody looked."""
    if not adopted():
        return []
    entries, broken = ledger()
    newest = {}
    for e in entries:
        if e.get("role") == "override" or e["ref"].startswith("STORY-"):
            continue
        if refs is not None and e["ref"] not in refs:
            continue
        newest[(e["ref"], e["role"])] = e
    out = []
    for (ref, role), e in sorted(newest.items()):
        now = (subject(ref) or {}).get("sha")
        state = tr({"es": "vigente", "en": "in force"}) if now == e.get("sha") else tr({"es": "de una versión anterior", "en": "of an earlier version"})
        out.append(f"  {effective(role)['label']} · {ref} · {e['word']} ({e['level']}) · {e['t'][:10]} · {state}")
    if not out:
        return []
    head = tr({"es": "Revisores (no frenan esto: decides tú):", "en": "Reviewers (they do not stop this: you decide):"})
    return [head] + out + ([tr({"es": "  AVISO: el registro de veredictos no coincide consigo mismo.", "en": "  NOTICE: the verdicts file does not match itself."})] if broken else [])


def cmd_standing(args):
    for line in standing_lines(args.refs or None):
        print(line)
    return 0


def cmd_verdicts(args):
    entries, broken = ledger()
    rows = [row(e) for e in entries if not args.ref or e.get("ref") == args.ref]
    if args.json:
        emit({"schema": 1, "intact": broken is None, "broken_line": broken, "verdicts": rows})
        return 0
    for e in rows:
        print(f"{e['t']}  {e['role']:14} {e['ref']:12} {e['word']} ({e['level']})  {e.get('ade') or '-'} {e.get('source')}")
    print("ledger: " + ("intact" if broken is None else f"BROKEN at line {broken}"))
    return 0


def cmd_gate(args):
    lacks = gate(args.ref)
    if args.json:
        emit({"ref": args.ref, "mode": gate_mode(), "lacks": lacks})
    else:
        print("\n".join(lacks) if lacks else f"gtt-specialists: nothing lacks for {args.ref}")
    return 0


def cmd_override(args):
    if not re.match(r"^STORY-\d+$", args.story):
        print("gtt-specialists: override is for a Story (STORY-n)", file=sys.stderr)
        return 1
    reason = one_line(args.reason)
    if len(reason) < 8:
        print("gtt-specialists: say why, in a sentence: the reason is kept in the ledger", file=sys.stderr)
        return 1
    if not args.confirmed_by_human:
        print("gtt-specialists: closing a Story without its verdicts is the person's act (--confirmed-by-human, from the CLI or Sonar)", file=sys.stderr)
        return 1
    subj = subject(args.story)
    lacks = gate(args.story)
    print(f"Close {args.story} without: " + ("; ".join(lacks) if lacks else "nothing lacks") + f"\nReason: {reason}")
    if not args.confirmed:
        print("(dry run: nothing written; re-run with --confirmed)")
        return 0
    journal("verdict.override", args.story, args.via or "cli", None, actor="human")
    append({"t": stamp(), "role": "override", "ref": args.story, "sha": subj.get("sha"), "word": "OVERRIDE", "level": "ok", "findings": 0, "ade": None, "model": None,
            "via": args.via or "cli", "source": "human", "reason": reason, "by": one_line(args.by or "the person")})
    print(f"gtt-specialists: {args.story} may be closed; the reason is in {LEDGER}")
    return 0


# ----------------------------------------------------------------------------------------- editing a role's project layer (the person's)

def normalize_layer(text):
    """The text of a layer as it is written: front matter limited to the keys the layer understands, the rules after it."""
    meta, body = front(text)
    keep = []
    for key in ("enabled", "level", "capabilities", "ade"):
        if key in meta:
            keep.append(f"{key}: {meta[key]}")
    out = ("---\n" + "\n".join(keep) + "\n---\n" if keep else "") + body.strip() + "\n"
    return out


def draft_problems(role, text):
    problems = []
    meta, body = front(text)
    for key in meta:
        if key not in ("enabled", "level", "capabilities", "ade"):
            problems.append(f"`{key}` is not something a project layer can set")
    ceiling = contract()["roles"][role]["capabilities_max"]
    if meta.get("capabilities"):
        for item in [c.strip() for c in meta["capabilities"].split(",") if c.strip()]:
            if item not in ceiling:
                problems.append(f"`{item}` is beyond what {role} may ever do ({', '.join(ceiling)}): a project cannot widen a reviewer")
    if meta.get("level") and meta["level"] not in contract()["levels"]:
        problems.append(f"`{meta['level']}` is not a level ({', '.join(contract()['levels'])})")
    if meta.get("ade") and meta["ade"] not in contract()["ades"]:
        problems.append(f"`{meta['ade']}` is not an ADE GTT knows")
    if len(body.strip()) > LAYER_MAX:
        problems.append(f"the rules are {len(body.strip())} characters: at most {LAYER_MAX}")
    return problems


def cmd_propose(args):
    if args.role not in contract()["roles"]:
        print(f"gtt-specialists: `{args.role}` is not a specialist", file=sys.stderr)
        return 1
    text = read(args.file) if args.file != "-" else sys.stdin.read()
    if text is None:
        print(f"gtt-specialists: cannot read {args.file}", file=sys.stderr)
        return 1
    problems = draft_problems(args.role, text)
    if problems:
        for p in problems:
            print(f"gtt-specialists: {p}", file=sys.stderr)
        return 1
    if not args.apply:
        print(f"gtt-specialists: dry run - would stage a draft for {args.role}. Re-run with --apply; the person applies it.")
        return 0
    write_atomic(f"{DRAFTS}/{args.role}.md", normalize_layer(text))
    journal("specialist.propose", args.role, args.via, args.ade)
    print(f"gtt-specialists: draft for {args.role} staged in {DRAFTS}/{args.role}.md; nothing in the project changed. The person reviews it and applies it.")
    return 0


def preview_changes(role, new_text):
    """The dry run of applying a layer: what changes in the layer and in each generated file. The sha of this text is what the person ratifies."""
    old = read(f"{LAYER}/{role}.md") or ""
    lines = [f"Apply the project's layer of {effective(role)['label']} ({role})", "", "--- the layer, before and after ---"]
    lines += list(difflib.unified_diff(old.splitlines(), new_text.splitlines(), "before", "after", lineterm="", n=2)) or ["(no change in the text)"]
    lines += ["", "--- what is in force after ---"]
    LAYER_OVERRIDE[role] = new_text
    try:
        eff = effective(role)
        lines.append(f"on: {eff['enabled']}; level: {eff['level']}; may: {', '.join(eff['capabilities'])}")
        for ade in participating():
            weak = contract()["ades"][ade]["restricts_tools"] is not True
            lines.append(f"  {ade}: {generate(role, ade, language())[0]}" + ("  (an instruction only: this ADE does not restrict its tools)" if weak else ""))
        lines += [f"ignored: {item}" for item in eff["ignored"]]
    finally:
        LAYER_OVERRIDE.pop(role, None)
    return "\n".join(lines)


def dry_text(role, staged):
    return preview_changes(role, staged) + "\n\n(dry run: nothing written)\n"


def cmd_apply(args):
    if args.role not in contract()["roles"]:
        print(f"gtt-specialists: `{args.role}` is not a specialist", file=sys.stderr)
        return 1
    staged = read(f"{DRAFTS}/{args.role}.md")
    if staged is None:
        print(f"gtt-specialists: there is no draft for {args.role}: ask your agent for one (in Sonar: Adjust with my agent)", file=sys.stderr)
        return 1
    problems = draft_problems(args.role, staged)
    if problems:
        print("gtt-specialists: the draft cannot be applied: " + "; ".join(problems), file=sys.stderr)
        return 1
    shown = dry_text(args.role, staged)
    if not args.confirmed:
        print(shown, end="")
        return 0
    if not args.confirmed_by_human:
        print("gtt-specialists: changing how a reviewer works is the person's act (--confirmed-by-human, from the CLI or Sonar)", file=sys.stderr)
        return 1
    if sha256(shown) != (args.dry_sha or "").lower():
        print("STALE: the draft is not the one you were shown; look at it again", file=sys.stderr)    # the yes is bound to the dry run seen
        return 3
    journal("specialist.apply", args.role, "cli", None, actor="human")
    write_atomic(f"{LAYER}/{args.role}.md", staged)
    os.remove(f"{DRAFTS}/{args.role}.md")
    cmd_build(argparse.Namespace(apply=True))
    print(f"gtt-specialists: the layer of {args.role} is in {LAYER}/{args.role}.md - commit it with the rest of your project")
    return 0


# --------------------------------------------------------------------------------------------------------------------------------- findings

def findings():
    """QA-* and DEF-STORY-REVIEW: computed from the ledger and the backlog, only where the specialists were adopted."""
    import gtt_findings as gf
    out = []
    when = adopted()
    if not when:
        return out
    entries, broken = ledger()
    soft = "NOTICE" if gate_mode() == "notice" else "WARNING"
    if broken:
        out.append(gf.make("QA-LEDGER-BROKEN", "verdicts", f"{LEDGER}:{broken}", "gtt_specialists", line=broken))
    bl, loaded = backlog()
    if not loaded:
        return out
    stories, _ = loaded
    for s in stories:
        status = bl.normal(s["status"])
        ref, where = s["id"], f"{bl.DEFAULT}:{s['line']}"
        mine = [e for e in entries if e.get("ref") == ref]
        if status == "Done":
            closed = s["fields"].get("Closed", "")
            day = re.search(r"\d{4}-\d{2}-\d{2}", closed)
            if not day or day.group(0) < when or any(e.get("role") == "override" for e in mine):
                continue
            if not any(e.get("role") == contract()["gates"]["closer"] and e.get("level") in ("ok", "notes") for e in mine):
                out.append(gf.make("QA-STORY-NO-REVIEW", ref, where, "gtt_specialists", epic=s["epic"], level=soft))
            commit = re.search(r"\b[0-9a-f]{7,40}\b", closed)
            files = (git("show", "--name-only", "--pretty=format:", commit.group(0)) or "").split() if commit else []
            for role, zones in roles_for_files(files).items():
                if effective(role)["enabled"] and not any(e.get("role") == role and e.get("level") in ("ok", "notes") for e in mine):
                    out.append(gf.make("QA-ZONE-NO-REVIEW", ref, where, "gtt_specialists", epic=s["epic"], level=soft, role=effective(role)["label"], zone=", ".join(sorted(set(zones)))))
            continue
        if status in ("Cancelled",):
            continue
        last = {}
        for e in mine:
            if e.get("role") != "override":
                last.setdefault(e["role"], []).append(e)
        for role, items in last.items():
            top = items[-1]
            label = effective(role)["label"] if role in contract()["roles"] else role
            if role == "designer":
                if top["level"] in ("notes", "high"):
                    out.append(gf.make("DEF-STORY-REVIEW", ref, where, "gtt_specialists", epic=s["epic"], owner="human" if top["level"] == "high" else "agent",
                                       word=top["word"], role=label))
                continue
            if len(items) >= 2 and items[-1]["level"] == "high" and items[-2]["level"] == "high":
                out.append(gf.make("QA-ESCALATED", ref, where, "gtt_specialists", epic=s["epic"], role=label))
            elif top["level"] == "high":
                out.append(gf.make("QA-STORY-STOP", ref, where, "gtt_specialists", epic=s["epic"], role=label, word=top["word"]))
    return out



# ------------------------------------------------------------------------------------------------------------------------------ Sonar

def snapshot():
    """What the page shows: the roles, the verdicts by ref (and whether each still holds for the work as it is), and a draft waiting for the person.
    Everything is computed here: the page draws it and calculates nothing."""
    entries, broken = ledger()
    now = {}

    def holds(e):
        ref = e.get("ref")
        if e.get("role") == "override" or not e.get("sha"):
            return True
        if ref not in now:
            now[ref] = (subject(ref) or {}).get("sha")
        return now[ref] == e.get("sha")

    by_ref = {}
    for e in entries:
        by_ref.setdefault(e["ref"], {})[e["role"]] = dict(row(e), holds=holds(e))
    out = []
    for role in roles():
        item = summary(role)
        text = read(f"{DRAFTS}/{role}.md")
        shown = dry_text(role, text) if text is not None else None
        item["draft"] = ({"text": text, "preview": shown, "sha": sha256(shown), "problems": draft_problems(role, text)} if text is not None else None)
        item["base"] = {code: {"description": definition(role, code)[0], "body": definition(role, code)[1]} for code in LANGS}
        item["project_text"] = read(f"{LAYER}/{role}.md")
        item["words"] = (contract()["roles"][role].get("when") or {})
        out.append(item)
    ades = [{"id": a, "name": contract()["ades"][a]["name"], "native": contract()["ades"][a]["native"], "restricts_tools": contract()["ades"][a]["restricts_tools"]}
            for a in participating()]
    zones = [{"zone": z, "glob": g, "roles": w} for z, g, w in zones_block()[0]]
    return {"schema": 1, "adopted": adopted(), "profile": profile(), "gate": gate_mode(), "ades": ades, "ledger_intact": broken is None,
            "roles": out, "by_ref": by_ref, "count": len(entries), "zones": zones}


# ------------------------------------------------------------------------------------------------------------------------------------ main

def main(argv):
    parser = argparse.ArgumentParser(prog="gtt-specialists.sh", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)

    def add(name, fn, *flags):
        p = sub.add_parser(name)
        p.set_defaults(func=fn)
        for flag in flags:
            p.add_argument(flag, action="store_true")
        return p

    add("list", cmd_list, "--json")
    p = add("show", cmd_show, "--json"); p.add_argument("role")
    p = add("context", cmd_context, "--json"); p.add_argument("role"); p.add_argument("ref", nargs="?")
    p = add("need", cmd_need, "--json"); p.add_argument("role"); p.add_argument("ref")
    p = add("record", cmd_record, "--apply"); p.add_argument("role"); p.add_argument("ref")
    for flag in ("--verdict", "--sha", "--report-file", "--ade", "--model", "--source", "--via"):
        p.add_argument(flag)
    p.add_argument("--findings", type=int)
    p = add("verdicts", cmd_verdicts, "--json"); p.add_argument("ref", nargs="?")
    p = add("standing", cmd_standing); p.add_argument("refs", nargs="*")
    p = add("gate", cmd_gate, "--json"); p.add_argument("ref")
    add("build", cmd_build, "--apply")
    add("check", cmd_check)
    p = add("propose", cmd_propose, "--apply"); p.add_argument("role"); p.add_argument("--file", required=True); p.add_argument("--via"); p.add_argument("--ade")
    p = add("apply", cmd_apply, "--confirmed-by-human", "--confirmed"); p.add_argument("role"); p.add_argument("--dry-sha")
    p = add("override", cmd_override, "--confirmed-by-human", "--confirmed"); p.add_argument("story"); p.add_argument("--reason", required=True)
    p.add_argument("--by"); p.add_argument("--via")
    args = parser.parse_args(argv[1:])
    if not os.path.isdir(".gtt"):
        print("gtt-specialists: run from the project root (no .gtt/ directory here)", file=sys.stderr)
        return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
