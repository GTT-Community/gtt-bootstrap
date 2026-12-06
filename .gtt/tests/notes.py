#!/usr/bin/env python3
"""GTT notes - the person's own notebook about the development (gtt-notes.sh, Sonar's Notes view).

  N1  a note: one markdown file per topic and a generated index; what was there is never rewritten
  N2  what is refused: a document outside the project, a link out of it, an empty note; nothing is written without --apply
  N3  the files are the person's: written by hand they are topics too; a file GTT did not generate is left alone
  N4  a note starts nothing: not the markdown gate, the index, the work state, the freeze's list, the ids, the sources, the inbox or the notice
  N5  Sonar: the snapshot carries the topics and the documents they name; they enter no figure
  N6  the served page: write a note, send it to the Inbox in two clicks, say why it cannot be saved (needs Chrome and `websockets`)
  N7  the way of a note: note, idea, analysis, story, done - followed by GTT through the Inbox and the backlog, never stored, and drawn

  python3 .gtt/tests/notes.py [--project .] [--keep]
Exit 0 = every check held, 1 = at least one failed.
"""
import argparse
import asyncio
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("GTT_SONAR_NO_WATCH", "1")


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


acc = load("acc", "bootstrap-acceptance.py")
served = load("served", "sonar-served.py")
check, write = acc.check, acc.write
NOTES = ".gtt/scripts/gtt-notes.sh"
DIR = "gtt-domain/notes"


def run(p, *argv, now="2026-11-30T10:00:00Z", stdin=None):
    done = subprocess.run(["bash", *argv], cwd=p, capture_output=True, text=True, encoding="utf-8", errors="replace", input=stdin,
                          env=dict(os.environ, GTT_NOW=now, PYTHONDONTWRITEBYTECODE="1"))
    return done.returncode, done.stdout + done.stderr


def note(p, topic, text, *extra, now="2026-11-30T10:00:00Z", apply=True):
    return run(p, NOTES, "add", "--topic", topic, "--text", text, "--by", "Ana", *extra, *(["--apply"] if apply else []), now=now)


def text(p, *parts):
    path = os.path.join(p, *parts)
    return open(path, "rb").read().decode("utf-8") if os.path.isfile(path) else ""


def rows(p):
    rc, out = run(p, NOTES, "list", "--json")
    return {t["slug"]: t for t in json.loads(out)["topics"]} if rc == 0 else {}


def writing(p):
    print("N1  one file per topic and a generated index")
    write(os.path.join(p, "docs", "processes", "plant.md"), "# Plant process\n\nThe steps.\n")
    rc, out = note(p, "Plant process", "dry", apply=False)
    check(rc == 0 and "dry run" in out and not os.path.exists(os.path.join(p, DIR)), "without --apply nothing is written, not even the folder", out)
    rc, out = note(p, "Plant process", "The development is ready.\nDetails below.", "--doc", "docs/processes/plant.md", "--ref", "EPIC-001")
    topic = text(p, DIR, "plant-process.md")
    check(rc == 0 and topic.startswith("# Plant process\n\n<!-- gtt:notes topic -->\n\n## 2026-11-30 10:00 · Ana\n\nThe development is ready."), "the note is in the topic's file, dated and signed", out + topic)
    check("- Document: [docs/processes/plant.md](../../docs/processes/plant.md)" in topic and "- Reference: EPIC-001" in topic, "with the document as a link that works from the file, and the reference", topic)
    index = text(p, DIR, "INDEX.md")
    check("| [Plant process](plant-process.md) | 2026-11-30 | The development is ready. | [plant.md](../../docs/processes/plant.md) |" in index, "the index: topic, last note, where it stands, documents", index)
    before = topic
    rc, out = note(p, "PLANT  Process", "Second thought with a | bar", now="2026-12-01T09:00:00Z")
    topic = text(p, DIR, "plant-process.md")
    check(rc == 0 and topic.startswith(before) and sorted(os.listdir(os.path.join(p, DIR))) == ["INDEX.md", "plant-process.md"], "the same topic whatever the capitals: appended, and what was there is byte for byte", out)
    index = text(p, DIR, "INDEX.md")
    check("Second thought with a \\| bar" in index and "2026-12-01" in index, "`Where it stands` is the first line of the last note, and a bar does not break the table", index)
    rc, out = note(p, "Plant process", "## A title of mine\ntext\n```\n## inside code, left open", now="2026-12-02T09:00:00Z")
    t = rows(p)["plant-process"]
    check(rc == 0 and len(t["entries"]) == 3 and "### A title of mine" in t["entries"][-1]["text"] and t["entries"][-1]["text"].rstrip().endswith("```"),
          "a title or a code block left open in a note does not split it or swallow the next one", json.dumps(t["entries"][-1])[:300])
    note(p, "Index", "a topic called like the index")
    check(os.path.isfile(os.path.join(p, DIR, "index-notes.md")) and "gtt:notes index" in text(p, DIR, "INDEX.md"), "a topic called `Index` never lands on the index (also where capitals do not count)")
    note(p, "Диспетчер", "a topic in another alphabet")
    note(p, "Диспетчер", "again")
    other = [r for r in rows(p).values() if r["title"] == "Диспетчер"]
    check(len(other) == 1 and len(other[0]["entries"]) == 2, "a topic in another alphabet keeps one file", str(other)[:200])


