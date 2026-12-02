#!/usr/bin/env python3
"""GTT Sonar - a day of work without the terminal (P7 of the Sonar power order, criterion 12), LIVE: the real server, the real Bootstrap and the real agent.

  GTT_LIVE_CLAUDE=1 python3 .gtt/tests/sonar-day.py --gtt /path/to/gtt [--model haiku]

It plays the person with nothing but what the page does: the endpoints the page calls (the same cookie, the same acts). An idea, its triage by the
agent, a Story defined by the agent through the MCP, the agent's question answered in its card, the Epic approved from its card (the whole dry
run, the reference typed), and the Story built and closed. It uses your account for the agent (a few short turns on a small model) and writes
nothing in this repository. Skipped, and said, without GTT_LIVE_CLAUDE=1."""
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
import urllib.error
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
spec = importlib.util.spec_from_file_location("acts", os.path.join(ROOT, ".gtt", "tests", "human-acts.py"))
acts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acts)
COUNT, FAILS, EVIDENCE = 0, [], []


def check(cond, label, detail=""):
    global COUNT
    COUNT += 1
    print(f"  ok    {label}" if cond else f"  FAIL  {label} {detail}")
    if not cond:
        FAILS.append(label)


def say(text):
    print("  page  " + text)
    EVIDENCE.append(text)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class Page:
    """What the page does, and nothing else: its cookie, its endpoints."""

    def __init__(self, gtt, project, env):
        self.project, self.env, self.gtt = project, env, gtt
        opened = subprocess.run([gtt, "sonar", "--no-open", "--offline"], cwd=project, capture_output=True, text=True, env=env, timeout=120).stdout
        url = re.search(r"(http://127\.0\.0\.1:\d+)(/enter\?code=\S+)", opened)
        if not url:
            raise SystemExit("gtt sonar gave no address:\n" + opened)
        self.base = url.group(1)
        self.opener = urllib.request.build_opener(NoRedirect)
        try:
            self.opener.open(self.base + url.group(2), timeout=60)
        except urllib.error.HTTPError as error:
            self.cookie = error.headers["Set-Cookie"].split(";")[0]
        self.headers = {"Content-Type": "application/json", "Origin": self.base, "X-GTT-Sonar": "1", "Cookie": self.cookie}

    def get(self, path):
        return json.load(self.opener.open(urllib.request.Request(self.base + path, headers=self.headers), timeout=120))

    def post(self, path, body, timeout=120):
        try:
            return 200, json.load(self.opener.open(urllib.request.Request(self.base + path, data=json.dumps(body).encode(), headers=self.headers), timeout=timeout))
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read() or b"{}")

    def snapshot(self):
        return self.get("/api/snapshot")["repos"][0]["snapshot"]

    def act(self, op, args):
        return self.post("/api/act", {"repo": self.project, "op": op, "args": args})

    def tell(self, text, session=None, notice=False):
        """Writes to the agent and sees it work. Every permission it asks is answered in the page, as the person would: here, yes for what stays in the project."""
        events, asked = [], []
        request = urllib.request.Request(self.base + "/api/agent/send", headers=self.headers,
                                         data=json.dumps({"repo": self.project, "text": text, "session": session, "machine": False, "notice_only": notice}).encode())
        for line in self.opener.open(request, timeout=300):
            event = json.loads(line)
            events.append(event)
            if event["kind"] == "permission_request":
                asked.append((event["tool"], event.get("text", "")))
                self.post("/api/agent/permission", {"repo": self.project, "id": event["id"], "allow": True})
        return events, asked


def tools_of(events):
    return [e["tool"] for e in events if e["kind"] == "tool"]


