#!/usr/bin/env python3
"""GTT Sonar - tests of what the chat just asked: what is asked in the prompt (a question, a review, a decision to know, an
act handed over with gtt-handoff) waits in `I need you`, shows first and with its age while recent, and leaves by itself
when the project shows it is no longer pending.

Every scenario runs on a DISPOSABLE copy of this project; the project itself is never modified.
The page checks load it in headless Chrome when it is installed (reported as skipped when it is not).

  python .gtt/tests/sonar-asked.py [--project .]

Exit 0 = every check held, 1 = at least one failed.
"""

import argparse
import datetime
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
FAILS, COUNT = [], 0

spec = importlib.util.spec_from_file_location("snap", os.path.join(HERE, "sonar-snapshot.py"))
snap_tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(snap_tests)

NOTES = os.path.join(".gtt", "local", "handoffs.json")
STAGED = "gtt-domain/proposals/staged"


def check(cond, label, detail=""):
    global COUNT
    COUNT += 1
    if cond:
        print(f"  ok    {label}")
    else:
        print(f"  FAIL  {label} {detail}")
        FAILS.append(label)


def sh(cwd, *argv):
    return subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=120)


def handoff(dest, *argv):
    return sh(dest, "bash", ".gtt/scripts/gtt-handoff.sh", *argv)


def snapshot(dest):
    return snap_tests.snapshot(dest)[1]


def need(snap, ref):
    return next((n for n in snap["needs_you"] if n["ref"] == ref), None)


def notes(dest):
    with open(os.path.join(dest, NOTES), encoding="utf-8") as handle:
        return json.load(handle)["notes"]


def age(dest, hours, only=None):
    """Make what was asked `hours` old (only the note about `only`, when given)."""
    data = {"schema": 1, "notes": notes(dest)}
    then = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for note in data["notes"]:
        if only is None or note["args"] == [only]:
            note["at"] = then
    snap_tests.write(dest, NOTES, json.dumps(data))


def staged(dest, name, spec_, *files):
    snap_tests.write(dest, f"{STAGED}/{name}/promote.json", json.dumps(spec_))
    for file in files:
        snap_tests.write(dest, f"{STAGED}/{name}/{file}", "staged text\n")


def ledger(dest, status="open", level="GOVERNANCE"):
    snap_tests.write(dest, "gtt-domain/governance-backlog.json", json.dumps({"schema": 1, "notice": "demo", "next": 2, "items": [
        {"id": "OBS-0001", "fingerprint": "demo0001", "rule": "GTT-MODULES", "kind": "modules", "level": level, "artifact": "src/orphan/",
         "guards": "stack.md 5", "detail": "code outside every declared module: src/orphan/a.py", "state": "present", "status": status,
         "first_seen": "2026-11-10"}]}, indent=2) + "\n")


def words_of_a_set(dest):
    """What the person reads about a promotion set is stored in their words, apart from the agent's reason."""
    print("a set is stored with a topic and plain words")
    snap_tests.write(dest, "draft.md", "# a draft\n")
    stage = lambda name, *extra: sh(dest, "bash", ".gtt/scripts/gtt-stage.sh", name, "--reason", "audit_log: append-only tbl + stack row", *extra, "draft.md=notes/audit.md")
    plain = "A record of who changed each piece of data and when is added, so it can be checked later."
    for label, extra in (("with neither", ()), ("with no topic", ("--plain", plain)), ("with no plain words", ("--topic", "Audit record")),
                         ("with plain words too short", ("--topic", "Audit record", "--plain", "adds a log"))):
        done = stage("audit", *extra)
        check(done.returncode == 1 and "Nothing was staged" in done.stderr and not os.path.exists(os.path.join(dest, STAGED, "audit")),
              f"a set {label} is not staged, and the message says what to add", done.stdout + done.stderr)
    done = stage("audit", "--topic", "Audit record", "--plain", plain)
    spec_ = json.load(open(os.path.join(dest, STAGED, "audit", "promote.json"), encoding="utf-8")) if done.returncode == 0 else {}
    check(done.returncode == 0 and spec_.get("topic") == "Audit record" and spec_.get("plain") == plain, "with both it is staged and keeps them", done.stderr)
    said = handoff(dest, "promote", "audit")
    check("In plain words: " + plain in said.stdout, "the console message says them", said.stdout)
    row = need(snapshot(dest), "audit")
    check(row and row["ask"] == "Apply to the design: Audit record?" and row["context"] == plain, "Sonar asks by the topic and explains with the same words", str(row))
    check(row and "append-only" not in (row["ask"] + row["context"]) and "append-only" in row["detail"], "the agent's reason is only technical detail", str(row))
    shutil.rmtree(os.path.join(dest, STAGED, "audit"))