def refusals(p):
    print("N2  what is refused")
    before = {n: text(p, DIR, n) for n in os.listdir(os.path.join(p, DIR))}
    outside = os.path.join(os.path.dirname(p), "secret.md")
    write(outside, "# secret\n")
    os.symlink(outside, os.path.join(p, "docs", "way-out.md"))
    for label, args in (("a path with ..", ["--doc", "../secret.md"]), ("an absolute path outside", ["--doc", outside]), ("a link that leaves the project", ["--doc", "docs/way-out.md"]),
                        ("a document that does not exist", ["--doc", "docs/nope.md"]), ("something that is not a reference", ["--ref", "$(rm -rf .)"])):
        rc, out = note(p, "Plant process", "x", *args)
        check(rc == 1, f"refused: {label}", out)
    for label, topic, body in (("an empty note", "Plant process", "  \n "), ("no topic", "  ", "x"), ("a note over the limit", "Plant process", "x" * 8001), ("a topic over the limit", "t" * 81, "x")):
        rc, out = note(p, topic, body)
        check(rc == 1, f"refused: {label}", out)
    check({n: text(p, DIR, n) for n in os.listdir(os.path.join(p, DIR))} == before, "and nothing changed")
    away = os.path.join(os.path.dirname(p), "elsewhere")
    os.makedirs(away, exist_ok=True)
    os.symlink(os.path.join(away, "x.md"), os.path.join(p, DIR, "trap.md"))
    write(os.path.join(away, "x.md"), "# trap\n")
    rc, out = note(p, "trap", "x")
    check(text(away, "x.md") == "# trap\n", "a topic file that is a link is never written through", out)
    os.remove(os.path.join(p, DIR, "trap.md"))