def session_of(events):
    return next((e["session"] for e in events if e["kind"] == "start"), None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gtt", default=shutil.which("gtt"))
    parser.add_argument("--model", default="haiku")
    args = parser.parse_args()
    if os.environ.get("GTT_LIVE_CLAUDE") != "1":
        print("  note  skipped: it uses your account for the agent. Run it with GTT_LIVE_CLAUDE=1")
        return 0
    if not (args.gtt and os.path.isfile(args.gtt) and shutil.which("claude")):
        print("  note  skipped: it needs `gtt` (--gtt) and `claude` on PATH")
        return 0
    tmp = tempfile.mkdtemp(prefix="gtt-day-")
    project = None
    page = None
    try:
        project, rc, out = acts.design_project(ROOT, tmp, "day")
        project = os.path.realpath(project)
        env = dict(os.environ, XDG_CONFIG_HOME=os.path.join(tmp, "xdg"), GTT_NO_AUTO_UPGRADE="1", GTT_NO_UPDATE_CHECK="1", GTT_SONAR_NO_WATCH="1", ANTHROPIC_MODEL=args.model)
        os.makedirs(env["XDG_CONFIG_HOME"])
        os.environ.update({k: env[k] for k in ("XDG_CONFIG_HOME", "GTT_NO_AUTO_UPGRADE", "GTT_NO_UPDATE_CHECK", "GTT_SONAR_NO_WATCH", "ANTHROPIC_MODEL")})
        page = Page(args.gtt, project, env)
        day(page, project)
    finally:
        if page:
            subprocess.run([args.gtt, "sonar", "stop"], cwd=project, capture_output=True, env=env, timeout=60)
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{COUNT - len(FAILS)}/{COUNT} checks held")
    print("\nWhat the person did, in the page: " + " -> ".join(EVIDENCE))
    return 1 if FAILS else 0


def read(project, rel):
    with open(os.path.join(project, rel), encoding="utf-8") as handle:
        return handle.read()


def day(page, project):
    print("[1] an idea, written in the page")
    code, out = page.act("inbox.add", {"text": "Export the orders as a CSV file so accounting can open them in a spreadsheet"})
    idea = re.search(r"IDEA-\d+", json.dumps(out)).group(0) if code == 200 else None
    check(code == 200 and idea, "the idea is in the inbox", str(out))
    say(f"wrote the idea {idea}")

    print("[2] the agent triages it and defines the Story through the MCP, and asks what only the person can decide")
    events, asked = page.tell(
        f"There is a new idea in my inbox ({idea}). Use your gtt tools, never edit files by hand: (1) triage {idea} as ordinary work with gtt_triage; "
        "(2) add a Story for it under EPIC-001 with gtt_story_add, with an estimate, Implements 'design/EPIC-001#F-1' and a Done when about a file export.csv written by `python3 export.py`; "
        "(3) because the separator of the CSV (comma or semicolon) is my decision, open ONE question for me with gtt_ask (type product, two options, recommended 1, blocks the Story you added). "
        "Then tell me in one line what you did.")
    used = tools_of(events)
    session = session_of(events)
    check(any("gtt_triage" in t for t in used) and any("gtt_story_add" in t for t in used) and any("gtt_ask" in t for t in used),
          "it used the tools of GTT for the triage, the Story and the question", str(used))
    check(not [a for a in asked if a[0] in ("Write", "Edit")], "and edited no file by hand", str(asked))
    say(f"watched it triage, add a Story and ask ({', '.join(sorted(set(used)))})")
    snap = page.snapshot()
    story = next((s for s in snap["stories"] if s.get("origin") == idea or "export" in (s.get("title") or "").lower()), None)
    check(story is not None, "the Story is in the plan", str([s["ref"] for s in snap["stories"]]))
    question = next((n for n in snap["needs_you"] if n["kind"] == "ask"), None)
    check(question is not None and question.get("choices"), "the question is a card with its options", str(snap["needs_you"])[:300])
    inbox = next((r for r in snap["inbox"] if r["ref"] == idea), None)
    check(inbox is not None and inbox["stage"] != "new", "the idea left the stage `new`", str(inbox)[:200])

    print("[3] the answer, in its card")
    number = re.search(r"(\d+)", question["ref"]).group(1)
    code, out = page.act("pending.answer", {"ref": number, "answer": "1"})
    check(code == 200, "the card answers it", str(out))
    say(f"answered {question['ref']} in its card")
    state = page.get(f"/api/agent/state?repo={project}")
    check(any(question["ref"] in a["text"] for a in state["acts"]), "and the page says the agent has not been told yet", str(state["acts"]))

    print("[4] the agent is told, and applies it")
    events, asked = page.tell("", session=session, notice=True)
    events2, asked2 = page.tell(
        "Apply my answer to the question: use the separator I chose in the Story's Done when if it matters, and mark the answer as applied with gtt_applied saying where (the Story). "
        "Use your gtt tools. One line when done.", session=session)
    check(any("gtt_applied" in t for t in tools_of(events + events2)), "it marked the answer applied with its tool", str(tools_of(events + events2)))
    say("told the agent (\"tell claude\") and it applied the answer")
    check(page.get(f"/api/agent/state?repo={project}")["acts"] == [], "nothing is left that the agent was not told")

    print("[5] the Epic, approved in its card: the whole dry run, the reference typed")
    code, dry = page.post("/api/ratify", {"repo": project, "op": "epic.approve", "args": {"epic": "EPIC-001"}, "dry": True})
    check(code == 200 and "EPIC-001" in dry.get("output", "") and "Fingerprint" in dry["output"], "the dialog has the text of the dry run", str(dry)[:300])
    code, out = page.post("/api/ratify", {"repo": project, "op": "epic.approve", "args": {"epic": "EPIC-001"}, "dry_sha": dry["dry_sha"], "typed": ""})
    check(code == 400, "a click is not enough", str(out))
    code, out = page.post("/api/ratify", {"repo": project, "op": "epic.approve", "args": {"epic": "EPIC-001"}, "dry_sha": dry["dry_sha"], "typed": "EPIC-001"})
    check(code == 200 and re.search(r"\*\*Approved:\*\*", read(project, "gtt-domain/backlog.md")), "typing the reference approves it", str(out))
    say("approved EPIC-001 in its card, after reading the dry run and typing EPIC-001")

    print("[6] the Story, built and closed")
    snap = page.snapshot()
    story = next(s for s in snap["stories"] if s["ref"] == story["ref"])
    events, asked = page.tell(
        f"Build {story['ref']}: create export.py that writes the orders of the design as export.csv with the separator I chose, run it with Bash (python3 export.py), "
        f"and when export.csv exists, close the Story with gtt_story_set: Status Done and Closed as '2026-12-02 — local run — export.csv written'. One line when done.", session=session)
    check(os.path.isfile(os.path.join(project, "export.csv")) and os.path.isfile(os.path.join(project, "export.py")), "it built what the Story asked", str(tools_of(events)))
    text = read(project, "gtt-domain/backlog.md")
    block = text.split(f"##### {story['ref']}", 1)[1].split("#####", 1)[0].split("\n### ", 1)[0]
    check("**Status:** Done" in block and "**Closed:**" in block, "the Story is Done and says what closed it", block[:300])
    say(f"watched it build and close {story['ref']} (it asked permission for: {', '.join(sorted({a[0] for a in asked}))})")

    print("[7] what is left behind")
    journal = [json.loads(l) for l in read(project, ".gtt/local/activity.jsonl").splitlines() if l.strip()]
    mcp = {j.get("op") for j in journal if j.get("via") == "mcp" and j.get("actor") == "agent"}
    check({"inbox.triage", "story.add", "pending.ask", "pending.done"} <= mcp or {"inbox.triage", "story.add", "pending.ask"} <= mcp, "the journal has the agent's work with its door", str(sorted(mcp)))
    check(os.path.isfile(os.path.join(project, ".gtt", "local", "sonar-conversations.json")), "the conversation is in the index")
    final = page.snapshot()
    check(next(e for e in final["epics"] if e["ref"] == "EPIC-001")["raw_status"] != "Proposed", "the Epic is no longer a proposal")


if __name__ == "__main__":
    sys.exit(main())