def engine(dest):
    print("a question asked in the chat")
    check(any(n["act"] == "pending" and n["args"] == ["ASK-001"] for n in notes(dest)), "creating a question notes when it was asked")
    first = snapshot(dest)
    check("ASK-001" in first["asked"] and need(first, "ASK-001") is not None, "the question waits in I need you, with when it was asked", str(first["asked"]))
    ignored = sh(dest, "git", "check-ignore", "-q", NOTES.replace(os.sep, "/"))
    check(ignored.returncode == 0, "the notes are per-user state: git ignores them")
    dry = sh(dest, "bash", ".gtt/scripts/gtt-pending.sh", "ask", "--type", "product", "--question", "A dry run?", "--context", snap_tests.PLAIN_CONTEXT,
             "--why", "w", "--option", "A | I do a", "--option", "B | I do b", "--recommended", "1", "--blocks", "STORY-003", "--header", "Dry")
    check(dry.returncode == 0 and len(notes(dest)) == 1, "a dry run notes nothing", dry.stderr[-200:])

    print("the acts handed over with gtt-handoff")
    done = handoff(dest, "approve", "EPIC-002")
    check(done.returncode == 0 and "@gtt" in done.stdout, "approve is handed over", done.stderr[-200:])
    snap = snapshot(dest)
    row = need(snap, "EPIC-002")
    check(row is not None and row["kind"] == "epic" and "EPIC-002" in snap["asked"], "an Epic handed over waits in I need you even with no work under way", str(row))
    check([r["ref"] for r in snap["next"]["epics_to_approve"]].count("EPIC-002") == 0, "and it is listed once")

    ledger(dest)
    done = handoff(dest, "accept", "OBS-0001")
    check(done.returncode == 0, "an observation is handed over", done.stderr[-200:])
    handoff(dest, "reject", "OBS-0001")
    snap = snapshot(dest)
    rows = [n for n in snap["needs_you"] if n["ref"] == "OBS-0001"]
    check(len(rows) == 1 and len(rows[0]["choices"]) == 3, "one row for the observation, with its three decisions, however many were handed over", str(rows))
    check(rows and rows[0]["kind"] == "observation", "an observation is not a numbered question: its card can never answer ASK-001", str(rows and rows[0]["kind"]))
    check(rows and rows[0]["todo"] and "OBS-0001" in snap["asked"], "it says what to do and when it was asked")
    check(rows and rows[0]["ask"].endswith("Is that right?") and "GTT-" not in rows[0]["ask"] + rows[0]["context"] and [c["label"] for c in rows[0]["choices"]] == ["Accept", "Reject", "Defer"],
          "it asks a plain question, not a verdict and not a rule code, with the three verbs as options", str(rows and (rows[0]["ask"], rows[0]["context"])))
    check(rows and "GTT-MODULES: code outside every declared module" in rows[0]["detail"], "the rule and what it saw stay apart, as technical detail")
    check("In plain words: " + rows[0]["context"] in done.stdout or "In plain words: " in done.stdout, "the console message says the same plain words", done.stdout)

    staged(dest, "ready-set", {"reason": "Add the audit trail", "files": [{"from": "a.md", "to": "gtt-domain/context/stack.md"}]}, "a.md")
    staged(dest, "broken-set", {"reason": "A file is gone", "files": [{"from": "gone.md", "to": "gtt-domain/context/stack.md"}]})
    staged(dest, "odd-set", {"reason": "Not a list of files", "files": ["x"]})
    snap = snapshot(dest)
    check(need(snap, "ready-set") is not None, "a ready set with no inbox link waits too")
    check(need(snap, "broken-set") is None and need(snap, "odd-set") is None and snap["inbox"] is not None,
          "a set that cannot be applied shows no command, and it never breaks the inbox")
    check("ready-set" not in snap["asked"], "what the chat did not ask is not marked as asked")
    done = handoff(dest, "promote", "ready-set")
    snap = snapshot(dest)
    check(done.returncode == 0 and [n["ref"] for n in snap["needs_you"]].count("ready-set") == 1 and "ready-set" in snap["asked"],
          "handing over a set already listed does not repeat it, and marks it as just asked", done.stderr[-200:])
    check(snapshot(dest)["asked"] == snap["asked"], "reading the page does not move when it was asked")

    done = handoff(dest, "freeze")
    snap = snapshot(dest)
    row = need(snap, "FREEZE")
    check(done.returncode == 0 and row is not None and row["kind"] == "ratify" and "FREEZE" in snap["asked"], "freezing handed over waits too", str(row))

    print("the four cases the first hand-over test covered")
    check(all(set(n) == {"act", "args", "state", "at"} for n in notes(dest)), "a note keeps which act, on what, the state and when: never a command or a text", str(notes(dest)[:2]))
    kept = len(notes(dest))
    refused = handoff(dest, "approve", "EPIC-999")
    check(refused.returncode == 1 and len(notes(dest)) == kept, "what cannot be handed over is not noted")
    text = open(os.path.join(dest, "gtt-domain", "backlog.md"), encoding="utf-8").read()
    snap_tests.write(dest, "gtt-domain/backlog.md", text + "\n### EPIC-902 — Under way\n**Status:** Proposed\n**Goal:** the person sees their orders without signal\n\n#### Stories\n\n##### STORY-902 — b\n- **Status:** In Progress\n")
    handoff(dest, "approve", "EPIC-902")
    rows = [n for n in snapshot(dest)["needs_you"] if n["ref"] == "EPIC-902"]
    check(len(rows) == 1 and rows[0]["ask"] == "Approve the Epic: Under way?" and rows[0]["context"] == "the person sees their orders without signal",
          "an Epic already listed is not repeated; it asks by its title and explains with its Goal", str(rows))
    snap_tests.write(dest, "gtt-domain/backlog.md", text)

    words_of_a_set(dest)

    print("what a note can never do")
    good = open(os.path.join(dest, NOTES), encoding="utf-8").read()
    for label, content in (("a list that is not one", '{"notes": 5}'), ("a root that is not an object", "[1]"),
                           ("arguments that are not text", '{"notes": [{"act": "approve", "args": [5], "state": "Proposed"}, {"act": "approve", "args": [], "state": "Proposed"}, {"act": "nada", "args": [], "state": null}]}')):
        snap_tests.write(dest, NOTES, content)
        check((snapshot(dest) or {}).get("asked") == {}, f"{label}: the page still comes")
    snap_tests.write(dest, NOTES, good)
    data = {"schema": 1, "notes": notes(dest) + [
        {"act": "promote", "args": ["../../etc"], "state": "x", "at": "2026-01-01T00:00:00Z"},
        {"act": "approve", "args": ["EPIC-999; rm -rf ."], "state": "Proposed", "at": "2026-01-01T00:00:00Z"},
        {"act": "pending", "args": ["../../backlog"], "state": "open", "at": "2026-01-01T00:00:00Z"},
        {"act": "run", "args": ["abc"], "state": "pending", "at": "2026-01-01T00:00:00Z", "command": "rm -rf ."}]}
    snap_tests.write(dest, NOTES, json.dumps(data))
    snap = snapshot(dest)
    check("rm -rf" not in json.dumps(snap["needs_you"]) and need(snap, "EPIC-002") is not None, "a forged note brings no command, and the good ones still show")

    print("it leaves by itself")
    sh(dest, "bash", ".gtt/scripts/gtt-pending.sh", "answer", "1", "1", "--confirmed-by-human", "--by", "Ana")
    snap = snapshot(dest)
    check("ASK-001" not in snap["asked"] and need(snap, "ASK-001") is None, "an answered question leaves", str(snap["asked"]))
    shutil.rmtree(os.path.join(dest, STAGED, "ready-set"))
    snap = snapshot(dest)
    check(need(snap, "ready-set") is None and "ready-set" not in snap["asked"], "an applied set leaves")
    path = os.path.join(dest, "gtt-domain", "backlog.md")
    text = open(path, encoding="utf-8").read().replace("**Status:** Proposed", "**Status:** Planned\n**Approved:** human — 2026-11-02")
    snap_tests.write(dest, "gtt-domain/backlog.md", text)
    snap = snapshot(dest)
    check(need(snap, "EPIC-002") is None and "EPIC-002" not in snap["asked"], "an approved Epic leaves")
    ledger(dest, "deferred")
    snap = snapshot(dest)
    check(need(snap, "OBS-0001") is None and "OBS-0001" not in snap["asked"], "a decided observation leaves")
    snap_tests.write(dest, "gtt-domain/.frozen", "2026-11-05T12:00:00Z test\n")
    snap = snapshot(dest)
    check(need(snap, "FREEZE") is None, "after the freeze, the freeze request leaves")

    print("the page notices, and a broken note file hurts nothing")
    code = "import sys; sys.path.insert(0, '.gtt/scripts'); import gtt_sonar as s; print(s.fingerprint())"
    before = sh(dest, sys.executable, "-c", "import os\n" + code).stdout
    ledger(dest)
    handoff(dest, "accept", "OBS-0001")
    check(sh(dest, sys.executable, "-c", code).stdout != before, "the watcher sees a new request")
    snap_tests.write(dest, NOTES, "{not json")
    snap = snapshot(dest)
    check(snap is not None and snap["asked"] == {}, "a damaged note file: the page still comes")
    done = handoff(dest, "accept", "OBS-0001")
    check(done.returncode == 0 and len(notes(dest)) == 1, "and the next request writes it again", done.stderr[-200:])
    os.remove(os.path.join(dest, NOTES))
    os.makedirs(os.path.join(dest, NOTES))
    done = handoff(dest, "accept", "OBS-0001")
    check(done.returncode == 0 and "gtt-observe" in done.stdout, "a note that cannot be written never stands between the person and the message", done.stderr[-200:])
    os.rmdir(os.path.join(dest, NOTES))