def by_hand(p):
    print("N3  the files are the person's")
    write(os.path.join(p, DIR, "ideas-sueltas.md"), "# Loose ideas\n\nSomething I typed myself, see [the plan](../../docs/processes/plant.md).\n")
    t = rows(p).get("ideas-sueltas") or {}
    check(t.get("title") == "Loose ideas" and t.get("summary", "").startswith("Something I typed myself, see the plan") and t.get("documents") == ["docs/processes/plant.md"],
          "a file made by hand is a topic, with its documents", str(t)[:300])
    crlf = "# Windows\r\n\r\nby hand\r\n"
    open(os.path.join(p, DIR, "windows.md"), "wb").write(crlf.encode())
    note(p, "Windows", "second")
    data = text(p, DIR, "windows.md")
    check(data.startswith(crlf) and "\n" not in data.replace("\r\n", ""), "a file with Windows line ends keeps them", repr(data[:120]))
    latin = "# Latin\n\ncañón\n".encode("latin-1")
    open(os.path.join(p, DIR, "latin.md"), "wb").write(latin)
    rc, out = note(p, "latin", "more")
    check(rc == 1 and open(os.path.join(p, DIR, "latin.md"), "rb").read() == latin, "a file that is not UTF-8 is left as it is", out)
    check("latin" not in rows(p), "and it does not stop the reading of the others")
    os.remove(os.path.join(p, DIR, "latin.md"))
    write(os.path.join(p, DIR, "INDEX.md"), "# My own index\n\nkeep me\n")
    rc, out = note(p, "Plant process", "with my own index there", now="2026-12-03T09:00:00Z")
    check(rc == 0 and text(p, DIR, "INDEX.md") == "# My own index\n\nkeep me\n" and "did not generate" in out and "with my own index there" in text(p, DIR, "plant-process.md"),
          "an index GTT did not generate is left alone, it says so, and the note is saved", out)
    os.remove(os.path.join(p, DIR, "INDEX.md"))
    rc, out = run(p, NOTES, "index", "--apply")
    check(rc == 0 and "[Loose ideas](ideas-sueltas.md)" in text(p, DIR, "INDEX.md"), "`index` regenerates it with what was written by hand", out)
    t = rows(p)["plant-process"]
    first = t["entries"][0]
    rc, out = run(p, NOTES, "link", "--topic", "plant-process", "--entry", first["key"], "--idea", "IDEA-007", "--apply")
    after = rows(p)["plant-process"]
    check(rc == 0 and after["entries"][0]["ideas"] == ["IDEA-007"] and after["entries"][0]["text"] == first["text"] and [e["ideas"] for e in after["entries"][1:]] == [[]] * (len(t["entries"]) - 1),
          "the link to an idea lands in that note and in no other", out)
    rc, out = run(p, NOTES, "link", "--topic", "plant-process", "--entry", first["key"], "--idea", "IDEA-008", "--apply")
    check(rc == 3 and "STALE" in out and "IDEA-008" not in text(p, DIR, "plant-process.md"), "a note that changed since it was read is not touched", out)


def starts_nothing(project, tmp):
    print("N4  a note starts nothing")
    p = acc.fresh(project, tmp, "quiet")
    for argv in (["git", "init", "-q"], ["git", "add", "-A"], ["git", "-c", "user.email=t@example.org", "-c", "user.name=t", "commit", "-qm", "base"]):
        subprocess.run(argv, cwd=p, check=True, capture_output=True)

    def facts():
        out = {}
        out["state"] = run(p, ".gtt/scripts/gtt-run-python.sh", ".gtt/scripts/gtt_flow.py", "state")[1]
        out["changed"] = json.loads(run(p, ".gtt/scripts/gtt-run-python.sh", ".gtt/scripts/gtt_flow.py", "review", "--json")[1])["changed"]
        out["markdown"] = run(p, ".gtt/scripts/gtt-check-markdown.sh")[0]
        out["next"] = run(p, ".gtt/scripts/gtt-project.sh", "next-action")[1]
        out["sources"] = run(p, ".gtt/scripts/gtt-run-python.sh", "-c",
                             "import sys,json; sys.path.insert(0,'.gtt/scripts'); import gtt_delivery as d, gtt_project as g; print(json.dumps([d.source_findings(1), {k: sorted(g.occupied_ids(k)) for k in ('ADR', 'PROP', 'GAP')}]))")[1]
        hook = subprocess.run([sys.executable, "-B", ".claude/hooks/pending-watch.py"], cwd=p, capture_output=True, text=True, input=json.dumps({"session_id": "q", "prompt": "hi"}))
        out["notice"] = hook.stdout
        return out

    before = facts()
    note(p, "ADR-901 and PROP-902", "See https://example.org/page (consulted 2020-01-01). ADR-903.")
    write(os.path.join(p, DIR, "hand.md"), "no title, no canonical line, GAP-904\n")
    after = facts()
    check(after["state"] == before["state"], "the work state is the same: no new validation and no checkpoint", f"{before['state']} / {after['state']}")
    check(after["changed"] == before["changed"], "`gtt review` counts no change", str(after["changed"]))
    check(before["markdown"] == 0 and after["markdown"] == 0, "the markdown gate does not ask a note for the canonical line", str(after["markdown"]))
    check(after["next"] == before["next"] and after["notice"] == before["notice"] == "", "no next action and no notice to the agent", after["notice"] + after["next"])
    check('"ADR"' in before["sources"], "(the sources and the taken numbers can be read)", before["sources"][:300])
    check(after["sources"] == before["sources"], "an address or a code written in a note is not a source of the design nor a number taken", after["sources"])
    rc, out = run(p, ".gtt/scripts/gtt-index.sh")
    index = text(p, ".gtt", "index", "artifacts.json") + text(p, ".gtt", "index", "technical-index.json")
    check(rc == 0 and "gtt-domain/notes" not in index, "the technical index never holds a note", out)
    rc, out = run(p, ".gtt/scripts/gtt-validate.sh")
    check(rc == 0, "the project validates with notes in it", out[-600:])
    check(not os.path.isdir(os.path.join(p, "docs", "ideas")) or not [n for n in os.listdir(os.path.join(p, "docs", "ideas")) if n.startswith("IDEA-")], "and no idea was made")


