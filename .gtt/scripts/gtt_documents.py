#!/usr/bin/env python3
"""GTT - the original documents of the project and the Epics that came from them (engine).

    gtt-domain/documents.json     what the person decided about documents (use, hidden, scan) and the in-place registrations made
                                  after the freeze; written only by this engine, inside a human act
    docs/sources/<ID>/vN/         the copy of a registered document (gtt_design.py)
    gtt-domain/context/sources.md what was registered before the freeze (gtt_design.py)

The link between a document and an Epic is computed, never written by hand, and every link says by which way it was found.
All the ways are joined, the strongest first:

    diseno    the governed design of the Epic (context/design/EPIC-n.md) cites it, by ID or by path
    borrador  a design draft of the Epic (proposals/design-EPIC-n*.md, or EPIC-n.md in a staged set) cites it
    bandeja   the Epic's `Origin:` entry (an idea or a proposal) is about it (`Sobre: SOURCE:<ID>`)
    campo     the Epic declares it in its `**Source:**` field (`**Sources:**` is an alias)

A citation or a token that does not fit exactly one document is never assigned: it is listed as `cita-sin-documento`.
Nothing here judges: every state is computed from files, and the page paints what this returns.

  gtt_documents.py map [--json]
  gtt_documents.py document ID [--from N] [--to N] [--section S] [--json]
"""

import glob
import hashlib
import json
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

DOCS_JSON = "gtt-domain/documents.json"
SOURCES_DIR = "docs/sources"
BACKLOG = "gtt-domain/backlog.md"
SHA_CACHE = ".gtt/local/documents-sha.json"
EXTS = (".md", ".txt", ".docx", ".pdf")
VIAS = ("diseno", "borrador", "bandeja", "campo")             # the strongest first
STATES = ("sin-registrar", "pendiente", "en-revision", "con-epicas", "terminado", "solo-consulta")
CLOSED_EPIC = ("Completed", "Cancelled", "Done")
DEAD_STAGES = ("closed", "parked", "rejected")
SKIP_DIRS = {"node_modules", ".git", ".gtt", "gtt-domain", "dist", "build", "vendor", ".venv", "venv", "__pycache__", "site-packages"}
DOC_SKIP = ("sources", "ideas", "archivo")
SKIP_NAMES = re.compile(r"(?i)^(readme.*|readme-gtt.*|agents\.md|claude\.md|gemini\.md|license.*|licence.*|changelog.*|contributing.*|"
                        r"code_of_conduct.*|security\.md|source-brief\..*|requirements.*\.txt|constraints.*\.txt|robots\.txt)$")
SHADOW_NAMES = ("PREGUNTAS.md", "QUESTIONS.md", "TABLERO.md", "BOARD.md", "KANBAN.md", "decisiones.md", "DECISIONS.md", "TODO.md", "TASKS.md", "STATUS.md", "ESTADO.md")
MAX_DEPTH_DOCS, MAX_DEPTH_OTHER = 4, 2
NO_SOURCE = re.compile(r"(?i)^[\s\-—–.·*`_]*(none|n/?a|ninguna?|nada|tbd|todo|\?)?[\s\-—–.·*`_]*$")
DOC_EXT_AT = re.compile(r"(?i)\.(?:md|txt|docx|pdf)(?=$|[\s:#@§,;)\]])")
READ_PAGE_BYTES = 200 * 1024
READ_HARD_BYTES = 5 * 1024 * 1024
READ_CONTEXT = 40
READ_LINES = 2000

_CACHE = {}


def reset():
    _CACHE.clear()


# ------------------------------------------------------------------------------------------------- small helpers