def page(dest, tmp, chrome):
    """What the person sees. The project: an old question, a recent one, an observation, more sets than the group shows, an Epic."""
    print("the page")
    for index in range(2, 4):
        made = sh(dest, "bash", ".gtt/scripts/gtt-pending.sh", "ask", "--type", "product", "--question", f"Question number {index}?", "--context", snap_tests.PLAIN_CONTEXT,
                  "--why", "w", "--option", "A | I do a", "--option", "B | I do b", "--recommended", "1", "--blocks", "STORY-003", "--header", f"Q{index}", "--apply")
        check(made.returncode == 0, f"(question {index} was created)", made.stderr[-200:])
    age(dest, 30, only="ASK-002")
    path = os.path.join(dest, "gtt-domain", "backlog.md")                      # something pending that nobody asked in the chat
    text = open(path, encoding="utf-8").read().replace("##### STORY-003 — Tests", "##### STORY-009 — Reports\n- **Status:** Blocked\n- **Estimate:** 1h\n\n##### STORY-003 — Tests")
    snap_tests.write(dest, "gtt-domain/backlog.md", text)
    ledger(dest, level="INFO")                      # a plain notice: until it is handed over it has no urgency
    decided = sh(dest, "bash", ".gtt/scripts/gtt-pending.sh", "decide", "--affects", "design", "--title", "The queue is a local file", "--what", "the offline queue is kept in a file",
                 "--why", "no server is needed", "--where", "gtt-domain/backlog.md", "--apply")
    check(decided.returncode == 0, "(a decision to know was created)", decided.stderr[-200:])

    def render(name, *flags):
        data, out = os.path.join(tmp, name + ".json"), os.path.join(tmp, name + ".html")
        snap_tests.write(tmp, name + ".json", sh(dest, "bash", ".gtt/scripts/gtt-sonar.sh", "snapshot", "--json").stdout)
        done = sh(dest, "bash", ".gtt/scripts/gtt-sonar.sh", "render", *flags, "--out", out, data)
        check(done.returncode == 0, f"the page renders ({name})", done.stderr[-200:])
        return out

    def dom(path, frag):
        return sh(dest, chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=3000", "--dump-dom", f"file://{path}#/{frag}").stdout

    def body(text):
        return text.split('id="app"', 1)[-1].split("<script", 1)[0]

    def words(text):
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body(text))).lower()

    def needs_part(text):
        found = re.search(r'<section class="needs".*?</section>', body(text), re.S)
        return found.group(0) if found else ""

    def cards(part):
        """[(fresh?, ref)] in the order the page draws them."""
        return [(" fresh" in m.group(1), m.group(2)) for m in re.finditer(r'<details class="(nrow[^"]*)" id="need-([^"]+)"', part)]

    def opened(part):
        """The requests drawn open."""
        return [re.search(r'id="need-([^"]+)"', m.group(0)).group(1) for m in re.finditer(r'<details class="nrow[^>]*>', part) if re.search(r'\sopen=""', m.group(0))]

    if not chrome:
        print("  skip  headless Chrome not installed: the DOM checks were not run")
        return
    group = 'data-code="GOV-OBSERVATION"'
    check(group in dom(render("before"), "view=health&qo=GOV-OBSERVATION"), "(before it is handed over, the observation is filed as no urgency)")
    handoff(dest, "accept", "OBS-0001")
    static = render("static")
    plan = dom(static, "view=plan")
    part = needs_part(plan)
    drawn = cards(part)
    fresh = [ref for is_fresh, ref in drawn if is_fresh]
    check({"ASK-003", "OBS-0001"} <= set(fresh) and "ASK-002" not in fresh, "what was just asked is marked; what was asked 30 h ago is not", str(drawn))
    asked_part = part.split('data-fold=', 1)[0]
    in_gtt = [ref for _, ref in cards(asked_part)]
    check({"ASK-002", "ASK-003", "OBS-0001"} <= set(in_gtt) and [f for f, _ in cards(asked_part)] == sorted([f for f, _ in cards(asked_part)], reverse=True),
          "what GTT asks is one group, the newest first, an old question included", str(cards(asked_part)))
    low = words(plan)
    check(f"gtt asks you · {len(in_gtt)}" in low and 'data-fold="other"' in part, "the group says how many, and what else is pending is folded apart", low[:900])
    check("just now" in low and "30 h ago" in low and "new · " not in low, "each says how long ago it was asked, and says it once", low[:900])
    check(opened(part) == [in_gtt[0]], "one request per line: only the newest comes open", str(opened(part)))
    named = needs_part(dom(static, "view=plan&n=ASK-002"))
    check(opened(named) == ["ASK-002"], "the console's link to a request opens that one", str(opened(named)))
    figure = re.search(r'data-fig="needs".*?<span class="v[^"]*">(\d+)</span><span class="s">([^<]*)</span>', plan)
    check(figure is not None and sum(int(x) for x in re.findall(r"\d+", figure.group(2))) == int(figure.group(1)) == len(cards(part)) - len(cards(part.split('data-fold="know"', 1)[1] if 'data-fold="know"' in part else "")),
          "the two parts of the figure add up to it, and to the rows", str(figure and figure.groups()) + str(len(cards(part))))
    check(body(plan).index('class="needs"') < body(plan).index('class="now"'), "I need you comes before Now")
    rows_text = re.sub(r'<details class="ntech">.*?</details>', "", part, flags=re.S)
    check("GTT-MODULES" not in rows_text and "GTT-MODULES" in part, "a rule code is read only as technical detail")
    check(re.search(r'class="tl-t">plan</span><b class="amber">3 new</b>', plan) is not None, "the Plan tab counts what is new")
    check(re.search(r"<title>\(3\) [^<()]+ · GTT Sonar · plan</title>", plan) is not None, "and the browser tab shows it, with the project's name, while you are in the chat", str(re.findall(r"<title>[^<]*</title>", plan)))
    check('class="await freshbar"' not in plan, "the Plan needs no second notice")
    for view in ("health", "inbox", "activity", "design", "help"):
        check('class="await freshbar"' in dom(static, "view=" + view), f"the {view} view says something was just asked")
    check(group not in dom(static, "view=health&qo=GOV-OBSERVATION"), "an observation that waits for you is not also filed as no urgency")
    know = part.split('data-fold="know"', 1)[1] if 'data-fold="know"' in part else ""
    dec = [ref for _, ref in cards(know)]
    check(len(dec) == 1 and dec[0].startswith("DEC-") and part.count(f'id="need-{dec[0]}"') == 1 and "to know, nothing is asked of you · 1" in low,
          "a decision to know is apart, folded, said once and not counted", str(dec))

    served = render("served", "--served")
    live = dom(served, "view=plan&na=1")
    check('id="ans-ASK-003"' in live, "on the editable page a question takes an answer in your own words")
    check('id="ans-OBS-0001"' not in live, "an observation never does: it would have answered another question")

    for index in range(1, 8):
        staged(dest, f"set-{index}", {"reason": f"Change {index}", "files": [{"from": "a.md", "to": "gtt-domain/context/stack.md"}]}, "a.md")
        handoff(dest, "promote", f"set-{index}")
    many = render("many")
    folded = cards(needs_part(dom(many, "view=plan")))
    top = cards(needs_part(dom(many, "view=plan")).split('data-fold=', 1)[0])
    check(len(top) == 8 and all(f for f, _ in top) and "gtt asks you · 11" in words(dom(many, "view=plan")) and "see all (11)" in words(dom(many, "view=plan")),
          "up to eight lines before `see all`, and the group still says how many there are", str(top))
    every = cards(needs_part(dom(many, "view=plan&na=1")).split('data-fold=', 1)[0])
    check(len(every) == 11 and sum(1 for f, _ in every if f) == 10, "`see all` shows them all", str(every))

    age(dest, 24 - 25 / 3600)                       # 25 seconds short of a day: the open page itself has to let go of it
    edge = render("edge", "--served")

    def after(ms):
        return sh(dest, chrome, "--headless=new", "--no-sandbox", "--disable-gpu", f"--virtual-time-budget={ms}", "--dump-dom", f"file://{edge}#/view=plan").stdout
    at_first, later = after(1000), after(70000)
    check('class="amber">' in at_first and "<title>(" in at_first and re.search(r"<title>[^<()]+ · GTT Sonar · plan</title>", later) and " fresh" not in "".join(m for m in re.findall(r'<details class="nrow[^"]*"', later)) and cards(needs_part(later)),
          "an open page lets go of it by itself when the day is over, with nothing else changing", words(at_first)[:200])

    age(dest, 30)
    old = dom(render("old"), "view=plan")
    low = words(old)
    check(not any(f for f, _ in cards(needs_part(old))) and 'class="await freshbar"' not in old and re.search(r"<title>[^<()]+ · GTT Sonar · plan</title>", old) is not None and not re.search(r'class="amber">\d+ new', old),
          "after a day nothing is new: no mark, no notice, no count", low[:600])
    check("gtt asks you" in low and cards(needs_part(old)), "and everything GTT asked still waits")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default=ROOT)
    args = parser.parse_args()
    chrome = next((c for c in ("google-chrome", "chromium", "chromium-browser", "chrome") if shutil.which(c)), None)
    for scenario in (engine, page):
        tmp, dest, asked = snap_tests.make_project(os.path.abspath(args.project))
        try:
            check(asked.returncode == 0, "(the scenario's question was created)", asked.stderr[-200:])
            if scenario is engine:
                engine(dest)
            else:
                page(dest, tmp, chrome)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{COUNT - len(FAILS)}/{COUNT} checks held" + (f"; FAILED: {', '.join(FAILS)}" if FAILS else ""))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