def sonar(project, tmp):
    print("N5  Sonar's snapshot")
    fx = load("sonar_demo", os.path.join("fixtures", "sonar-demo.py"))
    demo = fx.build(os.path.join(tmp, "demo"))

    def snap():
        done = subprocess.run(["bash", ".gtt/scripts/gtt-sonar.sh", "snapshot", "--json", "--docs"], cwd=demo, capture_output=True, text=True)
        return json.loads(done.stdout)

    base = snap()
    check(base["notes"]["topics"] == [] and base["notes"]["dir"] == DIR, "a project with no notes has an empty list", str(base.get("notes"))[:200])
    write(os.path.join(demo, "docs", "processes", "plant.md"), "# Plant process\n\nThe steps.\n")
    write(os.path.join(demo, "docs", ".hidden", "x.md"), "# hidden\n")
    write(os.path.join(demo, ".env"), "KEY=sk-should-not-travel\n")
    note(demo, "Plant process", "Ready <img src=x onerror=alert(1)>", "--doc", "docs/processes/plant.md")
    write(os.path.join(demo, DIR, "sneaky.md"), "# Sneaky\n\n[env](../../.env) [h](../../docs/.hidden/x.md) [out](../../../secret.md)\n")
    now = snap()
    topics = {t["slug"]: t for t in now["notes"]["topics"]}
    check(topics["plant-process"]["entries"][0]["docs"] == [{"path": "docs/processes/plant.md", "exists": True}], "the topics travel with their notes and documents", str(topics.get("plant-process"))[:300])
    docs = {d["path"]: d for d in now["docs"]["items"]}
    check(docs.get("docs/processes/plant.md", {}).get("group") == "note", "the document a note names can be opened in Sonar", str(sorted(docs))[:300])
    check(not [d for d in docs if ".env" in d or "hidden" in d or "secret" in d] and "sk-should-not-travel" not in json.dumps(now), "nothing hidden or outside the project travels, whatever a note links", str(sorted(docs)))
    for key in ("needs_you", "findings", "inbox", "inbox_counts", "summary", "readiness", "awaiting", "next"):
        check(now[key] == base[key], f"a note changes no `{key}`", str(now[key])[:200])
    return demo


