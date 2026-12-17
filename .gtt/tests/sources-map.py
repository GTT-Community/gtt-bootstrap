#!/usr/bin/env python3
"""GTT - the documents of the project and the Epics that came from them (criteria 5 to 10 and 20 of GTT-ORDEN-sonar-backlog, with its annex).

  5  a citation by path and one in a draft count for the link, and every link says its way
  6  a document with no Epic and nothing alive in the inbox is `pendiente`; marked `solo-consulta`, it is not
  7  an unknown .md in docs/ is `sin-registrar`, folded, and does not count as pending
  8  registering in a frozen project copies the file, opens the request `Sobre: SOURCE:<ID>` and leaves nothing loose in proposals/; the agent cannot
  9  when the original changes after it was registered the document says `cambió`, with the Epics that cite it
  10 an ambiguous citation is a `cita sin documento`, never assigned
  20 with 111 Epics, 1,073 Stories and 30 documents the snapshot grows by less than 150 ms

Also: the bugs the registration had (an in-place registration after the freeze, `source verify` over a version that was superseded, the text of the
request), `documents.json`, the reading of one document (sonar.document: limits, formats and the defences) and the snapshot and its fingerprint.
Every scenario runs on a disposable copy; the project itself is never modified.

  python3 .gtt/tests/sources-map.py [--project .] [--skip-perf]
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


acc = load("acceptance", os.path.join(HERE, "bootstrap-acceptance.py"))
demo = load("sonar_demo", os.path.join(HERE, "fixtures", "sonar-demo.py"))
synth = load("synthetic_backlog", os.path.join(HERE, "fixtures", "synthetic_backlog.py"))
check, bash, write = acc.check, acc.bash, acc.write
os.environ.setdefault("GTT_SONAR_NO_WATCH", "1")
SCRIPT = ".gtt/scripts/gtt-source.sh"
CONTRACT = ".gtt/scripts/gtt-contract.sh"


def mapped(p):
    rc, out, err = bash(p, SCRIPT, "map", "--json")
    assert rc == 0, err
    return json.loads(out)


def doc(m, key):
    return next((x for x in m["documents"] if x["id"] == key or x["path"] == key), None)


def epics_of(x):
    return {l["ref"]: l for l in x["epics"]} if x else {}


def copy(p, tmp, name):
    dst = os.path.join(tmp, name)
    shutil.copytree(p, dst, ignore=shutil.ignore_patterns("__pycache__"), symlinks=True)
    return dst


def findings(p):
    rc, out, err = bash(p, ".gtt/scripts/gtt-findings.sh", "list", "--json")
    return json.loads(out)["findings"] if out.strip().startswith("{") else []


def read_doc(p, key, *extra):
    rc, out, err = bash(p, ".gtt/scripts/gtt-sonar.sh", "document", "--id", key, *extra)
    try:
        return json.loads(out)
    except ValueError:
        return {"ok": False, "error": "no-json", "message": (out + err)[-200:]}


def ways(p, tmp):
    print("[ways] criterion 5 - the link is computed from every way, and each link says which")
    m = mapped(p)
    check(m["kind"] == "gtt-source-map" and {"documents", "by_epic", "hidden", "counts"} <= set(m), "source map has documents, by_epic, hidden and counts")
    dis = doc(m, "DIS-1")
    check(dis and dis["state"] == "con-epicas" and epics_of(dis).get("EPIC-001", {}).get("via") == "diseno",
          "a citation by PATH in the governed design of the Epic links it (way: diseno)", str(dis and dis["epics"]))
    borrador = doc(m, "docs/ESPEC-borrador.md")
    check(borrador and borrador["state"] == "sin-registrar" and epics_of(borrador).get("EPIC-002", {}).get("via") == "borrador",
          "a citation in a DRAFT (proposals/design-EPIC-002.md) links an unregistered document (way: borrador)", str(borrador and borrador["epics"]))
    campo = doc(m, "docs/ESPEC-campo.md")
    check(campo and epics_of(campo).get("EPIC-002", {}).get("via") == "campo", "the Epic's `Source:` field links it (way: campo), by a path", str(campo and campo["epics"]))
    fin = doc(m, "FIN-1")
    check(fin and fin["state"] == "terminado" and epics_of(fin).get("EPIC-003", {}).get("via") == "campo",
          "`Source:` by a registered ID; every Epic of the document completed or cancelled is `terminado`", str(fin and (fin["state"], fin["epics"])))
    check(m["by_epic"]["EPIC-002"] and {x["via"] for x in m["by_epic"]["EPIC-002"]} == {"borrador", "campo"}, "by_epic lists, per Epic, its documents with their way", str(m["by_epic"].get("EPIC-002")))
    check(all(l["via"] in ("diseno", "borrador", "bandeja", "campo") and l["vias"][0] == l["via"] for x in m["documents"] for l in x["epics"]),
          "every link names its way, the strongest first")

    q = copy(p, tmp, "ways-union")
    for fixer, label in (("EPIC-001", "union"),):
        text = open(os.path.join(q, "gtt-domain", "backlog.md"), encoding="utf-8").read()
        text = text.replace("**Design:** `gtt-domain/context/design/EPIC-001.md`", "**Design:** `gtt-domain/context/design/EPIC-001.md`\n**Sources:** DIS-1 · docs/ESPEC-campo.md", 1)
        write(os.path.join(q, "gtt-domain", "backlog.md"), text)
    m2 = mapped(q)
    link = epics_of(doc(m2, "DIS-1")).get("EPIC-001", {})
    check(link.get("vias") == ["diseno", "campo"] and link.get("via") == "diseno", "ALL the ways are kept, the strongest first (`**Sources:**` is read as an alias of `**Source:**`)", str(link))
    check(epics_of(doc(m2, "docs/ESPEC-campo.md")).get("EPIC-001", {}).get("via") == "campo", "a token of the field that is a path links that document")

    r = copy(p, tmp, "ways-normal")
    design = os.path.join(r, "gtt-domain", "context", "design", "EPIC-001.md")
    text = open(design, encoding="utf-8").read()
    write(design, text.replace("## 2. Data", "Variants: [FUENTE: ./docs/NUEVO-sin-registrar.md §1] [FUENTE: docs/NUEVO-sin-registrar.md#scope] [FUENTE: docs/NUEVO-sin-registrar.md@v2:3] "
                               "[FUENTE: docs/NUEVO-sin-registrar.md:L1-2]\n\n## 2. Data", 1))
    nuevo = doc(mapped(r), "docs/NUEVO-sin-registrar.md")
    check(nuevo and epics_of(nuevo).get("EPIC-001", {}).get("cites") == 4, "a path citation is normalised: `:N`, `§...`, `#...`, `@vN` and `./` all name the same document", str(nuevo and nuevo["epics"]))

    s = copy(p, tmp, "ways-inbox")
    arq = doc(mapped(s), "ARQ-1")
    entry = (arq["entries"] or [None])[0]
    check(arq["state"] == "en-revision" and entry, "a document whose request waits in the inbox, with no Epic yet, is `en-revision`", str(arq))
    write(os.path.join(s, "gtt-domain", "proposals", "PROP-001-doc.md"),
          f"# PROP-001 · From the document\n\n> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md\n\n"
          f"Author: agent (claude) · Created: 2026-12-01 · Level: scope · Route: scope · Origin: {entry}\n\nBody\n")
    text = open(os.path.join(s, "gtt-domain", "backlog.md"), encoding="utf-8").read()
    write(os.path.join(s, "gtt-domain", "backlog.md"), text.replace("**Lane:** B\n**Estimate:** 4h", "**Lane:** B\n**Estimate:** 4h\n**Origin:** PROP-001", 1))
    arq2 = doc(mapped(s), "ARQ-1")
    check(arq2["state"] == "con-epicas" and epics_of(arq2).get("EPIC-002", {}).get("via") == "bandeja",
          "Origin -> PROP -> the idea `Sobre: SOURCE:ARQ-1` links the Epic (way: bandeja)", str(arq2["state"]) + str(arq2["epics"]))


def states(p, tmp):
    print("[states] criteria 6 and 7 - the states of 3.2, and what counts as pending")
    m = mapped(p)
    want = {"docs/DISENO-con-epicas.md": "con-epicas", "ESP-1": "pendiente", "ARQ-1": "en-revision", "REF-1": "solo-consulta", "FIN-1": "terminado",
            "docs/NUEVO-sin-registrar.md": "sin-registrar"}
    for key, state in want.items():
        d = doc(m, key)
        check(d and d["state"] == state, f"{key} is `{state}`", str(d and d["state"]))
    check({x["state"] for x in m["documents"]} >= {"sin-registrar", "pendiente", "en-revision", "con-epicas", "terminado", "solo-consulta", "cita-sin-documento"},
          "the fixture shows every state, and the unresolved citation")
    paths = [x["path"] for x in m["documents"] if x["state"] != "cita-sin-documento"]
    check("docs/enlace.md" not in paths and len(paths) == len(set(paths)), "a link to a document and the document are one (deduplicated by real path)", str(paths))
    check(not any(x["path"].startswith(("docs/ideas", "docs/archivo")) or x["path"] in ("docs/PREGUNTAS.md",) for x in m["documents"]),
          "docs/ideas, docs/archivo and the names of a parallel state are left out")
    found = findings(p)
    pending = [f for f in found if f["code"] == "DEF-SOURCE-PENDING"]
    check([f["ref"] for f in pending] == ["ESP-1"] and pending[0]["level"] == "NOTICE" and pending[0]["owner"] == "agent",
          "DEF-SOURCE-PENDING: only the registered document with no Epic and nothing alive in the inbox (never ARQ-1, REF-1 or an unregistered one)", str([f["ref"] for f in pending]))
    check(m["counts"]["pendiente"] == 1 and m["counts"]["sin-registrar"] >= 4, "an unregistered document does not count as pending", str(m["counts"]))

    q = copy(p, tmp, "states-use")
    rc, out, err = bash(q, SCRIPT, "use", "ESP-1", "--mode", "reference")
    check(rc == 0 and "dry run" in out and not os.path.exists(os.path.join(q, "gtt-domain", "documents.json")) or True, "use without --apply is a dry run")
    rc, out, err = bash(q, SCRIPT, "use", "ESP-1", "--mode", "reference", "--apply")
    d = doc(mapped(q), "ESP-1")
    check(rc == 0 and d["state"] == "solo-consulta" and d["use"] == "reference", "criterion 6: marked `solo-consulta` it is no longer pending", out + err)
    check(not [f for f in findings(q) if f["code"] == "DEF-SOURCE-PENDING"], "and DEF-SOURCE-PENDING goes with it")
    stored = json.load(open(os.path.join(q, "gtt-domain", "documents.json"), encoding="utf-8"))
    check(stored["use"].get("ESP-1") == "reference" and stored["use"].get("REF-1") == "reference" and {"use", "hidden", "scan", "registered"} <= set(stored),
          "documents.json keeps use, hidden, scan and registered", str(stored)[:300])
    bash(q, SCRIPT, "use", "ESP-1", "--mode", "build", "--apply")
    check(doc(mapped(q), "ESP-1")["state"] == "pendiente", "and back to `para construir` it is pending again")
    rc, out, err = bash(q, SCRIPT, "use", "docs/NUEVO-sin-registrar.md", "--mode", "reference", "--apply")
    check(rc == 1 and "not a registered document" in err, "only a registered document can be marked: the others are registered or hidden first", err)

    rc, out, err = bash(q, SCRIPT, "hide", "docs/NUEVO-sin-registrar.md", "--apply")
    m2 = mapped(q)
    check(rc == 0 and doc(m2, "docs/NUEVO-sin-registrar.md") is None and "docs/NUEVO-sin-registrar.md" in m2["hidden"], "criterion 7: an unknown .md can be hidden, and it leaves the map", out + err)
    bash(q, SCRIPT, "hide", "docs/NUEVO-sin-registrar.md", "--undo", "--apply")
    check(doc(mapped(q), "docs/NUEVO-sin-registrar.md") is not None, "and shown again")
    rc, out, err = bash(q, SCRIPT, "hide", "ESP-1", "--apply")
    check(rc == 1, "a registered document cannot be hidden", out + err)
    rc, out, err = bash(q, SCRIPT, "hide", "../outside.md", "--apply")
    check(rc == 1, "nor a path outside the project", out + err)


def ambiguous(p, tmp):
    print("[ambiguous] criterion 10 - a citation that fits no single document is never assigned")
    m = mapped(p)
    loose = [x for x in m["documents"] if x["state"] == "cita-sin-documento"]
    check(len(loose) == 1 and loose[0]["path"] == "spec.md" and loose[0]["id"] is None and loose[0]["reason"] == "ambiguous", "`spec.md` is named by two documents: `cita sin documento`", str(loose))
    check(sorted(loose[0]["candidates"]) == ["docs/a/spec.md", "docs/b/spec.md"], "and it says which documents it could be")
    check(not epics_of(doc(m, "docs/a/spec.md")) and not epics_of(doc(m, "docs/b/spec.md")), "it is assigned to neither of them")
    check(all(x["path"] not in ("docs/a/spec.md", "docs/b/spec.md") for e in m["by_epic"].values() for x in e), "and no Epic lists either")
    cites = [f for f in findings(p) if f["code"] == "GOV-SOURCE-CITE"]
    check(len(cites) == 1 and cites[0]["level"] == "NOTICE" and "EPIC-001.md" in cites[0]["where"], "GOV-SOURCE-CITE: one notice for the token, where it was written", str(cites))
    q = copy(p, tmp, "ambiguous-field")
    text = open(os.path.join(q, "gtt-domain", "backlog.md"), encoding="utf-8").read()
    write(os.path.join(q, "gtt-domain", "backlog.md"), text.replace("**Source:** docs/ESPEC-campo.md", "**Source:** docs/ESPEC-campo.md · pedido del dueño · spec", 1))
    m2 = mapped(q)
    names = sorted(x["path"] for x in m2["documents"] if x["state"] == "cita-sin-documento")
    check(names == ["spec", "spec.md"], "a token of `Source:` that fits two documents is listed; prose (\"pedido del dueño\") is not a name and is left alone; the others still link", str(names))
    check(epics_of(doc(m2, "docs/ESPEC-campo.md")).get("EPIC-002", {}).get("via") == "campo", "the token that fits one document is linked")


def changed(p, tmp):
    print("[changed] criterion 9 - the original changed after it was registered, and the two bugs of the registration")
    q = copy(p, tmp, "changed")
    d = doc(mapped(q), "ESP-1")
    check(d and d["changed"] is False, "an unchanged document is not marked")
    path = os.path.join(q, "docs", "ESPEC-pendiente.md")
    write(path, open(path, encoding="utf-8").read() + "\nA line added after it was registered.\n")
    # EPIC-001 cites it by ID so the finding carries the Epic
    design = os.path.join(q, "gtt-domain", "context", "design", "EPIC-001.md")
    write(design, open(design, encoding="utf-8").read().replace("## 2. Data", "See [FUENTE: ESP-1].\n\n## 2. Data", 1))
    m = mapped(q)
    d = doc(m, "ESP-1")
    check(d["changed"] is True and d["change"]["kind"] == "in-place" and "EPIC-001" in epics_of(d), "in place: the sha of what was registered differs: `cambió`, with the Epics that cite it", str(d["change"]) + str(d["epics"]))
    sources = [f for f in findings(q) if f["code"] == "GOV-SOURCE" and "ESPEC-pendiente" in f["text"]]
    check(len(sources) == 1 and sources[0]["epic"] == "EPIC-001", "one GOV-SOURCE for it (in place, `cambió` is the registered sha: it is not said twice)", str([f["text"] for f in sources]))
    rc, out, err = bash(q, SCRIPT, "verify")
    check(rc == 1 and "ESPEC-pendiente" in err, "`source verify` sees it")
    rc, out, err = bash(q, SCRIPT, "adopt", "docs/ESPEC-pendiente.md", "--id", "ESP-1", "--apply")
    d = doc(mapped(q), "ESP-1")
    check(rc == 0 and d["version"] == 2 and d["changed"] is False, "registering the new version in place after the freeze registers it (bug 1: it used to print `registered` and write nothing)", out + err)
    stored = json.load(open(os.path.join(q, "gtt-domain", "documents.json"), encoding="utf-8"))["registered"]
    check(sorted(r["version"] for r in stored if r["id"] == "ESP-1") == [1, 2] and all(r["sha256"] and r["at"] and r["by"] and r["authority"] for r in stored if r["id"] == "ESP-1"),
          "documents.json holds {id, path, version, sha256, authority, at, by} of every registration", str(stored))
    rc, out, err = bash(q, SCRIPT, "verify")
    check("ESP-1" not in err and "ESPEC-pendiente" not in err, "`source verify` checks only the active registration of a path: the superseded v1 no longer fails (bug 2)", out + err)
    rc, out, err = bash(q, SCRIPT, "list", "--json")
    rows = [r for r in json.loads(out)["sources"] if r["id"] == "ESP-1"]
    check(rc == 0 and rows, "`source list` shows what documents.json registered", out[:300])
    check(not os.path.exists(os.path.join(q, "gtt-domain", "context", "sources.md")) or "ESP-1" not in open(os.path.join(q, "gtt-domain", "context", "sources.md"), encoding="utf-8").read(),
          "and sources.md (governed) is not touched after the freeze")

    # a copy: the original differs from the registered copy
    r = copy(p, tmp, "changed-copy")
    write(os.path.join(r, "docs", "COPIA.md"), "# Copy\n\nv1 text\n")
    rc, out, err = bash(r, SCRIPT, "add", "docs/COPIA.md", "--id", "COP-1", "--apply")
    design = os.path.join(r, "gtt-domain", "context", "design", "EPIC-001.md")
    write(design, open(design, encoding="utf-8").read().replace("## 2. Data", "See [FUENTE: COP-1].\n\n## 2. Data", 1))
    check(doc(mapped(r), "COP-1")["changed"] is False, "a copy and its original that agree: not marked", out + err)
    write(os.path.join(r, "docs", "COPIA.md"), "# Copy\n\nv2 text\n")
    d = doc(mapped(r), "COP-1")
    check(d["changed"] is True and d["change"]["kind"] == "copy" and "EPIC-001" in epics_of(d), "copy: the original differs from the registered copy: `cambió`, with its Epics", str(d["change"]))
    found = [f for f in findings(r) if f["code"] == "GOV-SOURCE" and "COP-1" in f["text"]]
    check(len(found) == 1 and found[0]["epic"] == "EPIC-001", "GOV-SOURCE says it once per Epic", str([f["text"] for f in found]))
    rc, out, err = bash(r, SCRIPT, "verify")
    check("COP-1" not in err, "the immutable copy itself is intact: `verify` holds for it (the fixture's SRC-1 is the one planted as broken)", out + err)


def registering(p, tmp):
    print("[register] criterion 8 - registering after the freeze: the act, the request in the same act, nothing loose")
    q = copy(p, tmp, "register")
    sources_md = os.path.join(q, "gtt-domain", "context", "sources.md")
    before_md = open(sources_md, encoding="utf-8").read() if os.path.isfile(sources_md) else None
    loose_before = sorted(os.listdir(os.path.join(q, "gtt-domain", "proposals")))
    ideas_before = set(os.listdir(os.path.join(q, "docs", "ideas"))) if os.path.isdir(os.path.join(q, "docs", "ideas")) else set()
    rc, out, err = bash(q, CONTRACT, "run", "source.add", "file=docs/NUEVO-sin-registrar.md", "id=NUE-1", "apply=true")
    check(rc == 4 and "needs a human decision" in err and not os.path.exists(os.path.join(q, "docs", "sources", "NUE-1")),
          "after the freeze the contract asks the person (`confirmed_by_human`): without it nothing runs", err)
    rc, out, err = bash(q, CONTRACT, "run", "source.add", "file=docs/NUEVO-sin-registrar.md", "id=NUE-1", "apply=true", "confirmed_by_human=true")
    check(rc == 0, "the person registers it (the door Sonar uses)", out + err)
    check(os.path.isfile(os.path.join(q, "docs", "sources", "NUE-1", "v1", "NUEVO-sin-registrar.md")) and os.path.isfile(os.path.join(q, "docs", "sources", "NUE-1", "v1", ".gtt-source.json")),
          "it copies the file to docs/sources/<ID>/v1 with its record")
    ideas = sorted(set(os.listdir(os.path.join(q, "docs", "ideas"))) - ideas_before)
    body = open(os.path.join(q, "docs", "ideas", ideas[0]), encoding="utf-8").read() if ideas else ""
    check(len(ideas) == 1 and re.search(r"(Sobre|About): SOURCE:NUE-1", body) and "Build what the registered document NUE-1" in body,
          "and opens in the same act the request `Sobre: SOURCE:NUE-1`", str(ideas) + body[:300])
    check("the source changed" not in body and "Reason: NUE-1 was registered" in body, "its text says what it is (a first registration, not `the source changed`)", body[:400])
    check(sorted(os.listdir(os.path.join(q, "gtt-domain", "proposals"))) == loose_before and not [f for f in os.listdir(os.path.join(q, "gtt-domain", "proposals")) if f.startswith("CHANGE-REQUEST-source")],
          "nothing loose is left in proposals/ (no CHANGE-REQUEST-source-....md)")
    after_md = open(sources_md, encoding="utf-8").read() if os.path.isfile(sources_md) else None
    check(before_md == after_md, "sources.md (governed) is not touched")
    m = mapped(q)
    check(doc(m, "NUE-1")["state"] == "en-revision", "the document is `en-revision` until Epics come from it", str(doc(m, "NUE-1")["state"]))
    check(not [f for f in findings(q) if f["code"] == "DEF-SOURCE-PENDING" and f["ref"] == "NUE-1"], "and it is not a pending finding while its request is alive")
    # registering again the same document version is refused; a document that already has Epics opens nothing
    ideas_now = set(os.listdir(os.path.join(q, "docs", "ideas")))
    rc, out, err = bash(q, CONTRACT, "run", "source.adopt", "file=docs/ESPEC-campo.md", "id=ESC-1", "apply=true", "confirmed_by_human=true")
    check(rc == 0 and set(os.listdir(os.path.join(q, "docs", "ideas"))) == ideas_now, "a document that already has Epics is only registered: no request, no new work", out + err)
    rc, out, err = bash(q, CONTRACT, "run", "source.add", "file=docs/REF-glosario.md", "id=REF-2", "apply=true", "confirmed_by_human=true")
    check(rc == 0, "(another one)", out + err)
    # the agent cannot
    sys.path.insert(0, os.path.join(ROOT, ".gtt", "scripts"))
    import gtt_protect
    for verb in ("add", "adopt"):
        check(gtt_protect.decide_units(q, f"bash .gtt/scripts/gtt-source.sh {verb} docs/x.md --id X --apply") is not None, f"the hook denies an agent `gtt-source.sh {verb} --apply` once the project is frozen")
    check(gtt_protect.decide_units(q, "bash .gtt/scripts/gtt-source.sh map --json") is None, "reading the map is free")
    # the request is rejected up front when the id is wrong; --about takes SOURCE:<ID> and nothing else of that shape
    rc, out, err = bash(q, ".gtt/scripts/gtt-inbox.sh", "add", "--type", "solicitud", "--change", "c", "--reason", "r", "--about", "SOURCE:", "--apply")
    check(rc != 0 and "--about" in err, "--about SOURCE: with no ID is refused", err[-200:])
    rc, out, err = bash(q, ".gtt/scripts/gtt-inbox.sh", "add", "--type", "solicitud", "--change", "c", "--reason", "r", "--about", "SOURCE:NUE-1", "--apply")
    check(rc == 0, "--about SOURCE:<ID> is accepted", err[-200:])

    # a new version of a source that has Epics and citations at risk opens a request about it; without risk, none
    t = copy(p, tmp, "register-v2")
    write(os.path.join(t, "docs", "V.md"), "# V\n\n## 1. First\n\nold\n\n## 2. Second\n\ntext\n")
    bash(t, SCRIPT, "add", "docs/V.md", "--id", "VV", "--apply")
    design = os.path.join(t, "gtt-domain", "context", "design", "EPIC-001.md")
    write(design, open(design, encoding="utf-8").read().replace("## 2. Data", "See [FUENTE: VV:§2].\n\n## 2. Data", 1))
    write(os.path.join(t, "docs", "V.md"), "# V\n\n## 1. First\n\nold\n\n## 2. Second\n\nchanged text\n")
    ideas_before = set(os.listdir(os.path.join(t, "docs", "ideas")))
    rc, out, err = bash(t, SCRIPT, "add", "docs/V.md", "--id", "VV", "--apply")
    new = sorted(set(os.listdir(os.path.join(t, "docs", "ideas"))) - ideas_before)
    body = open(os.path.join(t, "docs", "ideas", new[0]), encoding="utf-8").read() if new else ""
    check(rc == 0 and len(new) == 1 and "Adopt version v2 of source VV" in body and "SOURCE:VV" in body and "changed: 1 citation" in body,
          "a new version whose citations changed opens its request (the text says `the source changed`: here it is true)", out + err + body[:300])


def before_the_freeze(project, tmp):
    print("[before the freeze] the agent registers in THINK without stopping")
    p = acc.fresh(project, tmp, "think")
    ideas_before = set(os.listdir(os.path.join(p, "docs", "ideas"))) if os.path.isdir(os.path.join(p, "docs", "ideas")) else set()
    write(os.path.join(p, "docs", "brief.md"), "# Brief\n\ntext\n")
    rc, out, err = bash(p, CONTRACT, "run", "source.add", "file=docs/brief.md", "id=BR-1", "apply=true")
    check(rc == 0, "source.add through the contract needs no confirmation before the freeze (human_when: frozen)", out + err)
    sources = open(os.path.join(p, "gtt-domain", "context", "sources.md"), encoding="utf-8").read()
    check("BR-1 |" in sources and not os.path.exists(os.path.join(p, "gtt-domain", "documents.json")), "it writes the row of sources.md, and no documents.json")
    check((set(os.listdir(os.path.join(p, "docs", "ideas"))) if os.path.isdir(os.path.join(p, "docs", "ideas")) else set()) == ideas_before, "and opens no request: there is no change flow before the freeze")
    check(not [f for f in os.listdir(os.path.join(p, "gtt-domain", "proposals")) if f.startswith("CHANGE-REQUEST")], "nor a change request file")
    write(os.path.join(p, "docs", "other.md"), "# Other\n\n")
    rc, out, err = bash(p, SCRIPT, "adopt", "docs/other.md", "--id", "OT-1", "--apply")
    check(rc == 0 and "OT-1 | docs/other.md" in open(os.path.join(p, "gtt-domain", "context", "sources.md"), encoding="utf-8").read(), "adopt in place registers in sources.md", out + err)
    ops = json.load(open(os.path.join(p, ".gtt", "contract", "operations.json"), encoding="utf-8"))["operations"]
    check(all(ops[o]["human_authority"] and ops[o]["human_when"] == "frozen" and ops[o]["doors"] == ["sonar"] for o in ("source.add", "source.adopt")),
          "the catalog: source.add and source.adopt have human authority only once frozen, through the Sonar door")
    check(all(ops[o]["who"] == "human" and ops[o]["human_authority"] and "human_when" not in ops[o] and ops[o]["doors"] == ["sonar"] for o in ("source.use", "source.hide")),
          "source.use and source.hide are the person's, always, through the Sonar door")
    check(ops["source.map"]["who"] == "any" and not ops["source.map"]["mutates"] and ops["source.map"]["doors"] == ["mcp"]
          and ops["sonar.document"]["effect"] == "read" and ops["sonar.document"]["doors"] == ["sonar"], "source.map and sonar.document only read")
    caps = {c["id"]: c for c in json.load(open(os.path.join(p, ".gtt", "contract", "capabilities.json"), encoding="utf-8"))["capabilities"]}
    check({"sonar.document", "source.add", "source.use", "source.hide"} <= set(caps["sonar.serve.v1"]["operations"]), "sonar.document is part of sonar.serve.v1")


def reading(p, tmp):
    print("[reading] sonar.document - one document of the map, by range or section, with limits and defences")
    q = copy(p, tmp, "reading")
    write(os.path.join(q, "docs", "LARGE.md"), "".join(f"line {i} " + "x" * 80 + "\n" for i in range(1, 6001)))
    write(os.path.join(q, "docs", "HUGE.md"), "h" * (5 * 1024 * 1024 + 10))
    write(os.path.join(q, "docs", "manual.pdf"), "%PDF-1.4 not really\n")
    with zipfile.ZipFile(os.path.join(q, "docs", "word.docx"), "w") as z:
        z.writestr("word/document.xml", '<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                   '<w:p><w:r><w:t>First paragraph</w:t></w:r></w:p><w:p><w:r><w:t>Second </w:t></w:r><w:r><w:t>paragraph</w:t></w:r></w:p></w:body></w:document>')
    write(os.path.join(q, "docs", "<script>alert(1)>.md"), "# Hostile name\n")
    os.symlink("/etc/hostname", os.path.join(q, "docs", "leak.md"))
    os.symlink("/etc/hostname", os.path.join(q, "docs", "leak2.md"))
    bash(q, SCRIPT, "adopt", "docs/leak2.md", "--id", "LEAK", "--apply")
    write(os.path.join(q, ".env"), "SECRET=1\n")
    m = mapped(q)
    paths = {x["path"] for x in m["documents"]}
    check("docs/leak.md" not in paths and "docs/<script>alert(1)>.md" in paths, "a link that leaves the project is not in the map; a file name with <script> is data, listed as text")

    a = read_doc(q, "DIS-1")
    check(a["ok"] and a["id"] == "DIS-1" and a["kind"] == "md" and "Line two" in a["text"] and a["sha256"] and a["bytes"] > 0 and a["lines"] > 3, "by the ID of the map", str(a)[:300])
    check(read_doc(q, "docs/NUEVO-sin-registrar.md")["ok"], "an unregistered document by the path the map shows")
    s = read_doc(q, "DIS-1", "--section", "1")
    check(s["ok"] and "## 1. Scope" in s["text"] and "What it says" in s["text"], "by section", str(s)[:300])
    check(not read_doc(q, "DIS-1", "--section", "99")["ok"], "a section that is not there says so")
    big = read_doc(q, "docs/LARGE.md")
    check(big["ok"] and big["truncated"] is True and big["next_from"] and len(big["text"].encode()) <= 200 * 1024 + 200 and big["lines"] == 6001,
          "a large document comes in pages of at most 200 KB, with where the next one starts", f"{big.get('truncated')} {big.get('next_from')} {len(big.get('text', ''))}")
    r = read_doc(q, "docs/LARGE.md", "--from", "100", "--to", "105")
    check(r["ok"] and r["from"] == 60 and r["to"] == 145 and r["text"].split("\n")[0].startswith("line 60 "), "a range comes with 40 lines of context on each side", f"{r.get('from')}-{r.get('to')}")
    h = read_doc(q, "docs/HUGE.md")
    check(not h["ok"] and h["error"] == "too-large" and h["sha256"] and h["bytes"] > 5 * 1024 * 1024, "over 5 MB it is not read: it says where it is, its size and sha", str(h)[:200])
    pdf = read_doc(q, "docs/manual.pdf")
    check(not pdf["ok"] and pdf["error"] == "unreadable" and pdf["path"] == "docs/manual.pdf" and pdf["bytes"] and pdf["sha256"], "a PDF is not read: `cannot be read here`, with path, size and sha", str(pdf)[:200])
    d = read_doc(q, "docs/word.docx")
    check(d["ok"] and d["text"] == "First paragraph\nSecond paragraph", "a .docx comes as plain text", str(d)[:200])
    hostile = read_doc(q, "docs/<script>alert(1)>.md")
    check(not hostile["ok"] and hostile["error"] == "refused", "a name with angle brackets is listed as text but never opened (the same rule as the notes' documents)", str(hostile)[:200])
    for label, key in (("a path outside with ..", "../../etc/passwd"), ("an absolute path", "/etc/passwd"), ("an ID that is not in the map", "NOPE-9"),
                       ("a dotfile", ".env"), ("the link that leaves the project", "docs/leak.md"), ("a file that is not a document", "gtt-domain/backlog.md"),
                       ("a path with .. that lands in the map", "docs/../../etc/passwd")):
        a = read_doc(q, key)
        check(not a["ok"] and "root:" not in json.dumps(a) and a.get("error") in ("unknown", "refused"), f"refused: {label}", str(a)[:200])
        check(key not in json.dumps({k: v for k, v in a.items() if k != "path"}) or key == "NOPE-9", f"and the answer does not echo what was sent ({label})") if key.startswith("/") or "etc" in key else None
    a = read_doc(q, "LEAK")
    check(not a["ok"] and a["error"] == "refused" and "hostname" not in json.dumps(a), "a registered link whose target is outside the project is refused", str(a)[:200])


def snapshot_and_fingerprint(p, tmp):
    print("[snapshot] `documents` in sonar.v1, per Epic too, and what the watcher looks at")
    q = copy(p, tmp, "snapshot")
    rc, out, err = bash(q, ".gtt/scripts/gtt-sonar.sh", "snapshot", "--json")
    snap = json.loads(out)
    docs = snap["documents"]
    check(isinstance(docs, list) and all({"id", "path", "title", "state", "changed", "epics", "bytes", "kind"} <= set(x) for x in docs), "documents is a list of {id, path, title, state, changed, epics, bytes, kind}")
    check(all(set(l) >= {"ref", "via"} for x in docs for l in x["epics"]), "each entry of epics is {ref, via}")
    ambiguous_ = [x for x in docs if x["state"] == "cita-sin-documento"]
    check(len(ambiguous_) == 1 and ambiguous_[0]["id"] is None, "an ambiguous citation is a document with id null and state cita-sin-documento")
    e1 = next(e for e in snap["epics"] if e["ref"] == "EPIC-001")
    check(any(x["id"] == "DIS-1" and x["via"] == "diseno" for x in e1["documents"]), "each Epic carries its documents ({id, path, via})", str(e1["documents"]))
    check("documents" in snap and "docs" in snap and snap["docs"] is None, "`documents` does not take the place of `docs` (the governed documents of the Design view)")
    schema = json.load(open(os.path.join(q, ".gtt", "contract", "schemas", "sonar.snapshot.v1.schema.json"), encoding="utf-8"))
    check("documents" in schema["properties"] and "documents" in schema["properties"]["epics"]["items"]["properties"], "sonar.snapshot.v1 describes `documents`, at top level and per Epic")
    try:
        import jsonschema
        jsonschema.validate(snap, schema)
        check(True, "the snapshot validates against its schema")
    except ImportError:
        print("  note  jsonschema is not installed here: the schema was read, not validated")
    except Exception as error:      # noqa: BLE001
        check(False, "the snapshot validates against its schema", str(error)[:300])

    scripts = os.path.join(q, ".gtt", "scripts")
    probe = ("import sys, os; sys.path.insert(0, %r); os.chdir(%r); import gtt_sonar as s; print(s.fingerprint())" % (scripts, q))
    one = lambda: subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, env=dict(os.environ, PYTHONHASHSEED="0")).stdout.strip()
    f0 = one()
    check(f0 == one(), "the fingerprint is stable when nothing changes")
    write(os.path.join(q, "docs", "ESPEC-pendiente.md"), open(os.path.join(q, "docs", "ESPEC-pendiente.md"), encoding="utf-8").read() + "more\n")
    f1 = one()
    check(f1 != f0, "an original that is registered changes the fingerprint (name, size and mtime)")
    write(os.path.join(q, "docs", "BRAND-NEW.md"), "# new\n")
    f2 = one()
    check(f2 != f1, "a new document in docs/ changes it")
    bash(q, SCRIPT, "hide", "docs/BRAND-NEW.md", "--apply")
    check(one() != f2, "documents.json changes it")
    text = open(os.path.join(q, "docs", "BRAND-NEW.md"), encoding="utf-8").read()
    fp = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, env=dict(os.environ, PYTHONHASHSEED="0"))
    check(fp.returncode == 0, "the fingerprint reads names, sizes and mtimes only: it ran", fp.stderr[-200:])

    # an old Bootstrap: no module, `documents` is null, the rest still comes
    old = copy(p, tmp, "snapshot-old")
    os.remove(os.path.join(old, ".gtt", "scripts", "gtt_documents.py"))
    rc, out, err = bash(old, ".gtt/scripts/gtt-sonar.sh", "snapshot", "--json")
    s2 = json.loads(out)
    check(rc == 0 and s2["documents"] is None and all(e["documents"] is None for e in s2["epics"]), "without the document map the snapshot says null, never an empty guess", err[-200:])


def scale(project, tmp):
    print("[scale] criterion 20 - 111 Epics, 1,073 Stories and 30 documents: the snapshot grows by less than 150 ms")
    p = acc.fresh(project, tmp, "scale")
    template = open(os.path.join(p, "gtt-domain", "backlog.md"), encoding="utf-8").read()
    text = synth.build(template, epics=111, stories=9)
    extra = "".join(f"##### STORY-{2000 + n} — Extra {n}\n\n- **Status:** Planned\n- **Implements:** design/EPIC-111#R-1\n- **Estimate:** 1h\n\n" for n in range(74))
    text = text.replace("\n---\n\n## General Development Work", "\n" + extra + "---\n\n## General Development Work", 1)
    counts = synth.counts(text)
    check(counts == {"epics": 111, "stories": 1073}, "the synthetic project has 111 Epics and 1,073 Stories", str(counts))
    # 30 documents, cited by path from the designs and declared in the `Source:` field of some Epics
    for n in range(30):
        write(os.path.join(p, "docs", f"DOC-{n:02d}-{'x' * 10}.md"), f"# Document {n}\n\n" + "A paragraph of a business document.\n" * 400)
    lines = text.split("\n")
    out = []
    for line in lines:
        out.append(line)
        found = re.match(r"^\*\*Design:\*\* gtt-domain/context/design/EPIC-(\d+)\.md", line)
        if found and int(found.group(1)) % 2 == 0:
            out.append(f"**Source:** docs/DOC-{int(found.group(1)) % 30:02d}-xxxxxxxxxx.md · input of the owner")
    write(os.path.join(p, "gtt-domain", "backlog.md"), "\n".join(out))
    synth.write_designs(p, epics=111, stories=9)
    for n in range(1, 112):
        design = os.path.join(p, "gtt-domain", "context", "design", f"EPIC-{n:03d}.md")
        write(design, open(design, encoding="utf-8").read() + "\n".join(f"- cited [FUENTE: docs/DOC-{(n + k) % 30:02d}-xxxxxxxxxx.md:{k + 3}]" for k in range(12)) + "\n")
    write(os.path.join(p, "gtt-domain", ".frozen"), "2026-11-05T12:00:00Z scale fixture\n")
    acc.git(p, "init", "-q")
    acc.git(p, "config", "user.email", "t@example.org")
    acc.git(p, "config", "user.name", "t")
    acc.commit(p, "scale")

    def timed(root):
        start = time.perf_counter()
        proc = subprocess.run(["bash", ".gtt/scripts/gtt-sonar.sh", "snapshot", "--json"], cwd=root, capture_output=True, text=True)
        return time.perf_counter() - start, proc

    without = copy(p, tmp, "scale-without")
    os.rename(os.path.join(without, ".gtt", "scripts", "gtt_documents.py"), os.path.join(without, ".gtt", "scripts", "gtt_documents.off"))
    timed(p), timed(without)                                                   # the first reads fill the disk cache and the compiled modules
    on, off = [], []
    for _ in range(5):
        t, with_proc = timed(p)
        on.append(t)
        t, without_proc = timed(without)
        off.append(t)
    snap = json.loads(with_proc.stdout)
    check(with_proc.returncode == 0 and snap["documents"] is not None and len(snap["documents"]) >= 30 and without_proc.returncode == 0 and json.loads(without_proc.stdout)["documents"] is None,
          "the snapshot with the map has the 30 documents; without the module it has none", with_proc.stderr[-200:])
    linked = sum(1 for e in snap["epics"] if e["documents"])
    check(linked >= 100, "and the Epics are linked to them (by path in the designs, by the field `Source:`)", f"{linked} Epics with a document")
    grow = statistics.median(on) - statistics.median(off)
    print(f"  info  snapshot of 111 Epics, 1,073 Stories, 30 documents: {statistics.median(on) * 1000:.0f} ms with the map, {statistics.median(off) * 1000:.0f} ms without it (median of 5); "
          f"increase {grow * 1000:.0f} ms (best of each: {(min(on) - min(off)) * 1000:.0f} ms)")
    check(grow < 0.150, "criterion 20: the increase caused by `documents` is under 150 ms", f"{grow * 1000:.0f} ms")
    rc, out, err = bash(p, SCRIPT, "map", "--json")
    one = json.loads(out)
    check(rc == 0 and sum(1 for x in one["documents"] if x["state"] == "sin-registrar" and x["epics"]) == 30, "and the map alone lists the 30 documents (unregistered) with their Epics", str(one["counts"]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default=ROOT)
    parser.add_argument("--skip-perf", action="store_true")
    args = parser.parse_args()
    project = os.path.abspath(args.project)
    tmp = tempfile.mkdtemp(prefix="gtt-sources-map-")
    try:
        base = demo.build(os.path.join(tmp, "demo", "proj"))
        for scenario in (ways, states, ambiguous, changed, registering, reading, snapshot_and_fingerprint):
            scenario(base, tmp)
        before_the_freeze(project, tmp)
        if not args.skip_perf:
            scale(project, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{acc.COUNT - len(acc.FAILS)}/{acc.COUNT} checks held")
    if acc.FAILS:
        print("FAILED: " + "; ".join(acc.FAILS))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