def read_json(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def read_text(path, limit=None):
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read(limit) if limit else handle.read()
    except OSError:
        return None


def posix(path):
    return str(path).replace("\\", "/")


def frozen():
    return os.path.isfile("gtt-domain/.frozen")


def root_real():
    return os.path.realpath(".")


def is_inside(path):
    real = os.path.realpath(path)
    root = root_real()
    return real == root or real.startswith(root.rstrip(os.sep) + os.sep)


def rel(path):
    """The project-relative, slash-separated path of a file inside the project; None when it is outside or empty."""
    if not path:
        return None
    text = posix(path).strip()
    if os.path.isabs(text):
        if not is_inside(text):
            return None
        text = posix(os.path.relpath(os.path.realpath(text), root_real()))
    parts = [p for p in text.split("/") if p not in ("", ".")]
    return "/".join(parts) or None


def sha_of(path):
    """The sha256 of a file, kept by name, size and mtime in the local folder so a second read is free."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    key = posix(path)
    cache = _CACHE.setdefault("sha", read_json(SHA_CACHE) or {})
    hit = cache.get(key)
    if hit and hit[0] == st.st_mtime_ns and hit[1] == st.st_size:
        return hit[2]
    try:
        digest = hashlib.sha256()
        with open(path, "rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
    except OSError:
        return None
    cache[key] = [st.st_mtime_ns, st.st_size, digest.hexdigest()]
    _CACHE["sha_dirty"] = True
    return digest.hexdigest()


def flush_sha():
    if not _CACHE.pop("sha_dirty", False):
        return
    try:
        os.makedirs(os.path.dirname(SHA_CACHE), exist_ok=True)
        with open(SHA_CACHE, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(_CACHE.get("sha") or {}, handle)
    except OSError:
        pass


# ------------------------------------------------------------------------------------------------- documents.json

def empty():
    return {"schema": 1, "notice": "What the person decided about the original documents. Written only by GTT, inside a human act (gtt-source.sh use, hide, add, adopt).",
            "use": {}, "hidden": [], "scan": [], "registered": []}


def load():
    data = read_json(DOCS_JSON)
    base = empty()
    if isinstance(data, dict):
        if isinstance(data.get("use"), dict):
            base["use"] = {str(k): str(v) for k, v in data["use"].items() if v in ("reference", "build")}
        for key in ("hidden", "scan"):
            if isinstance(data.get(key), list):
                base[key] = [posix(x) for x in data[key] if isinstance(x, str)]
        if isinstance(data.get("registered"), list):
            base["registered"] = [r for r in data["registered"] if isinstance(r, dict) and r.get("id") and r.get("path")]
    return base


def save(data):
    """Writes documents.json. Only a human act reaches this (the callers asked for the proof first)."""
    os.makedirs(os.path.dirname(DOCS_JSON), exist_ok=True)
    clean = dict(empty(), **{k: data[k] for k in ("use", "hidden", "scan", "registered")})
    clean["use"] = dict(sorted(clean["use"].items()))
    clean["hidden"] = sorted(set(clean["hidden"]))
    clean["scan"] = sorted(set(clean["scan"]))
    clean["registered"] = sorted(clean["registered"], key=lambda r: (r["id"], int(r.get("version") or 0)))
    with open(DOCS_JSON, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(clean, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
    reset()


def registered_records():
    """The in-place registrations of documents.json, in the shape `gtt_design.sidecars()` returns."""
    out = []
    for r in load()["registered"]:
        path = rel(r["path"]) or posix(r["path"])
        out.append({"schema": 1, "id": r["id"], "version": int(r.get("version") or 1), "name": os.path.basename(path), "sha256": r.get("sha256") or "",
                    "added": (r.get("at") or "")[:10], "origin": path, "authority": r.get("authority") or "primary", "by": r.get("by"),
                    "dir": posix(os.path.dirname(path)) or ".", "path": path, "inplace": True, "text": None})
    return out


def register_inplace(source_id, path, version, digest, authority, by, at):
    """Records an in-place registration (a registration after the freeze never touches sources.md)."""
    data = load()
    data["registered"] = [r for r in data["registered"] if not (r["id"] == source_id and int(r.get("version") or 0) == int(version))]
    data["registered"].append({"id": source_id, "path": path, "version": int(version), "sha256": digest, "authority": authority, "at": at, "by": by})
    save(data)


def set_use(key, mode):
    data = load()
    if mode == "reference":
        data["use"][key] = "reference"
    else:
        authority = (registered().get(key) or {}).get("authority")
        if authority in ("reference", "evidence"):
            data["use"][key] = "build"          # the manifest says reference; the person said otherwise
        else:
            data["use"].pop(key, None)
    save(data)


def set_hidden(path, hide):
    data = load()
    data["hidden"] = [p for p in data["hidden"] if p != path]
    if hide:
        data["hidden"].append(path)
    save(data)


# ------------------------------------------------------------------------------------------------- registered documents

def _design():
    import gtt_design
    return gtt_design


def registered():
    """{ID: record} of every registered document, the active (or latest) version of each:
    id, version, path (the file registered: the copy, or the document itself), original (the document where the person keeps it),
    inplace, sha (what was registered), authority, precedence, source (sources.md | sidecar | documents.json), copy."""
    if "registered" in _CACHE:
        return _CACHE["registered"]
    d = _design()
    records = d.sidecars()
    sidecar_of = {(r.get("id"), r.get("version")): r for r in records}
    found = {}
    for row in d.source_rows():
        number = d.version_number(row["version"])
        if number is None:
            continue
        path = rel(row["path"]) or posix(row["path"])
        record = sidecar_of.get((row["id"], number)) or {}
        origin = record.get("origin") if record and not record.get("inplace") else None
        is_copy = path.startswith(SOURCES_DIR + "/")
        entry = {"id": row["id"], "version": number, "path": path, "inplace": not is_copy, "sha": row["sha"] or record.get("sha256") or "",
                 "authority": row["authority"], "precedence": row["precedence"], "source": "sources.md", "status": row["status"],
                 "original": rel(origin) if is_copy and origin and os.path.isfile(origin) and is_inside(origin) else path,
                 "copy": path if is_copy else None}
        keep = found.get(row["id"])
        if keep is None or (row["status"] == "active" and keep["status"] != "active") or (row["status"] == keep["status"] and number > keep["version"]):
            found[row["id"]] = entry
    for record in records:
        number = record.get("version")
        if not isinstance(number, int) or not record.get("id"):
            continue
        keep = found.get(record["id"])
        if keep is not None and number <= keep["version"]:
            continue                                  # the manifest already says it, with its precedence
        if record.get("inplace"):
            path, original, copy = record["path"], record["path"], None
        else:
            path = f"{record['dir']}/{record.get('name')}"
            origin = record.get("origin")
            original = rel(origin) if origin and os.path.isfile(origin) and is_inside(origin) else path
            copy = path
        found[record["id"]] = {"id": record["id"], "version": number, "path": path, "original": original, "inplace": bool(record.get("inplace")),
                               "sha": record.get("sha256") or "", "authority": record.get("authority") or "primary", "precedence": "",
                               "source": "documents.json" if record.get("inplace") else "sidecar", "status": "active", "copy": copy}
    _CACHE["registered"] = found
    return found


def changed_of(entry):
    """None, or how the document changed after it was registered: {kind: in-place | copy, registered, current}."""
    if entry["inplace"]:
        path = entry["path"]
        if not entry["sha"] or not os.path.isfile(path):
            return None
        current = sha_of(path) or ""
        if not current.startswith(entry["sha"][:12]):
            return {"kind": "in-place", "registered": entry["sha"][:12], "current": current[:12]}
        return None
    original = entry["original"]
    if not original or original == entry["path"] or not os.path.isfile(original):
        return None
    registered_sha = entry["sha"] if len(entry["sha"]) >= 64 else (sha_of(entry["path"]) or entry["sha"])      # what was registered, not what the copy holds now
    current = sha_of(original) or ""
    if registered_sha and current and current != registered_sha:
        return {"kind": "copy", "registered": registered_sha[:12], "current": current[:12]}
    return None


# ------------------------------------------------------------------------------------------------- the files found

def shadow_names():
    try:
        import gtt_findings
        shadow = gtt_findings.contract().get("shadow") or {}
        names = tuple(shadow.get("names") or SHADOW_NAMES) + (shadow.get("backlog_name") or "BACKLOG.md",)
        skip = set(shadow.get("skip") or ()) | SKIP_DIRS
        return {n.lower() for n in names}, skip, tuple(shadow.get("doc_skip") or DOC_SKIP)
    except (Exception, SystemExit):
        return {n.lower() for n in SHADOW_NAMES} | {"backlog.md"}, set(SKIP_DIRS), DOC_SKIP


def _selected_dirs():
    out = []
    for item in (read_json(".gtt/selected-sources.json") or {}).get("sources", []) if isinstance(read_json(".gtt/selected-sources.json"), dict) else []:
        path = rel(item.get("path")) if isinstance(item, dict) else None
        if path:
            out.append(posix(os.path.dirname(path)))
    return out


def scan_files(extra_paths=()):
    """{realpath: relative path} of the documents found: the union of the folders of what is registered, of the selected sources,
    `docs/`, the root, the `scan` list of documents.json, and every path a design or an Epic cites that exists. Deduplicated by
    real path (a link and its target are one file); `docs/sources/`, `docs/ideas/`, `docs/archivo/`, READMEs, parallel-state
    names and what the person hid are left out."""
    names, skip_dirs, doc_skip = shadow_names()
    data = load()
    hidden = set(data["hidden"])
    roots = [(".", 0), ("docs", MAX_DEPTH_DOCS)]
    for entry in registered().values():
        if not entry["path"].startswith(SOURCES_DIR + "/"):
            roots.append((posix(os.path.dirname(entry["path"])) or ".", MAX_DEPTH_OTHER))
    roots += [(d or ".", MAX_DEPTH_OTHER) for d in _selected_dirs()]
    roots += [(d, MAX_DEPTH_OTHER) for d in data["scan"]]
    found = {}

    def add(path, explicit=False):
        path = rel(path)
        if not path or path in hidden or not path.lower().endswith(EXTS) or not os.path.isfile(path) or not is_inside(path):
            return
        base = os.path.basename(path)
        if not explicit and (SKIP_NAMES.match(base) or base.lower() in names or base.startswith(".")):
            return
        if path.startswith(("gtt-domain/", ".gtt/", SOURCES_DIR + "/")):
            return
        real = os.path.realpath(path)
        if real in found and os.path.islink(path):
            return
        found[real] = path

    def walk(folder, depth, base_depth=0):
        folder = rel(folder) or "."
        if not os.path.isdir(folder) or not is_inside(folder):
            return
        try:
            entries = sorted(os.scandir(folder), key=lambda e: e.name)
        except OSError:
            return
        for entry in entries:
            name = entry.name
            path = name if folder == "." else f"{folder}/{name}"
            try:
                is_dir = entry.is_dir(follow_symlinks=False)
            except OSError:
                continue
            if is_dir:
                if name.startswith(".") or name in skip_dirs or (folder == "docs" and name in doc_skip) or path in hidden:
                    continue
                if base_depth < depth:
                    walk(path, depth, base_depth + 1)
            elif entry.is_file():
                add(path)

    seen = set()
    for folder, depth in roots:
        if (folder, depth) not in seen:
            seen.add((folder, depth))
            walk(folder, depth)
    for path in extra_paths:
        add(path, explicit=True)
    return found


# ------------------------------------------------------------------------------------------------- tokens and citations

def normalize(raw):
    """The path a citation or a field names, with the place inside it removed (`:N`, `:L12-30`, `§3.1`, `#anchor`, `@v2`, `./`)."""
    text = posix(str(raw or "")).strip().strip("`'\"*").strip()
    ext = DOC_EXT_AT.search(text)
    if ext:
        text = text[:ext.end()]
    else:
        text = re.split(r"\s*§|#|@v\d+|:\s*(?:L\d|\d)", text, maxsplit=1)[0]
        text = text.split()[0] if text.split() else ""
        text = re.sub(r":+$", "", text)
    while text.startswith("./"):
        text = text[2:]
    return text.strip().rstrip(".,;)")


NOT_A_DOCUMENT = re.compile(r"^(?:(?:EPIC|STORY|GAP|ADR|PROP|IDEA|ASK|DEC|REV|CHANGE|RUN|OBS)-[A-Za-z0-9-]+|\d{4}-\d{2}-\d{2}|[A-Za-z]{0,3}\d+(?:[.-]\d+)*|[A-Za-z]\d*[.-]\d+(?:[.-]\d+)*)$")


def looks_like_document(token):
    """A token that names a document file (it ends in .md, .txt, .docx or .pdf)."""
    return normalize(token).lower().endswith(EXTS)


def lead_of(token):
    """What a free-text token names before its place or its remarks: `ESPEC-x §3 y §5.1` -> `ESPEC-x`; prose has spaces left and is not a name."""
    return re.split(r"\s+§|§|#|:|\s+\(|\s+y\s+|\s+and\s+|\s+-\s+", str(token).strip().strip("`'\"*"), maxsplit=1)[0].strip().rstrip(".,;)")


class Universe:
    """Every document the project has, registered or not, and how to find one from what a design or an Epic wrote."""

    def __init__(self, extra_paths=()):
        self.registered = registered()
        self.files = scan_files(extra_paths)
        self._memo = {}
        self.docs = {}                 # key -> record; key is the ID when registered, else the path
        self.by_real = {}
        self.stems = {}
        for source_id, entry in self.registered.items():
            record = dict(entry, key=source_id, is_registered=True)
            self.docs[source_id] = record
            for p in {entry["path"], entry["original"], entry.get("copy")}:
                if p and os.path.exists(p):
                    self.by_real.setdefault(os.path.realpath(p), source_id)
        for real, path in sorted(self.files.items(), key=lambda kv: kv[1]):
            if real in self.by_real:
                continue
            self.docs[path] = {"key": path, "id": None, "path": path, "original": path, "is_registered": False, "inplace": True, "sha": "", "version": None}
            self.by_real[real] = path
        for key, record in self.docs.items():
            self.stems.setdefault(os.path.splitext(os.path.basename(record["original"] or record["path"]))[0].lower(), []).append(key)

    def by_path(self, text):
        path = normalize(text)
        if not path or not path.lower().endswith(EXTS):
            return None
        if os.path.isabs(path):
            path = rel(path)
            if not path:
                return None
        if path.startswith(("gtt-domain/", ".gtt/")):
            return "ignore"
        if os.path.isfile(path) and is_inside(path):
            return self.by_real.get(os.path.realpath(path)) or "ignore"
        return None

    def resolve(self, token, field=False):
        """("ok", key) | ("none", None) | ("ambiguous", [keys]) | ("ignore", None). `field` is a declared token (a `Source:` field):
        one that matches nothing is reported, where a loose word inside a citation is not."""
        memo = (str(token), field)
        if memo not in self._memo:
            self._memo[memo] = self._resolve(token, field)
        return self._memo[memo]

    def _resolve(self, token, field):
        raw = str(token or "").strip().strip("`'\"*").strip()
        if not raw or NO_SOURCE.match(raw):
            return ("ignore", None)
        first = re.match(r"^([A-Za-z][\w.-]*)(?::|\s|$)", raw)
        if first and first.group(1) in self.registered:
            return ("ok", first.group(1))
        hit = self.by_path(raw)
        if hit == "ignore":
            return ("ignore", None)
        if hit:
            return ("ok", hit)
        if looks_like_document(raw):                              # it names a file, and no file of that path is a document of the project
            path = normalize(raw)
            if path.startswith((SOURCES_DIR + "/", "gtt-domain/", ".gtt/")):
                return ("ignore", None)
            same = self.stems.get(os.path.splitext(os.path.basename(path))[0].lower(), [])
            names = [k for k in same if posix(self.docs[k]["path"]).lower().endswith("/" + path.lower()) or self.docs[k]["path"].lower() == path.lower()]
            if len(names) == 1:
                return ("ok", names[0])
            return ("ambiguous", names) if len(names) > 1 else ("none", None)
        lead = lead_of(raw)                                       # a name without extension: only a plausible name, never prose, a date, or a reference to something else
        if not lead or re.search(r"\s", lead) or len(lead) < 4 or NOT_A_DOCUMENT.match(lead) or not re.search(r"[A-Za-z]", lead):
            return ("ignore", None)
        matches = self.stems.get(lead.lower(), [])
        if len(matches) == 1:
            return ("ok", matches[0])
        if len(matches) > 1:
            return ("ambiguous", matches)
        return ("none", None) if field else ("ignore", None)


def epics_of_file(path):
    """The Epic a file speaks for and the way (diseno | borrador), or (None, None)."""
    base = os.path.basename(path)
    p = posix(path)
    found = re.match(r"^(EPIC-\d+)\.md$", base)
    if found and p.startswith("gtt-domain/context/design/"):
        return found.group(1), "diseno"
    found = re.match(r"^design-(EPIC-\d+)", base)
    if found and p.startswith("gtt-domain/proposals/"):
        return found.group(1), "borrador"
    found = re.match(r"^(EPIC-\d+)(?:[-_.].*)?\.md$", base)
    if found and p.startswith("gtt-domain/proposals/staged/"):
        return found.group(1), "borrador"
    return None, None


def draft_files():
    out = sorted(glob.glob("gtt-domain/proposals/design-EPIC-*.md")) + sorted(glob.glob("gtt-domain/proposals/staged/*/EPIC-*.md"))
    return [posix(p) for p in out if epics_of_file(p)[0]]


def field_tokens(value):
    text = re.sub(r"\*\*|`", "", str(value or ""))
    return [t.strip() for t in re.split(r"\s*[·;,\n]\s*|\s+\|\s+", text) if t.strip()]


def _epics():
    import gtt_backlog
    try:
        return gtt_backlog.parse(BACKLOG)[1] if os.path.isfile(BACKLOG) else []
    except (OSError, ValueError):
        return []


def _entries():
    """Inbox entries with their `about`; [] when this Bootstrap has no inbox."""
    try:
        import gtt_inbox
        return gtt_inbox.entries(gtt_inbox.contract())
    except (Exception, SystemExit):
        return []


def live_entries():
    """{document ID: [entry refs]} of the live entries of the inbox that are about a document (`Sobre: SOURCE:<ID>`)."""
    entries = _entries()
    by_ref = {e["ref"]: e for e in entries}

    def source_of(entry):
        seen = set()
        while entry and entry["ref"] not in seen:
            seen.add(entry["ref"])
            about = (entry.get("about") or "").strip()
            if about.upper().startswith("SOURCE:"):
                return about.split(":", 1)[1].strip()
            entry = by_ref.get(entry.get("origin") or "")
        return None
    out = {}
    for e in entries:
        source = source_of(e)
        if source and e.get("stage") not in DEAD_STAGES:
            out.setdefault(source, []).append(e["ref"])
    return out, by_ref, source_of


# ------------------------------------------------------------------------------------------------- the map

def suggest_ids(docs, taken):
    out = {}
    used = set(taken)
    for record in sorted(docs, key=lambda r: r["path"]):
        stem = os.path.splitext(os.path.basename(record["path"]))[0]
        found = re.match(r"^([A-Za-z][A-Za-z0-9]*(?:-\d+)?)(?=[-_ .]|$)", stem)
        base = (found.group(1) if found else re.sub(r"[^A-Za-z0-9]+", "-", stem).strip("-")[:12] or "DOC").upper()
        if not base[0].isalpha():
            base = "D" + base
        candidate, n = base, 2
        while candidate in used:
            candidate, n = f"{base}-{n}", n + 1
        used.add(candidate)
        out[record["key"]] = candidate
    return out


def title_of(path):
    if not path.lower().endswith((".md", ".txt")):
        return os.path.splitext(os.path.basename(path))[0]
    text = read_text(path, 8192) or ""
    for line in text.split("\n"):
        line = line.strip()
        if line.startswith("#"):
            return re.sub(r"\s+", " ", line.lstrip("#").strip())[:160] or os.path.basename(path)
    for line in text.split("\n"):
        if line.strip():
            return re.sub(r"\s+", " ", line.strip())[:160]
    return os.path.basename(path)


def build_map(cache=True, epics=None):
    """The map of the documents: {schema, documents, by_epic, hidden, counts}. See the module docstring for the ways and the states."""
    if cache and "map" in _CACHE:
        return _CACHE["map"]
    d = _design()
    epic_rows = epics if epics is not None else _epics()
    epic_by_id = {e["id"]: e for e in epic_rows}
    # --- what the Epics, their designs and their drafts name
    drafts = draft_files()
    raw = []        # (epic or None, via, token, where, kind) kind: cite | field
    for path, line, ref, _id in d.citations(unresolved=True):
        epic, via = epics_of_file(path)
        raw.append((epic, via or "contexto", ref, f"{path}:{line}", "cite"))
    for path, line, ref, _id in d.citations(unresolved=True, files=drafts):
        epic, via = epics_of_file(path)
        raw.append((epic, via or "borrador", ref, f"{path}:{line}", "cite"))
    for e in epic_rows:
        value = e["fields"].get("Source") or e["fields"].get("Sources")
        for token in field_tokens(value) if value else []:
            raw.append((e["id"], "campo", token, f"{BACKLOG}:{e['line']}", "field"))
    cited_paths = []
    for _epic, _via, token, _where, kind in raw:
        if looks_like_document(token):
            cited_paths.append(normalize(token))
    universe = Universe(cited_paths)
    # --- the links
    links = {}          # key -> {epic -> {"vias": set, "cites": n}}
    loose = {}          # normalized token -> {"reason", "keys", "where": [..], "epics": {epic: via}}
    for epic, via, token, where, kind in raw:
        status, hit = universe.resolve(token, field=(kind == "field"))
        if status == "ok":
            if epic in epic_by_id:
                slot = links.setdefault(hit, {}).setdefault(epic, {"vias": set(), "cites": 0})
                slot["vias"].add(via)
                slot["cites"] += 1
        elif status in ("none", "ambiguous"):
            name = (normalize(token) if looks_like_document(token) else re.sub(r"\s+", " ", str(token).strip().strip("`'\"*"))) or str(token).strip()
            slot = loose.setdefault(name, {"reason": status, "keys": hit if status == "ambiguous" else [], "where": [], "epics": {}})
            slot["where"].append(where)
            if epic in epic_by_id:
                slot["epics"].setdefault(epic, via)
    # --- the way by the inbox: Origin -> entry -> about SOURCE:<ID>
    live, by_ref, source_of = live_entries()
    for e in epic_rows:
        origin = ((e["fields"].get("Origin") or "").strip().split() or [""])[0].strip("`*.,;")
        entry = by_ref.get(origin)
        source = source_of(entry) if entry else None
        if source:
            status, hit = universe.resolve(source)
            if status == "ok":
                slot = links.setdefault(hit, {}).setdefault(e["id"], {"vias": set(), "cites": 0})
                slot["vias"].add("bandeja")
    # --- the states
    data = load()
    suggestions = suggest_ids([r for r in universe.docs.values() if not r["is_registered"]], set(universe.registered))
    documents, by_epic = [], {}
    for key, record in sorted(universe.docs.items(), key=lambda kv: kv[1]["path"] if not kv[1]["is_registered"] else kv[1]["original"]):
        registered_doc = record["is_registered"]
        shown = record["original"] if registered_doc else record["path"]
        epics_links = []
        for epic, slot in links.get(key, {}).items():
            vias = [v for v in VIAS if v in slot["vias"]]
            epics_links.append({"ref": epic, "via": vias[0], "vias": vias, "cites": slot["cites"]})
        epics_links.sort(key=lambda x: x["ref"])
        for link in epics_links:
            by_epic.setdefault(link["ref"], []).append({"id": key if registered_doc else None, "path": shown, "via": link["via"], "vias": link["vias"], "cites": link["cites"]})
        use = data["use"].get(key) or (data["use"].get(shown) if not registered_doc else data["use"].get(record["path"]))
        changed = changed_of(record) if registered_doc else None
        open_epics = [l for l in epics_links if (epic_by_id[l["ref"]].get("fields", {}).get("Status") or epic_by_id[l["ref"]].get("status") or "") not in CLOSED_EPIC]
        reference_by_authority = registered_doc and record.get("authority") in ("reference", "evidence") and use != "build"
        if not registered_doc:
            state = "sin-registrar"
        elif use == "reference":
            state = "solo-consulta"
        elif epics_links:
            state = "con-epicas" if open_epics else "terminado"
        elif reference_by_authority:
            state = "solo-consulta"
        elif live.get(key):
            state = "en-revision"
        else:
            state = "pendiente"
        size = None
        try:
            size = os.stat(shown).st_size
        except OSError:
            pass
        documents.append({"id": key if registered_doc else None, "path": shown, "title": title_of(shown) if size is not None else os.path.basename(shown),
                          "state": state, "changed": changed is not None, "change": changed, "epics": epics_links, "bytes": size or 0,
                          "kind": os.path.splitext(shown)[1].lstrip(".").lower() or None,
                          "use": "reference" if state == "solo-consulta" else "build", "registered": registered_doc,
                          "version": record.get("version") if registered_doc else None, "missing": size is None,
                          "authority": record.get("authority") if registered_doc else None, "copy": record.get("copy") if registered_doc else None,
                          "suggested_id": None if registered_doc else suggestions.get(key), "entries": live.get(key) or []})
    for name, slot in sorted(loose.items()):
        epics_links = sorted(({"ref": e, "via": v, "vias": [v], "cites": 1} for e, v in slot["epics"].items()), key=lambda x: x["ref"])
        documents.append({"id": None, "path": name, "title": name, "state": "cita-sin-documento", "changed": False, "change": None, "epics": epics_links,
                          "bytes": 0, "kind": None, "use": "build", "registered": False, "version": None, "missing": False, "authority": None, "copy": None,
                          "suggested_id": None, "entries": [], "reason": slot["reason"],
                          "candidates": [universe.docs[k]["path"] for k in slot["keys"] if k in universe.docs][:5], "where": slot["where"][:3], "count": len(slot["where"])})
    result = {"schema": 1, "kind": "gtt-source-map", "documents": documents, "by_epic": by_epic, "hidden": data["hidden"],
              "counts": {s: sum(1 for x in documents if x["state"] == s) for s in STATES + ("cita-sin-documento",)}}
    flush_sha()
    if cache:
        _CACHE["map"] = result
    return result


def epics_citing(source_id):
    """The Epics linked to a registered document, by any way."""
    try:
        for doc in build_map()["documents"]:
            if doc["id"] == source_id:
                return {x["ref"] for x in doc["epics"]}
    except (Exception, SystemExit):
        pass
    return set()


def snapshot_block(epics=None):
    """(documents list for the snapshot, by_epic): the same map, without the long fields the page never reads."""
    m = build_map(cache=True, epics=epics)
    keep = ("id", "path", "title", "state", "changed", "epics", "bytes", "kind", "use", "version", "suggested_id", "reason", "candidates", "count", "missing", "entries", "where")
    docs = [{k: x[k] for k in keep if k in x} for x in m["documents"]]
    for x in docs:
        x["epics"] = [{"ref": l["ref"], "via": l["via"], "vias": l["vias"]} for l in x["epics"]]
    return docs, m["by_epic"]


# ------------------------------------------------------------------------------------------------- findings

def findings(gf, src):
    """DEF-SOURCE-PENDING (a registered document for building with no Epic and nothing alive in the inbox, once the project is frozen)
    and GOV-SOURCE-CITE (a citation or a `Source:` token that fits no single document). One finding per document and per token."""
    out = []
    m = build_map()
    for doc in m["documents"]:
        if doc["state"] == "pendiente" and frozen():
            out.append(gf.make("DEF-SOURCE-PENDING", doc["id"], doc["path"], src, what=f"{doc['id']} ({doc['path']})", doc=doc["id"], path=doc["path"]))
        elif doc["state"] == "cita-sin-documento":
            first = (doc.get("where") or [""])[0]
            why = ("matches more than one document: " + ", ".join(doc.get("candidates") or [])) if doc.get("reason") == "ambiguous" else "matches no document"
            out.append(gf.make("GOV-SOURCE-CITE", doc["path"], first, src, what=f"`{doc['path']}` {why} ({doc.get('count') or 1} time(s))", path=doc["path"]))
    return out


# ------------------------------------------------------------------------------------------------- reading one document

def _docx_text(path):
    with zipfile.ZipFile(path) as archive:
        info = archive.getinfo("word/document.xml")
        if info.file_size > 40 * 1024 * 1024:
            raise ValueError("the document is too large to read here")
        raw = archive.read("word/document.xml")
    from xml.etree import ElementTree
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    root = ElementTree.fromstring(raw)
    lines = []
    for paragraph in root.iter(ns + "p"):
        parts = []
        for node in paragraph.iter():
            if node.tag == ns + "t" and node.text:
                parts.append(node.text)
            elif node.tag in (ns + "tab",):
                parts.append("\t")
            elif node.tag in (ns + "br", ns + "cr"):
                parts.append("\n")
        lines.append("".join(parts))
    return "\n".join(lines)


def _lookup(key):
    """The document of the map a key names (an ID, or the path the map shows): {id, path, kind, missing}, or None. The light way first
    (what is registered, what the folders hold); the whole map only when the key is a path found through a citation."""
    if not key or not isinstance(key, str):
        return None
    shown = None
    if key in registered():
        entry = registered()[key]
        shown, doc_id = entry["original"], key
    else:
        path = rel(key) if not key.startswith("..") else None
        if path and path in scan_files().values():
            shown, doc_id = path, None
        else:
            doc = next((x for x in build_map(cache=False)["documents"] if x["state"] != "cita-sin-documento" and (x["id"] == key or x["path"] == key)), None)
            if doc is None:
                return None
            shown, doc_id = doc["path"], doc["id"]
    return {"id": doc_id, "path": shown, "kind": os.path.splitext(shown)[1].lstrip(".").lower(), "missing": not os.path.isfile(shown)}


def read_document(key, start=None, end=None, section=None):
    """One document, by an ID or a path of the map, as a plain answer: {ok, id, path, kind, bytes, sha256, lines, from, to, text, truncated, next_from}
    or {ok: false, error, message, ...}. Only what the map lists can be read; the answer never echoes what the caller sent."""
    doc = _lookup(key)
    if doc is None:
        return {"ok": False, "error": "unknown", "message": "that document is not in the project's document map"}
    path = doc["path"]
    parts = path.split("/")
    if doc["missing"] or any(p.startswith(".") for p in parts) or ".." in parts or not path.lower().endswith(EXTS):
        return {"ok": False, "error": "refused", "id": doc["id"], "message": "this document cannot be read here"}
    try:
        import gtt_notes
        gtt_notes.project_path(path)
    except Exception:
        return {"ok": False, "error": "refused", "id": doc["id"], "message": "this document is outside the project or is not a file of it"}
    size = os.stat(path).st_size
    base = {"id": doc["id"], "path": path, "kind": doc["kind"], "bytes": size}
    if size > READ_HARD_BYTES:
        return dict(base, ok=False, error="too-large", sha256=sha_of(path), message="too large to read here: open it in your editor")
    if path.lower().endswith(".pdf"):
        return dict(base, ok=False, error="unreadable", sha256=sha_of(path), message="cannot be read here (a PDF): open it in your editor")
    try:
        text = _docx_text(path) if path.lower().endswith(".docx") else (read_text(path) or "")
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, Exception) as error:
        return dict(base, ok=False, error="unreadable", sha256=sha_of(path), message=f"cannot be read here ({type(error).__name__})")
    base["sha256"] = sha_of(path)
    lines = text.replace("\r\n", "\n").split("\n")
    total = len(lines)
    first, last, paged = 1, min(total, READ_LINES), True
    if section:
        wanted = str(section).strip().lstrip("§").strip().lower()
        index, level = None, 0
        for i, line in enumerate(lines):
            head = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line)
            if not head:
                continue
            title = head.group(2).strip().lower()
            number = re.match(r"^§?\s*(\d+(?:\.\d+)*)\.?(?:\s|$)", title)
            if title == wanted or (number and number.group(1) == wanted):
                index, level = i, len(head.group(1))
                break
        if index is None:
            return dict(base, ok=False, error="no-section", message="that section is not in this document", lines=total)
        end_at = next((i for i in range(index + 1, total) if re.match(r"^#{1," + str(level) + r"}\s", lines[i])), total)
        first, last, paged = max(1, index + 1 - READ_CONTEXT), min(total, end_at + READ_CONTEXT), False
    elif start:
        a = int(start)
        b = int(end) if end else a
        first, last, paged = max(1, min(a, b) - READ_CONTEXT), min(total, max(a, b) + READ_CONTEXT), False
    first = min(first, max(total, 1))
    wanted_last = min(last, first + READ_LINES - 1, total)
    chunk, used = [], 0
    for i in range(first - 1, wanted_last):
        used += len(lines[i].encode("utf-8")) + 1
        if used > READ_PAGE_BYTES:
            break
        chunk.append(lines[i])
    reached = first + len(chunk) - 1
    truncated = reached < min(last, total) if not paged else reached < total
    return dict(base, ok=True, lines=total, text="\n".join(chunk), truncated=truncated, next_from=reached + 1 if truncated else None, **{"from": first, "to": reached})


# ------------------------------------------------------------------------------------------------- command line

def table(m):
    out = []
    shown = [x for x in m["documents"]]
    out.append(f"{len(shown)} document(s): " + ", ".join(f"{n} {s}" for s, n in m["counts"].items() if n))
    for x in shown:
        epics = ", ".join(f"{l['ref'][5:] if l['ref'].startswith('EPIC-') else l['ref']}[{l['via']}]" for l in x["epics"][:12]) + (" ..." if len(x["epics"]) > 12 else "")
        mark = " (changed)" if x["changed"] else ""
        label = x["id"] or (x["suggested_id"] and f"({x['suggested_id']}?)") or "-"
        out.append(f"{x['state']:<19} {label:<14} {x['path']}{mark}" + (f"  <- {epics}" if epics else ""))
    return "\n".join(out)


def main(argv):
    import argparse
    p = argparse.ArgumentParser(prog="gtt_documents.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("map")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("document")
    s.add_argument("id")
    s.add_argument("--from", dest="start", type=int)
    s.add_argument("--to", dest="end", type=int)
    s.add_argument("--section")
    args = p.parse_args(argv[1:])
    if args.cmd == "map":
        m = build_map(cache=False)
        print(json.dumps(m, indent=2, ensure_ascii=False, sort_keys=True) if args.json else table(m))
        return 0
    answer = read_document(args.id, args.start, args.end, args.section)
    print(json.dumps(answer, ensure_ascii=False, sort_keys=True))
    return 0 if answer.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