def ways(project, tmp):
    print("N7  the way of a note: followed through the Inbox and the backlog, never stored")
    p = acc.fresh(project, tmp, "ways")
    note(p, "Plant", "Weigh before the waybill")
    first = rows(p)["plant"]["entries"][0]

    def snapshot_flows(slug="plant"):
        done = subprocess.run([sys.executable, "-B", "-c", "import sys,json; sys.path.insert(0,'.gtt/scripts'); import gtt_notes as n; print(json.dumps(n.snapshot()))"], cwd=p, capture_output=True, text=True)
        topic = next(t for t in json.loads(done.stdout)["topics"] if t["slug"] == slug)
        return [e["flows"] for e in topic["entries"]]

    def way():
        f = snapshot_flows()[-1]
        return f[0] if f else None

    check(snapshot_flows() == [[]], "a note that was not sent has no way: it is just a note")
    rc, out = run(p, ".gtt/scripts/gtt-inbox.sh", "add", "Plant: weigh before the waybill", "--apply")
    run(p, NOTES, "link", "--topic", "plant", "--entry", first["key"], "--idea", "IDEA-001", "--apply")
    f = way()
    check((f["step"], f["state"], f["turn"]) == ("idea", "waiting_triage", "agent"), "sent: it is an idea and the agent has not taken it", str(f))
    before = text(p, DIR, "plant.md")
    backlog = os.path.join(p, "gtt-domain", "backlog.md")
    base = text(p, "gtt-domain", "backlog.md")

    def stories(*statuses):
        block = "".join(f"\n##### STORY-{n:03d} — weigh {n}\n- **Status:** {st}\n- **Origin:** IDEA-001\n" for n, st in enumerate(statuses, 901))
        write(backlog, base + "\n## Epics\n\n### EPIC-900 — Plant\n\n**Status:** In Progress\n**Goal:** g\n**Approved:** Ana - 2026-11-30\n\n#### Stories\n" + block)

    stories("Planned", "Planned")
    rc, out = run(p, ".gtt/scripts/gtt-inbox.sh", "triage", "IDEA-001", "--result", "work", "--to", "STORY-901", "--apply")
    f = way()
    check(rc == 0 and (f["step"], f["state"], f["turn"]) == ("story", "planned", "agent") and f["stories"] == {"total": 2, "done": 0, "in_progress": 0, "blocked": 0} and "STORY-901" in f["refs"],
          "the agent made Stories of it: it is in the queue, with its Stories counted and named", out + str(f))
    stories("Done", "In Progress")
    f = way()
    check((f["step"], f["state"], f["turn"]) == ("story", "in_progress", "agent") and f["stories"]["done"] == 1, "a Story in progress: the agent is building it", str(f))
    stories("Done", "Blocked")
    f = way()
    check((f["step"], f["state"]) == ("story", "blocked"), "what is left is blocked: it says so", str(f))
    stories("Done", "Done")
    f = way()
    check((f["step"], f["state"], f["turn"]) == ("done", "done", "none") and f["stories"]["done"] == 2, "every Story done: the agent's work is finished", str(f))
    stories("Done", "Cancelled")
    check(way()["state"] == "done", "a cancelled Story is not left to finish")
    stories("Cancelled", "Cancelled")
    check(way()["state"] != "done", "with everything cancelled nothing is called finished", str(way()))
    check(text(p, DIR, "plant.md") == before, "the way is never written in the note: it keeps only the link")

    write(backlog, base)
    note(p, "Redis", "Sessions in Redis?")
    prop = acc.accepted_prop(p, idea_text="Sessions in Redis")
    done = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0,'.gtt/scripts'); import gtt_inbox as i; print(i.entry(sys.argv[1], i.contract())['origin'])", prop], cwd=p, capture_output=True, text=True)
    idea = done.stdout.strip()
    run(p, NOTES, "link", "--topic", "redis", "--entry", rows(p)["redis"]["entries"][0]["key"], "--idea", idea, "--apply")
    f = snapshot_flows("redis")[0][0]
    check((f["step"], f["state"], f["turn"]) == ("analysis", "preparing", "agent") and f["refs"][0] == prop, "by the real route: the proposal the human accepted is in analysis, the agent's move", str(f))

    print("     every other state, from the facts that decide it")
    sys.path.insert(0, os.path.join(p, ".gtt", "scripts"))
    notes_engine = load("gtt_notes_under_test", os.path.join("..", "scripts", "gtt_notes.py"))

    class Inbox:
        @staticmethod
        def triage_info(value, _c):
            return {"result": value}

    class Reconcile:
        @staticmethod
        def outputs_of(entry, stories_, epics_):
            return [x for x in stories_ + epics_ if x["origin"] == entry["ref"]]

    def entry(ref, stage, kind="IDEA", origin=None, trail=()):
        return {"ref": ref, "stage": stage, "kind": kind, "origin": origin, "number": int(ref[-3:]), "trail": [{"key": k, "value": v} for k, v in trail]}

    def judge(entries, stories_=(), epics_=()):
        ctx = {"ic": {"labels": {"en": {"phrase": {"done": "done"}}}}, "inbox": Inbox, "reconcile": Reconcile, "by_ref": {e["ref"]: e for e in entries},
               "entries": list(entries), "stories": list(stories_), "epics": list(epics_)}
        f = notes_engine.flow("IDEA-001", ctx)
        return (f["step"], f["state"], f["turn"])

    prop = lambda stage, n=1, trail=(): entry(f"PROP-{n:03d}", stage, "PROP", "IDEA-001", trail)
    sent = entry("IDEA-001", "review")
    for label, entries, want in (
            ("the agent asked a question", [entry("IDEA-001", "new", trail=[("triage", "ask")])], ("analysis", "question", "you")),
            ("a proposal waits for the person", [sent, prop("review")], ("analysis", "review", "you")),
            ("a package waits to be ratified", [sent, prop("ratify")], ("analysis", "ratify", "you")),
            ("ratified, with no Story yet", [sent, prop("work")], ("story", "to_write", "agent")),
            ("parked", [sent, prop("parked")], ("analysis", "parked", "none")),
            ("discarded before any proposal", [entry("IDEA-001", "rejected")], ("idea", "rejected", "none")),
            ("already covered", [entry("IDEA-001", "closed", trail=[("triage", "covered")])], ("analysis", "covered", "none")),
            ("incorporated into the design", [entry("IDEA-001", "closed", trail=[("triage", "incorporated")])], ("analysis", "incorporated", "none")),
            ("closed as finished", [entry("IDEA-001", "closed", trail=[("closed", "done")])], ("done", "done", "none")),
            ("closed with no work", [entry("IDEA-001", "closed", trail=[("closed", "replaced")])], ("analysis", "closed", "none")),
            ("the last proposal speaks, not the one it replaced", [sent, prop("closed", 1), prop("ratify", 2)], ("analysis", "ratify", "you")),
            ("the idea is gone", [], ("idea", "missing", "none"))):
        got = judge(entries)
        check(got == want, f"{label}: {want}", str(got))
    waiting = judge([sent, prop("work")], epics_=[{"id": "EPIC-901", "status": "Proposed", "origin": "PROP-001"}])
    check(waiting == ("story", "approve", "you"), "a new Epic waits for the person's approval", str(waiting))
    through = judge([sent, prop("work")], epics_=[{"id": "EPIC-901", "status": "In Progress", "origin": "PROP-001"}],
                    stories_=[{"id": "STORY-901", "status": "Done", "origin": None, "epic": "EPIC-901"}])
    check(through == ("done", "done", "none"), "the Stories of its Epic count even if they do not cite it themselves", str(through))


