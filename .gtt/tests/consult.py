#!/usr/bin/env python3
"""The consultation thread: the questions that need thinking go to ONE conversation in Claude web (gtt-consult.sh, Sonar's top bar).

  C1  the URL of the thread: only a Claude web conversation or project, cleaned; anything else is refused
  C2  the first message: summaries with their anchors, within the size a link can carry, the mandatory parts always, no provenance noise
  C3  the batch: each open question with its options and the proposal behind a review, the design changes since the last answer, the answer block
  C4  the thread is registered, forgotten and taken as up to date; what changed is what the person has not seen
  C5  the answer block the person pastes is read and recorded, always in their words, and the question is answered
  C6  Sonar: the bar is at the top of EVERY view, with the first message when there is no thread and the thread when there is; each question points to it
  C7  an open gap carries what the person needs to decide it (scope, design lines, Stories) and Sonar shows it as a card: what it asks, the context, Claude
  C8  every view says what it is, what it is for and how it is used; the Inbox says what each stage is and what is yours; the session line names the thread
  C10 what the person did and the agent has not taken yet is shown; the thread's reply is read by the page
  C9  the thread is registered once and remembered for good: a wiped .gtt/local, a clone or a worktree do not ask for it again

  python3 .gtt/tests/consult.py [--project .] [--keep]
Exit 0 = every check held, 1 = at least one failed.
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
PLAIN_CONTEXT = "A decision for the person who was not in the session: what is being decided and what it unblocks."

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("acc", os.path.join(HERE, "bootstrap-acceptance.py"))
acc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acc)
write, bash = acc.write, acc.bash
CANON = "> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md"
THREAD = "https://claude.ai/chat/0b6e1f2a-4c3d-4e5f-8a9b-1c2d3e4f5a6b"


def check(label, cond, detail=""):
    assert isinstance(label, str), "check(label, condition): the label comes first"
    acc.check(bool(cond), label, detail)


def script(p, *args, stdin=None):
    done = subprocess.run(["bash", ".gtt/scripts/gtt-consult.sh", *args], cwd=p, capture_output=True, text=True, input=stdin)
    return done.returncode, done.stdout, done.stderr


def build_project(project, tmp, name):
    p = acc.fresh(project, tmp, name)
    ctx = os.path.join(p, "gtt-domain", "context")
    write(os.path.join(ctx, "solution-vision.md"), f"# Solution vision\n\n{CANON}\n\n## Problem\n\nFarm data lives in spreadsheets and chats, so nobody sees a field from the soil to the market. "
          "[FUENTE: MAE:L148] More text that goes on.\n\n## Users\n\nProducers without a digital tool; voice capture in the field is the hook.\n")
    write(os.path.join(ctx, "architecture.md"), f"# Architecture\n\n{CANON}\n\n## Architectural style\n\nModular monolith: a core plus plug-in modules.\n\n## Integration strategy\n\n"
          "Asynchronous events through an outbox, delivered at least once.\n")
    write(os.path.join(ctx, "constraints.md"), f"# Constraints\n\n{CANON}\n\n## Platform\n\nSelf-hosted server in Chile, no cloud.\n")
    write(os.path.join(ctx, "stack.md"), f"# Stack\n\n{CANON}\n\n| Layer | Choice |\n|---|---|\n| Language | Strict TypeScript |\n| Datastore | PostgreSQL with PostGIS |\n")
    write(os.path.join(ctx, "glossary.md"), f"# Glossary\n\n{CANON}\n\n- **Cuartel**: a block of a field planted with one variety.\n- **Predio**: a farm.\n")
    write(os.path.join(p, "gtt-domain", "adr", "ADR-002-modular-monolith.md"), f"# ADR-002 — Modular monolith\n\n{CANON}\n\n- Status: Accepted\n\n## Decision\n\nOne deployable.\n")
    return p


def open_questions(p):
    """An ASK and a REV, both open: the two kinds of question the thread takes."""
    rc, o, e = bash(p, ".gtt/scripts/gtt-pending.sh", "ask", "--type", "product", "--header", "Billing", "--question", "Do we bill by field or by farm?",
                    "--context", PLAIN_CONTEXT, "--why", "It decides the data model of the invoices.", "--option", "By field | One invoice line per field.",
                    "--option", "By farm | One line per farm.", "--recommended", "2", "--blocks", "STORY-001", "--apply")
    ok_ask = rc == 0
    write(os.path.join(p, "gtt-domain", "proposals", "drafts", "redis.md"),
          f"Proposed Context Change\n\n{CANON}\nIn plain words: the team wants this change so the project and the people who read it speak the same words.\nFile: gtt-domain/context/glossary.md\nCurrent statement: a farm is a predio\nSuggested change: add the term sector\nReason: the field team says sector\nImpact: low\nRisk: low\n")
    rc, o, e = bash(p, ".gtt/scripts/gtt-inbox.sh", "add", "Add the term sector", "--apply")
    idea = re.search(r"IDEA-\d+", o).group(0)
    rc, o, e = bash(p, ".gtt/scripts/gtt-inbox.sh", "propose", "--file", "gtt-domain/proposals/drafts/redis.md", "--level", "spec", "--form", "2",
                    "--origin", idea, "--slug", "sector", "--apply")
    return ok_ask and rc == 0 and "REV-" in o, re.search(r"proposals/(PROP-\d+)", o).group(1) if rc == 0 else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default=".")
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()
    project = os.path.abspath(args.project)
    tmp = tempfile.mkdtemp(prefix="gtt-consult-")
    here = os.getcwd()
    try:
        # C1 ----------------------------------------------------------------------------------------------------
        print("C1  the URL of the thread")
        p = build_project(project, tmp, "thread")
        os.chdir(p)
        sys.path.insert(0, os.path.join(p, ".gtt", "scripts"))
        import gtt_consult
        good = {THREAD: THREAD, THREAD + "/": THREAD, THREAD + "?utm=x#frag": THREAD, "https://claude.ai/project/0b6e1f2a-4c3d-4e5f": "https://claude.ai/project/0b6e1f2a-4c3d-4e5f"}
        for given, want in good.items():
            check(f"{given[:60]} -> a clean thread URL", gtt_consult.thread_url(given) == want, str(gtt_consult.thread_url(given)))
        for bad in ("http://claude.ai/chat/0b6e1f2a-4c3d", "https://evil.example/chat/0b6e1f2a-4c3d", "https://claude.ai.evil.com/chat/0b6e1f2a-4c3d",
                    "https://claude.ai/new", "https://claude.ai/chat/", "javascript:alert(1)", "", "claude://claude.ai/chat/0b6e1f2a-4c3d"):
            check(f"refused: {bad[:50] or '(empty)'}", gtt_consult.thread_url(bad) is None)
        rc, out, err = script(p, "set", "https://evil.example/chat/0b6e1f2a-4c3d")
        check("`set` of something that is not a Claude conversation saves nothing", rc == 1 and not os.path.exists(os.path.join(p, ".gtt", "local", "consult.json")), out + err)

        # C2 ----------------------------------------------------------------------------------------------------
        print("C2  the first message")
        sd = gtt_consult.seed()
        text = sd["text"]
        check("it holds a summary per document, each with its anchor (file#section)", "solution-vision.md#problem" in text and "architecture.md#integration-strategy" in text, text[:300])
        check("the stack, the glossary and the decisions are in it", "Strict TypeScript" in text and "Cuartel" in text and "ADR-002" in text and "Modular monolith" in text)
        check("the provenance tags are the design's bookkeeping and stay out", "[FUENTE" not in text and "MAE:L148" not in text)
        check("it tells Claude how to work here and how to answer GTT", "You cannot see the repository" in text and "Respuesta para GTT:" in text)
        check("it fits what a link to Claude Desktop can carry", sd["chars"] <= 12000 and sd["desktop_ok"] is True, str(sd["chars"]))
        gtt_consult.contract()["seed"]["max_chars"] = 2500
        small = gtt_consult.seed()
        check("under a small budget the mandatory parts stay and what does not fit is named as left out",
              small["chars"] <= 2700 and "Respuesta para GTT:" in small["text"] and "Left out for size" in small["text"] and small["omitted"], str(small["chars"]) + str(small["omitted"]))
        gtt_consult.contract()["seed"]["max_chars"] = 12000
        write(os.path.join(p, ".gtt", "methodology.json"), json.dumps({"language": "es"}))
        es = gtt_consult.seed()["text"]
        check("in Spanish when the project speaks it", "Hilo de consulta de GTT" in es and "No ves el repositorio" in es)
        os.remove(os.path.join(p, ".gtt", "methodology.json"))

        # C3 ----------------------------------------------------------------------------------------------------
        print("C3  the batch of open questions")
        none, refs = gtt_consult.batch()
        check("with nothing open there is no batch", none is None and refs == [])
        opened, prop = open_questions(p)
        check("(an ASK and a REV are open)", opened and prop, str(prop))
        text, refs = gtt_consult.batch()
        check("both questions are in the batch", len(refs) == 2 and any(r.startswith("ASK-") for r in refs) and any(r.startswith("REV-") for r in refs), str(refs))
        check("each carries its options and its way of answering", "By field" in text and "By farm" in text and re.search(r"Answer with: `\d+: <option number or short answer>`", text), text[:600])
        check("a review carries the proposal behind it, so the person can judge it without the repository", "Context of the proposal:" in text and "add the term sector" in text, text[-900:])
        check("it ends with the block the person pastes back", text.rstrip().endswith("Yo lo pego en mi agente") is False and "Respuesta para GTT:" in text)
        only, ones = gtt_consult.batch(refs[0])
        check("one question can be asked alone", ones == [refs[0]] and only.count("### ") == 1, str(ones))
        rc, out, err = script(p, "batch", "--json")
        check("the batch is available as JSON for Sonar and agents", rc == 0 and json.loads(out)["refs"] == refs, out[:200])

        # C4 ----------------------------------------------------------------------------------------------------
        print("C4  the thread, and what the person has not seen")
        check("with no baseline nothing is said to have changed", gtt_consult.changes() == [])
        rc, out, err = script(p, "set", THREAD)
        check("a Claude conversation is registered", rc == 0 and "registered" in out, out + err)
        st = json.load(open(os.path.join(p, ".gtt", "local", "consult.json"), encoding="utf-8"))
        check("it lives in the person's own state (never committed)", st["thread"]["url"] == THREAD and ".gtt/local" in gtt_consult.contract()["state_file"])
        check("registering it takes the thread as up to date with today's design", gtt_consult.changes() == [])
        write(os.path.join(p, "gtt-domain", "context", "constraints.md"), open(os.path.join(p, "gtt-domain", "context", "constraints.md"), encoding="utf-8").read() + "\n## Budget\n\nA ceiling per month.\n")
        write(os.path.join(p, "gtt-domain", "adr", "ADR-003-events.md"), f"# ADR-003 — Events\n\n{CANON}\n\n- Status: Accepted\n")
        ch = gtt_consult.changes()
        kinds = {c["path"]: c["kind"] for c in ch}
        check("what the design did since is listed: a document changed, an ADR new", kinds.get("gtt-domain/context/constraints.md") == "changed" and kinds.get("gtt-domain/adr/ADR-003-events.md") == "added", str(kinds))
        text, refs = gtt_consult.batch()
        check("the next batch says it before the questions", text.index("What changed in the design") < text.index("### ") and "ADR-003" in text and "constraints.md" in text)
        rc, out, err = script(p, "seen")
        check("`seen` takes the thread as up to date again", rc == 0 and gtt_consult.changes() == [])
        rc, out, err = script(p, "status")
        check("status says where things stand", THREAD in out and "2 open question" in out, out)
        rc, out, err = script(p, "clear")
        check("clearing forgets the thread and keeps the baseline", rc == 0 and "thread" not in json.load(open(os.path.join(p, ".gtt", "local", "consult.json"), encoding="utf-8")))

        # C5 ----------------------------------------------------------------------------------------------------
        print("C5  the answer block")
        text, refs = gtt_consult.batch()
        numbers = [int(re.search(r"(\d+)$", r).group(1)) for r in refs]
        asked = next(int(re.search(r"(\d+)$", r).group(1)) for r in refs if r.startswith("ASK-"))
        reviewed = next(int(re.search(r"(\d+)$", r).group(1)) for r in refs if r.startswith("REV-"))
        pasted = f"Claude says: both are fine.\n\nRespuesta para GTT:\n{asked}: 2\n{reviewed}: 1\n"
        rows = gtt_consult.parse_answers(pasted)
        check("the block is read: the number and the answer of each line", [(n, a) for n, a, _ in rows] == [(asked, "2"), (reviewed, "1")], str(rows))
        check("a conversation without the block is not read as one", gtt_consult.parse_answers("we should do 3: it depends\nyes") == [])
        rc, out, err = script(p, "answers", "--text", pasted)
        check("without --apply it only says what it would do, and gives the person's own command for each valid answer",
              "dry run" in out and f"gtt answer {asked} 2" in out and f"gtt answer {reviewed} 1" in out, out + err)
        rc, out, err = script(p, "answers", "--text", f"Respuesta para GTT:\n{reviewed}: 9")
        check("a dry run checks the answer against the question: option 9 of a review with four is refused", rc == 1 and "options 1 to" in out, out + err)
        # The agent records the human's words: the hook keeps their last messages; the quote must be in them.
        import gtt_pending
        c = gtt_pending.contract()
        gtt_pending.store_prompt(pasted, c)
        rc, out, err = script(p, "answers", "--text", pasted, "--apply")
        events = {int(e["number"]): e for e in gtt_pending.events(c)}
        check("applied, each answer is recorded and the question is answered", rc == 0 and events[asked]["answered"] and events[reviewed]["answered"], out + err)
        check("the answered questions are no longer open", gtt_consult.batch()[0] is None)
        rc, out, err = script(p, "answers", "--text", "Respuesta para GTT:\\n99: 1")
        check("a block whose line breaks come as the text `\\n` (how an operation argument carries it) is read the same",
              rc == 1 and "99" in out and "no open question" in out, out + err)
        rc, out, err = script(p, "answers", "--text", "no block here")
        check("text with no answer lines is refused with the format", rc == 1 and "13: 1" in err, out + err)
        rc, out, err = script(p, "answers", "--text", "Respuesta para GTT:\n99: 1", "--apply")
        check("an answer to a question that is not open is refused, never invented", rc == 1 and "no open question" in out, out + err)
        os.chdir(here)

        # C7 ----------------------------------------------------------------------------------------------------
        print("C7  an open gap: what it asks, its context, a way to think it through in Claude")
        os.chdir(here)
        fx = importlib.util.spec_from_file_location("sonar_demo", os.path.join(HERE, "fixtures", "sonar-demo.py"))
        sonar_demo = importlib.util.module_from_spec(fx)
        fx.loader.exec_module(sonar_demo)
        demo = sonar_demo.build(os.path.join(tmp, "gapdemo"))
        with open(os.path.join(demo, "gtt-domain", "context", "design", "EPIC-001.md"), "a", encoding="utf-8") as handle:
            handle.write("\n- [VAC\u00cdO: GAP-004] The queue storage (Postgres or Redis) is undecided. [FUENTE: KER:L10]\n")
        os.chdir(demo)
        d = gtt_consult.data()
        g = (d.get("gaps") or {}).get("GAP-004") or {}
        check("the open gap is in the consultation with its topic and scope", g.get("topic") == "queue storage" and "STORY-005" in (g.get("scope") or ""), str(g))
        check("it carries the line of the design that declares it open, with its file and line, and no provenance tag",
              any(x["path"].endswith("EPIC-001.md") and re.match(r"EPIC-001\.md:\d+$", x["where"]) and "undecided" in x["text"] and "FUENTE" not in x["text"] for x in g.get("design", [])), str(g.get("design")))
        check("it names the Story that cites it, not a copy of it", g.get("stories") == ["STORY-005"], str(g.get("stories")))
        check("the words of the message come from the contract, once", "{gap}" in d["gap_texts"].get("gap_answer", "") and "gap_open" in d["gap_texts"], str(list(d.get("gap_texts", {}))))
        check("a gap adds no copy of its message to `items` (a project can have hundreds)", "GAP-004" not in d["items"], str(list(d["items"])))
        import gtt_findings
        gf = next((f for f in gtt_findings.report()["findings"] if f["code"] == "GOV-GAP" and f["ref"] == "GAP-004"), None)
        ask = ((gf or {}).get("fix") or {}).get("ask") or ""
        check("the finding of a gap says in plain words what is asked of the person", bool(gf) and ("one line" in ask or "una línea" in ask), str(gf))
        # A project can have hundreds of gaps and of Stories: each Story and each design is read once per reading, and an id is matched whole.
        many = [{"id": f"STORY-{n:03d}", "fields": {"Done when": "closes GAP-1500" if n == 1 else "closes GAP-150 and GAP-150"}} for n in (1, 2, 3)]
        idx = gtt_consult.gap_story_index(many)
        check("the Stories that cite a gap are found by its whole id, each once, in the backlog's order",
              idx == {"GAP-150": ["STORY-002", "STORY-003"], "GAP-1500": ["STORY-001"]}, str(idx))
        write(os.path.join(demo, "many.md"), "# D\n\n- cites GAP-150 first\n- other GAP-1500\n- [VAC\u00cdO: GAP-150] declared later GAP-150\n")
        rows = gtt_consult.gap_line_index("many.md")
        lines = gtt_consult.gap_design_lines("many.md", rows.get("GAP-150", []), "GAP-150", 9, 200)
        check("a design line is found by the whole id, once, and the one that declares the gap comes first",
              [x["where"] for x in lines] == ["many.md:5", "many.md:3"], str(lines))
        reads, real = [], gtt_consult.read_text
        gtt_consult.read_text = lambda path: (reads.append(str(path)), real(path))[1]
        try:
            designs = {}
            stories_, epics_ = gtt_consult.backlog()
            first = next(x for x in gtt_consult.open_gaps() if x["id"] == "GAP-004")
            for _ in range(50):
                gtt_consult.gap_context(first, gtt_consult.gap_story_index(stories_), epics_, designs)
        finally:
            gtt_consult.read_text = real
        design_reads = [r for r in reads if r.replace("\\", "/").endswith("design/EPIC-001.md")]
        check("fifty gaps of one Epic read its design once", len(design_reads) == 1, str(len(design_reads)))
        os.remove("many.md")
        os.chdir(here)
        chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
        if chrome:
            snapj = subprocess.run(["bash", ".gtt/scripts/gtt-sonar.sh", "snapshot", "--json", "--docs"], cwd=demo, capture_output=True, text=True).stdout     # the documents are what the links open
            open(os.path.join(demo, "snap.json"), "w", encoding="utf-8").write(snapj)
            gpage = os.path.join(tmp, "sonar-gap.html")
            subprocess.run(["bash", ".gtt/scripts/gtt-sonar.sh", "render", "--out", gpage, "snap.json"], cwd=demo, capture_output=True, text=True)
            html = subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=3000", "--dump-dom", f"file://{gpage}#/view=backlog&by=lane&open=EPIC-001"],
                                  capture_output=True, text=True).stdout
            check("Sonar draws the gap as a card of the person's colour, with the ask, the context button and Consult in Claude",
                  'class="need me"' in html and "nask" in html and "Show context" in html and "Consult in Claude" in html, str(html.count("need me")))
            check("the context holds the Epic, the Story and the design line, and the design line opens the document in a new tab",
                  all(w in html for w in ("nctx", "STORY-005", "Base platform")) and 'target="_blank"' in html and "view=design&amp;dt=docs" in html, "")

        # C8 ----------------------------------------------------------------------------------------------------
        print("C8  the views explain themselves, and the thread is not forgotten")
        if chrome:
            def view(frag):
                return subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=3000", "--dump-dom", f"file://{gpage}#/view={frag}"], capture_output=True, text=True).stdout
            shut = view("plan")
            check("the explanation waits behind its button: no view opens with it", 'class="how"' not in shut.split('id="app"', 1)[-1].split("<script", 1)[0] and "How is this view used?" in shut, "")
            for frag in ("inbox", "activity", "plan", "health", "design"):
                body = view(frag + "&help=1")
                check(f"{frag}: it says what it is, what it is for and how it is used, and the person can hide it",
                      'class="how"' in body and "what it is for" in body and "how to use it" in body and "Hide the explanation" in body, frag)
            inbox = view("inbox")
            check("the Inbox says what each stage is and what is yours in it", "colhelp" in inbox and "ratifying is yours alone" in inbox, "")
            shown = view("inbox&help=1")
            check("the Inbox explains why ratifying exists, what happens if you do not, when a change is queued and the shortcuts",
                  all(w in shown for w in ("why ratify", "if you do not", "the development queue", "shortcuts", "gtt inbox park REF", "gtt inbox reject REF", "Accepted is not the same as queued")), "")
            check("and it waits behind the button like the rest of the explanation", "why ratify" not in inbox.split('id="app"', 1)[-1].split("<script", 1)[0], "")
            act = view("activity")
            check("the Activity references are links to where they live", 'class="refl"' in act and "view=backlog&amp;q=STORY-" in act or "view=inbox&amp;card=" in act, str(act.count("refl")))
            plan = view("plan&help=1")
            check("the Plan explains its words (Epic, Story, to define, open gap...) and its figures say what they count on hover", "dl class=\"terms\"" in plan and "to define" in plan and "title=\"How much of the work is done" in plan, "")
            check("Health explains the levels and puts Consult in Claude on an open gap", "BLOCKING" in view("health&help=1") and "Consult in Claude" in view("health&qo=WAITING,GOV-GAP"), "")
            check("Design offers to have Claude explain any document", "Ask Claude to explain it" in view("design"), "")
            guide = view("help")
            check("the Guide lists the words you will meet and where Claude can help", "The words you will meet" in guide and "Where you can ask Claude for help" in guide, "")
            check("every tab says in a tooltip what it holds", guide.count("title=\"") > 6 and "Where changes to the design come in" in guide, "")
        env = dict(os.environ, GTT_SONAR_NO_WATCH="1")
        line = subprocess.run(["bash", ".gtt/scripts/gtt-sonar.sh", "start"], cwd=demo, capture_output=True, text=True, env=env).stdout
        check("with no thread registered, the session line names it once", "consultation thread" in line or "hilo de consulta" in line, line)
        subprocess.run(["bash", ".gtt/scripts/gtt-consult.sh", "set", THREAD], cwd=demo, capture_output=True, text=True, env=env)
        line = subprocess.run(["bash", ".gtt/scripts/gtt-sonar.sh", "start"], cwd=demo, capture_output=True, text=True, env=env).stdout
        check("with the thread registered, the session line adds nothing about it", line.startswith("Sonar:") and "consultation thread" not in line and "hilo de consulta" not in line, line)

        # C6 ----------------------------------------------------------------------------------------------------
        print("C6  Sonar: the bar on top of every view, and the questions pointing to the thread")
        chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
        q = build_project(project, tmp, "sonar")
        opened, prop = open_questions(q)

        def render(project_dir, out):
            snap = subprocess.run(["bash", ".gtt/scripts/gtt-sonar.sh", "snapshot", "--json"], cwd=project_dir, capture_output=True, text=True)
            open(os.path.join(project_dir, "snap.json"), "w", encoding="utf-8").write(snap.stdout)
            subprocess.run(["bash", ".gtt/scripts/gtt-sonar.sh", "render", "--out", out, "snap.json"], cwd=project_dir, capture_output=True, text=True)
            return json.loads(snap.stdout)
        page = os.path.join(tmp, "sonar-nothread.html")
        snap = render(q, page)
        cs = snap.get("consult") or {}
        check("the snapshot carries the consultation: first message, questions, no thread yet", cs.get("thread") is None and cs.get("count") == 2 and "Respuesta para GTT:" in cs.get("seed", ""), str(list(cs)))
        check("each question is there by its ref, the review also by its proposal's", any(k.startswith("ASK-") for k in cs.get("items", {})) and prop in cs.get("items", {}), str(list(cs.get("items", {}))))
        if not chrome:
            print("  skip  headless Chrome not installed: the DOM checks of the bar were not run")
        else:
            def dom(path, fragment):
                return subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=3000", "--dump-dom", f"file://{path}#/view={fragment}"],
                                      capture_output=True, text=True).stdout

            def words(html):
                return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.split('id="app"', 1)[-1].split("<script", 1)[0]))
            for view in ("plan", "inbox", "activity", "health", "design", "help"):
                html = dom(page, view)
                body = html.split('id="app"', 1)[-1]
                check(f"{view}: the bar is the first thing under the header", 'class="consult"' in body and body.index('class="consult"') < body.index("<main"), view)
            html = dom(page, "plan")
            w = words(html)
            check("with no thread: it offers to create it (copy the first message, open Claude), and says how to register its URL",
                  "Create the thread" in w and "gtt-consult.sh set" in w and "claude://claude.ai/new?q=" in html, w[:300])
            inbox = dom(page, "inbox")
            check("the Inbox card of the proposal has its Consult button", inbox.count("Consult in Claude") >= 1, str(inbox.count("Consult in Claude")))
            check("the I-need-you block has one on the question", html.count("Consult in Claude") >= 1, str(html.count("Consult in Claude")))
            sh = subprocess.run(["bash", ".gtt/scripts/gtt-consult.sh", "set", THREAD], cwd=q, capture_output=True, text=True)
            page2 = os.path.join(tmp, "sonar-thread.html")
            snap = render(q, page2)
            check("registered, the snapshot carries the thread", (snap.get("consult") or {}).get("thread", {}).get("url") == THREAD, sh.stdout + sh.stderr)
            html = dom(page2, "plan")
            w = words(html)
            check("with the thread: a link to it, and the open questions go in one click", f'href="{THREAD}"' in html and "Open the thread" in w and "Consult the open ones (2)" in w, w[:300])
            check("it no longer offers to create one", "Create the thread" not in w)
            # The click, for real: the page runs in Chrome with window.open and the clipboard replaced by recorders (the CSP meta is dropped for the
            # test only, to let the probe run); each button must open the right address and copy the right text.
            def click(page_path, fragment, selector_js, wait=400):
                raw = open(page_path, encoding="utf-8").read()
                raw = re.sub(r"<meta[^>]*Content-Security-Policy[^>]*>", "", raw, flags=re.I)
                probe = ("<script>window.__o=[];window.open=function(u){window.__o.push(u);return null};window.__c=[];"
                         "Object.defineProperty(navigator,'clipboard',{value:{writeText:function(t){window.__c.push(t);return Promise.resolve()}}});"
                         f"setTimeout(function(){{var b={selector_js};if(!b){{document.title=JSON.stringify({{error:'no button'}});return}}b.click();"
                         "setTimeout(function(){document.title=JSON.stringify({open:window.__o,copied:window.__c[0]||'',label:b.textContent})},60)},"
                         f"{wait});</script></body>")
                raw = raw.replace("</body>", probe)
                path = os.path.join(tmp, "probe.html")
                open(path, "w", encoding="utf-8").write(raw)
                out = subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=4000", "--dump-dom", f"file://{path}#/view={fragment}"],
                                     capture_output=True, text=True).stdout
                m = re.search(r"<title>(.*?)</title>", out, re.S)
                import html as _html
                try:
                    return json.loads(_html.unescape(m.group(1)))
                except Exception:
                    return {"error": (m.group(1) if m else out[:200])}
            snapthread = json.load(open(os.path.join(q, "snap.json"), encoding="utf-8"))["consult"]
            all_btn = "Array.prototype.filter.call(document.querySelectorAll('.consult button'),function(x){return /Consult the open/.test(x.textContent)})[0]"
            res = click(page2, "plan", all_btn)
            check("`Consult the open ones` opens the thread and copies the whole batch", res.get("open") == [THREAD] and res.get("copied") == snapthread["batch"], str(res)[:300])
            check("and tells the person to paste", "paste it in the thread" in res.get("label", ""), res.get("label", ""))
            # the question's own row, wherever it stands: what GTT asks goes newest first, and the review may be a second newer
            one = "Array.prototype.filter.call(document.querySelectorAll('.nrow'),function(r){return /^\\s*ASK-001/.test(r.textContent)})[0].querySelector('.consult-q')"
            res = click(page2, "plan", one)
            check("a question's own button opens the SAME thread and copies that question", res.get("open") == [THREAD] and "### ASK-001" in res.get("copied", "") and "### REV" not in res.get("copied", ""), str(res)[:300])
            card = "document.querySelector('.icard .consult-q')"
            res = click(page2, "inbox", card)
            check("the proposal's card in the Inbox points to it too", res.get("open") == [THREAD] and "### REV-002" in res.get("copied", ""), str(res)[:300])
            res = click(page2, "health", "Array.prototype.filter.call(document.querySelectorAll('.consult button'),function(x){return /First message/.test(x.textContent)})[0]")
            check("`First message` (to start another thread) opens Claude's new chat with the first message", res.get("open") == ["https://claude.ai/new"] and res.get("copied") == snapthread["seed"], str(res)[:300])
            res = click(page, "design", "Array.prototype.filter.call(document.querySelectorAll('.consult button'),function(x){return /Create the thread/.test(x.textContent)})[0]")
            check("with no thread, `Create the thread` opens Claude's new chat with the first message", res.get("open") == ["https://claude.ai/new"] and "GTT consultation thread" in res.get("copied", ""), str(res)[:300])

        # C9 ----------------------------------------------------------------------------------------------------
        print("C9  the thread is registered once and remembered for good")
        os.chdir(here)
        THREAD2 = "https://claude.ai/chat/9c8d7e6f-1a2b-4c3d-8e9f-0a1b2c3d4e5f"
        home = os.environ["GTT_HOME"]
        reg = os.path.join(home, "threads.json")
        a = build_project(project, tmp, "keep-a")
        script(a, "set", THREAD)
        check("`set` also writes the person's register, outside the project", os.path.isfile(reg) and THREAD in open(reg, encoding="utf-8").read())
        shutil.rmtree(os.path.join(a, ".gtt", "local"))
        rc, out, err = script(a, "status")
        check("with .gtt/local wiped the thread is still there, not asked again", THREAD in out and "No thread registered" not in out, out + err)
        moved = os.path.join(tmp, "keep-a-moved")
        shutil.copytree(a, moved)
        shutil.rmtree(os.path.join(moved, ".gtt", "local"), ignore_errors=True)
        rc, out, err = script(moved, "status")
        check("without git a copy in another folder is another project: it is asked once, and never given a thread that is not its own", THREAD not in out and "No thread registered" in out, out + err)
        other = build_project(project, tmp, "keep-other")
        rc, out, err = script(other, "status")
        check("another project is not given this thread", THREAD not in out and "No thread registered" in out, out + err)
        keys = list(json.load(open(reg, encoding="utf-8"))["threads"])
        with open(reg, "w", encoding="utf-8") as handle:
            handle.write(json.dumps({"schema": 1, "threads": {k: {"url": "https://evil.example/chat/0b6e1f2a-4c3d-4e5f", "set_at": "2999-01-01T00:00:00Z"} for k in keys}}))
        rc, out, err = script(a, "status")
        check("a register someone edited to a URL that is not Claude web is not believed", "evil.example" not in out, out + err)
        with open(reg, "w", encoding="utf-8") as handle:
            handle.write("{ not json")
        rc, out, err = script(a, "status")
        check("a damaged register never stops the work", rc == 0, out + err)
        script(a, "set", THREAD)
        os.remove(reg)
        rc, out, err = script(a, "status")
        check("the project's own file is a copy too: with no register, the thread there is kept and written back", THREAD in out and os.path.isfile(reg), out + err)
        if shutil.which("git"):
            g = lambda *x, cwd=None: subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *x], cwd=cwd, capture_output=True, text=True)
            repo = os.path.join(tmp, "repo-a")
            shutil.copytree(a, repo)
            write(os.path.join(repo, ".gtt", "local", ".gitignore"), "# Local GTT state: never committed.\n*\n")      # what the installer leaves in a project
            g("init", "-q", cwd=repo)
            g("add", "-A", cwd=repo)
            g("commit", "-q", "-m", "x", cwd=repo)
            script(repo, "set", THREAD2)
            clone = os.path.join(tmp, "repo-clone")
            g("clone", "-q", repo, clone)
            check("a clone starts with no .gtt/local", not os.path.exists(os.path.join(clone, ".gtt", "local", "consult.json")))
            rc, out, err = script(clone, "status")
            check("a fresh clone knows the thread: it is the same project (first commit), nothing is asked", THREAD2 in out, out + err)
            wt = os.path.join(tmp, "repo-worktree")
            g("worktree", "add", "-q", wt, "-b", "side", cwd=repo)
            rc, out, err = script(wt, "status")
            check("so does a worktree", THREAD2 in out, out + err)
        time.sleep(1.1)
        script(a, "set", THREAD)
        rc, out, err = script(a, "status")
        check("setting another thread replaces it (the latest wins)", THREAD in out and THREAD2 not in out, out + err)
        time.sleep(1.1)
        script(a, "clear")
        rc, out, err = script(a, "status")
        check("`clear` is the one thing that forgets it, here and in the register", "No thread registered" in out and THREAD not in out, out + err)
        shutil.rmtree(os.path.join(a, ".gtt", "local"), ignore_errors=True)
        rc, out, err = script(a, "status")
        check("and a forgotten thread does not come back by itself", "No thread registered" in out, out + err)
        script(a, "set", THREAD2)
        rc, out, err = script(a, "status")
        check("after forgetting, the person registers a thread once more and it stays", THREAD2 in out, out + err)
        ro = os.path.join(tmp, "home-is-a-file")
        open(ro, "w").close()
        env = dict(os.environ, GTT_HOME=ro)
        done = subprocess.run(["bash", ".gtt/scripts/gtt-consult.sh", "set", THREAD], cwd=a, capture_output=True, text=True, env=env)
        check("a home that cannot be written never stops `set`: the project's file still holds it", done.returncode == 0, done.stdout + done.stderr)

        # C10 ---------------------------------------------------------------------------------------------------
        print("C10  what the person did and the agent has not taken yet; the reply is read by the page and by the terminal alike")
        os.chdir(here)
        w = build_project(project, tmp, "awaiting")
        opened, prop = open_questions(w)
        script(w, "set", THREAD)

        def snap_of(d):
            return json.loads(subprocess.run(["bash", ".gtt/scripts/gtt-sonar.sh", "snapshot", "--json"], cwd=d, capture_output=True, text=True).stdout)
        s0 = snap_of(w)
        check("with nothing answered, no answer waits for the agent", s0.get("awaiting") is not None and s0["awaiting"]["answered"] == [], str(s0.get("awaiting")))
        check("the snapshot hands the page the line format and the header of the thread's reply", bool(s0["consult"].get("answer_line")) and s0["consult"].get("answer_header") == "Respuesta para GTT", str(s0["consult"].get("answer_header")))
        number = str(int(re.search(r"(\d+)", next(n["ref"] for n in s0["needs_you"] if n["kind"] == "ask")).group(1)))
        rc, out, err = bash(w, ".gtt/scripts/gtt-pending.sh", "answer", number, "2", "--confirmed-by-human")
        s1 = snap_of(w)
        check("an answer recorded and not applied is listed as waiting for the agent", rc == 0 and any(x["ref"].startswith("ASK-") for x in s1["awaiting"]["answered"]), str(s1.get("awaiting")) + out + err)
        check("and the idea the person wrote waits to be triaged until the agent takes it", isinstance(s1["awaiting"]["ideas"], list))
        page = os.path.join(tmp, "sonar-awaiting.html")
        open(os.path.join(w, "snap.json"), "w", encoding="utf-8").write(json.dumps(s1))
        subprocess.run(["bash", ".gtt/scripts/gtt-sonar.sh", "render", "--out", page, "snap.json"], cwd=w, capture_output=True, text=True)
        html = open(page, encoding="utf-8").read()
        check("the page carries the bar, the thread form, the reply box and the free answer, in both languages", all(x in html for x in ("awaitingBar", "consultPaste", "threadForm", "otherAnswer", "esperando al agente", "waiting for the agent")))
        check("a static page (no door) never offers to write: it shows the command", "cmdLine(\"gtt answer \" + r.n" in html)
        ask = next(n for n in s0["needs_you"] if n["kind"] == "ask")
        check("a question carries why it matters, what each option makes the agent do, the recommended one and what happens with no answer",
              bool(ask.get("why")) and bool(ask.get("until")) and all(c.get("does") for c in ask["choices"]) and any(c["recommended"] for c in ask["choices"]), str(ask)[:400])
        rev = next((n for n in s0["needs_you"] if n["kind"] == "review"), None)
        check("a proposal's review carries what each option does too", rev is not None and all(c.get("does") for c in rev["choices"]) and any(c["recommended"] for c in rev["choices"]), str(rev)[:300])
        check("the page draws it as a decision card (why, options with their effect, recommended, the way out)", all(x in html for x in ("optionList", "why it matters", "If you do not answer", "dopt")))
        # a question that cites the document it comes from: the words travel to the page and to the thread, and a proposal's card leads with its plain words
        DOC = "gtt-domain/context/constraints.md"
        rc, o, e = bash(w, ".gtt/scripts/gtt-pending.sh", "ask", "--type", "product", "--header", "Hosting", "--question", "Do we host outside Chile?", "--context", PLAIN_CONTEXT,
                        "--cite", f"{DOC}#Platform | Self-hosted server in Chile, no cloud.", "--why", "It decides where the data lives.", "--option", "Stay | Keep the server in Chile.",
                        "--option", "Move | Look at a provider abroad.", "--recommended", "1", "--blocks", "STORY-001", "--apply")
        check("a question with a citation is created", rc == 0, o + e)
        s2 = snap_of(w)
        cited = next((n for n in s2["needs_you"] if n["kind"] == "ask" and n["title"] == "Do we host outside Chile?"), {})
        check("the citation reaches the page as data: the document, the section and its words", cited.get("cites") == [{"path": DOC, "anchor": "Platform", "quote": "Self-hosted server in Chile, no cloud."}], str(cited)[:300])
        rc, out, err = script(w, "batch")
        check("the message for the thread carries the cited words and where they come from, once", rc == 0 and f"Document source ({DOC}#Platform): \u00abSelf-hosted server in Chile, no cloud.\u00bb" in out and "Sources:" not in out, out[-900:])
        check("the page draws the citation as a quote that opens the document, and a proposal's card leads with its plain words", all(x in html for x in ("dcite", "the document says", "iplain")))
        card = next((r for r in (s2.get("inbox") or []) if r["ref"] == prop), {})
        check("a proposal's row carries its `In plain words` for the card", str(card.get("plain") or "").startswith("the team wants this change"), str(card)[:300])
    finally:
        os.chdir(here)
        if args.keep:
            print(f"kept: {tmp}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{acc.COUNT - len(acc.FAILS)}/{acc.COUNT} checks held")
    if acc.FAILS:
        print("FAILED:", "; ".join(acc.FAILS))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