def chrome_path():
    return shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")


async def drive(chrome, port, snapshot):
    page = served.Page(chrome, f"http://127.0.0.1:{port}/#/view=notes")
    state = served.State
    try:
        await page.connect()
        await asyncio.sleep(2.5)
        await page.ev(served.JS)
        seen = await page.ev("window.__text()")
        check("Plant process" in seen and "save note" in seen and "notes" in seen.lower(), "the served page has the Notes tab, the form and the topics", seen[:300])
        await page.ev("window.__click('save note')")
        await asyncio.sleep(0.5)
        check(state.acts == [] and "write the note first" in await page.ev("window.__text()"), "with nothing written, nothing is sent and it says what is missing")
        check(await page.ev("document.querySelectorAll('.noteform input, .noteform textarea').length") == 2, "the form has two boxes only: the note and the topic")
        check(await page.ev("[...document.querySelectorAll('.noteform input, .noteform textarea')].every(e => e.autocomplete === 'off')"), "the browser is told not to fill them from other forms")
        check("Document" not in seen and "Epic or Story" not in seen, "no box asks for a path or a code")
        await page.ev("window.__setv('note-text', 'From the page')")
        state.respond = (400, {"error": "gtt-notes: the note is empty."})
        await page.ev("window.__click('save note')")
        await asyncio.sleep(1)
        kept = await page.ev("document.getElementById('note-text').value")
        check("the note is empty" in await page.ev("window.__text()") and kept == "From the page", "a refusal is said in plain words and what was typed stays", str(kept))
        state.respond = (403, {"error": "this operation is not available from the page: notes.add"})
        await page.ev("window.__click('save note')")
        await asyncio.sleep(1)
        check("gtt upgrade" in await page.ev("window.__text()"), "a gtt that cannot save notes yet says how to get one that can")
        state.respond = (200, {"ok": True})
        state.acts.clear()
        await page.ev("window.__click('save note')")
        await asyncio.sleep(1.2)
        got = state.acts[0]["body"] if state.acts else {}
        check(got.get("op") == "notes.add" and got.get("args") == {"topic": "General", "text": "From the page", "doc": "", "ref": ""}, "with no topic typed, it is saved under General", str(got)[:300])
        check("Saved under" in await page.ev("window.__text()") and await page.ev("document.querySelector('.notesaid.ok') !== null"), "it says, in green, that it was saved and where")
        check(await page.ev("document.getElementById('note-text').value") == "", "the note box is cleared for the next one")
        await page.ev("window.__setv('note-text', 'Repainted while saving')")
        state.acts.clear()
        await page.ev("document.getElementById('note-save').click(); render(); 1")      # the page repaints before the answer comes back
        await asyncio.sleep(1.2)
        check(await page.ev("document.getElementById('note-text').value") == "" and await page.ev("document.querySelector('.notesaid.ok') !== null")
              and "Saved under" in await page.ev("window.__text()"), "a repaint while it saves does not hide the result: the box is cleared and it says saved")
        await page.ev("window.__setv('note-topic', 'Plant process'); window.__setv('note-text', 'Second, with the keyboard')")
        state.acts.clear()
        await page.ev("document.getElementById('note-text').dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', ctrlKey: true, bubbles: true})); 1")
        await asyncio.sleep(1.2)
        got = state.acts[0]["body"] if state.acts else {}
        check(got.get("args", {}).get("topic") == "Plant process" and got.get("args", {}).get("text") == "Second, with the keyboard", "Ctrl+Enter saves too, under the topic typed", str(got)[:300])
        await page.ev("location.hash = '#/view=notes&note=plant-process'")
        await asyncio.sleep(0.8)
        check(await page.ev("document.querySelectorAll('.noteentry img').length") == 0 and "<img src=x" in await page.ev("window.__text()"), "what a note says is painted as text, never as markup")
        check(await page.ev("!!document.querySelector('.noteentry a.where[href*=\"doc=docs%2Fprocesses%2Fplant.md\"]')"), "its document is a link that opens it")
        check(await page.ev("document.querySelectorAll('.flowmap .flowstop').length") == 5 and await page.ev("document.querySelectorAll('.noteentry ol.nflow').length") >= 1
              and "just a note" in await page.ev("window.__text()"), "the way is drawn: five steps on top and on each note, and a note not sent says it is just a note")
        here = await page.ev("document.querySelector('.noteentry ol.nflow li[aria-current=step]').textContent")
        check("Note" in (here or ""), "and it stands on `Note`", str(here))
        await page.ev("document.querySelectorAll('.flowstop')[1].click(); 1")
        await asyncio.sleep(0.8)
        check("No note is in" in await page.ev("window.__text()"), "a step with no notes says so")
        await page.ev("document.querySelectorAll('.flowstop')[1].click(); 1")
        await asyncio.sleep(0.8)
        state.acts.clear()
        state.respond = (200, {"ok": True, "output": "gtt-inbox: created docs/ideas/IDEA-005.md"})
        await page.ev("window.__click('Send to the Inbox')")
        await asyncio.sleep(0.6)
        check(state.acts == [], "the first click sends nothing: it asks to confirm")
        await page.ev("window.__click('confirm: create the idea')")
        await asyncio.sleep(1.5)
        ops = [a["body"] for a in state.acts]
        entry = next(t for t in snapshot["notes"]["topics"] if t["slug"] == "plant-process")["entries"][0]
        check([o["op"] for o in ops] == ["inbox.add", "notes.link"] and ops[0]["args"]["text"].startswith("Plant process: Ready") and "docs/processes/plant.md" in ops[0]["args"]["text"]
              and ops[1]["args"] == {"topic": "plant-process", "entry": entry["key"], "idea": "IDEA-005"}, "the second one makes the idea through the Inbox's own operation, then writes the link in the note", str(ops)[:400])
    finally:
        await page.close()


def served_page(demo, tmp):
    print("N6  the served page")
    chrome = chrome_path()
    try:
        import websockets  # noqa: F401
    except ImportError:
        chrome = None
    if not chrome:
        print("  skip  no Chrome or no `websockets`")
        return
    env = dict(os.environ, GTT_SONAR_MODE="served")
    out = subprocess.run(["bash", ".gtt/scripts/gtt-sonar.sh", "snapshot", "--json", "--docs"], cwd=demo, capture_output=True, text=True, env=env).stdout
    write(os.path.join(tmp, "served.json"), out)
    html = os.path.join(tmp, "served.html")
    done = subprocess.run(["bash", ".gtt/scripts/gtt-sonar.sh", "render", "--served", "--out", html, os.path.join(tmp, "served.json")], cwd=demo, capture_output=True, text=True)
    check(done.returncode == 0 and os.path.isfile(html), "the served page is drawn", done.stderr[-300:])
    served.State.page_html = open(html, encoding="utf-8").read()
    served.State.snapshot = json.loads(out)
    served.State.acts, served.State.respond, served.State.version = [], (200, {"ok": True}), 1
    port = served.free_port()
    server = HTTPServer(("127.0.0.1", port), served.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        asyncio.run(drive(chrome, port, served.State.snapshot))
    finally:
        server.shutdown()
    static = os.path.join(tmp, "static.html")
    subprocess.run(["bash", ".gtt/scripts/gtt-sonar.sh", "render", "--out", static, os.path.join(tmp, "served.json")], cwd=demo, capture_output=True, text=True)
    dom = subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=3000", "--dump-dom", f"file://{static}#/view=notes"], capture_output=True, text=True).stdout
    body = dom.split('id="app"', 1)[-1].split("<script", 1)[0]
    check("Plant process" in body and 'id="note-text"' not in body and "Send to the Inbox" not in body and "open the editable one" in body, "the read only page shows the notes, offers no form and says how to write", body[:200])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default=os.path.join(HERE, "..", ".."))
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()
    proj = os.path.abspath(args.project)
    tmp = tempfile.mkdtemp(prefix="gtt-notes-")
    try:
        p = acc.fresh(proj, tmp, "writing")
        writing(p)
        refusals(p)
        by_hand(p)
        starts_nothing(proj, tmp)
        ways(proj, tmp)
        demo = sonar(proj, tmp)
        served_page(demo, tmp)
    finally:
        if args.keep:
            print("kept:", tmp)
        else:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{acc.COUNT + served.COUNT - len(acc.FAILS) - len(served.FAILS)}/{acc.COUNT + served.COUNT} checks held")
    if acc.FAILS or served.FAILS:
        print("FAILED:", "; ".join(acc.FAILS + served.FAILS))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
