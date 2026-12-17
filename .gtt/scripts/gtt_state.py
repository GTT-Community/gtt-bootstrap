#!/usr/bin/env python3
"""GTT - the one-page state of the project: gtt-domain/state.md.

  gtt_state.py            print the page
  gtt_state.py write      write gtt-domain/state.md, only when its content changed

Derived from the backlog, the ADRs and the delivery log: no model, no tokens, no clock. It changes only when the project does, so it
can be versioned and committed with the work: whoever reads the repository (a person, a chat that has no access to this machine)
starts from it and not from the whole history. It is operational context, never authority, evidence or a decision record."""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gtt_backlog  # noqa: E402

OUT = "gtt-domain/state.md"
LOG = "gtt-domain/delivery-log.jsonl"
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
EPICS_MAX, NEXT_MAX, DONE_MAX, DECISIONS_MAX = 20, 5, 5, 5


def clip(text, size=90):
    text = " ".join((text or "").split())
    return text if len(text) <= size else text[:size - 1].rstrip() + "…"


def adrs():
    """[(number, title, status, date)] of gtt-domain/adr/ADR-*.md, newest first."""
    found = []
    for path in sorted(glob.glob("gtt-domain/adr/ADR-[0-9]*.md")):
        try:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
        except OSError:
            continue
        head = re.search(r"^# (ADR-(\d+))\s*[—–:-]*\s*(.*)$", text, re.M)
        if not head:
            continue
        status = re.search(r"^- Status:\s*(.+)$", text, re.M)
        date = re.search(r"^- Date:\s*(\S+)", text, re.M)
        found.append((int(head.group(2)), f"{head.group(1)} — {clip(head.group(3), 70)}",
                      status.group(1).strip() if status else "no status", date.group(1) if date else ""))
    return sorted(found, reverse=True)


def log_lines():
    out = []
    try:
        with open(LOG, encoding="utf-8") as handle:
            for line in handle:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return [e for e in out if isinstance(e, dict)]


def render():
    """The page, or None when the backlog holds neither Epics nor Stories (a project that has not begun: nothing to say yet)."""
    if not os.path.isfile(gtt_backlog.DEFAULT):
        return None
    loaded = gtt_backlog.load(gtt_backlog.DEFAULT)
    if loaded is None or not (loaded[0] or loaded[1]):
        return None
    stories, epics = loaded
    normal = gtt_backlog.normal
    entries = log_lines()
    last = max((str(e.get("t", ""))[:10] for e in entries if DATE.match(str(e.get("t", "")))), default="")
    closed = {s["id"]: (DATE.search(s["fields"].get("Closed", "")) or [""])[0] for s in stories}

    lines = ["# Project state", "",
             "Derived by `.gtt/scripts/gtt-status.sh` from the backlog, the ADRs and the delivery log: never hand-edited, no clock, it changes",
             "only when the project does. Read it first; the full record is `gtt-domain/backlog.md`. Operational context, never authority:",
             "governed context and the ADRs prevail.", ""]
    if last:
        lines += [f"Last activity: {last}", ""]

    lines.append("## Epics")
    rows = gtt_backlog.execution_order(loaded)
    names = {e["id"]: e for e in epics}
    shown = rows[:EPICS_MAX]
    lines.append("In the order of execution (the person's list in `gtt-domain/order.md`, else what is under way, urgent and the backlog); those that cannot start say why.")
    for row in shown:
        epic = names[row["ref"]]
        own = [s for s in stories if s["epic"] == epic["id"] and normal(s["status"]) != "Cancelled"]
        done = sum(1 for s in own if normal(s["status"]) == "Done")
        why = ""
        if not row["can_start"]:
            why = " · waits: " + ", ".join(w.replace("_", " ").replace(":", " ") for w in row["why_not"] if not w.startswith("unknown_dep:"))
        lines.append(f"- {epic['id']} — {clip(epic['title'])}: {normal(epic['status']) or 'no status'} ({done}/{len(own)} Stories done){why}")
    if len(rows) > len(shown):
        lines.append(f"- … and {len(rows) - len(shown)} more open in the backlog")
    closed_n = len(epics) - len(rows)
    if closed_n:
        lines.append(f"- {closed_n} closed (Completed or Cancelled)")
    if not epics:
        lines.append("- none")

    now = [s for s in stories if normal(s["status"]) in ("In Progress", "Blocked")]
    lines += ["", "## Now"]
    for s in now:
        why = ""
        if normal(s["status"]) == "Blocked":
            why = ": " + clip(s["fields"].get("Blocked by", ""), 60) if s["fields"].get("Blocked by") else ""
        lines.append(f"- {s['id']} — {clip(s['title'])} ({normal(s['status'])}{why})")
    if not now:
        lines.append("- nothing in progress")

    by_id = {s["id"]: s for s in stories}
    upcoming = [by_id[ref] for ref in gtt_backlog.ready_planned(loaded)][:NEXT_MAX]
    lines += ["", "## Next"]
    for s in upcoming:
        lines.append(f"- {s['id']} — {clip(s['title'])} ({s['epic']})")
    if not upcoming:
        lines.append("- no Story planned")

    done = sorted((s for s in stories if normal(s["status"]) == "Done"), key=lambda s: (closed[s["id"]], s["id"]), reverse=True)[:DONE_MAX]
    lines += ["", "## Recently done"]
    for s in done:
        lines.append(f"- {s['id']} — {clip(s['title'])}" + (f" (closed {closed[s['id']]})" if closed[s["id"]] else ""))
    if not done:
        lines.append("- nothing closed yet")

    lines += ["", "## Decisions"]
    for _, title, status, date in adrs()[:DECISIONS_MAX]:
        lines.append(f"- {title} — {status}" + (f", {date}" if date else ""))
    chosen = [e for e in entries if e.get("kind") == "inbox" and e.get("key") == "decision" and e.get("actor") == "human"]
    for e in chosen[-DECISIONS_MAX:][::-1]:
        lines.append(f"- {e.get('id', '?')} {e.get('to', '')} by the person, {str(e.get('t', ''))[:10]}")
    if len(lines) and lines[-1] == "## Decisions":
        lines.append("- none recorded")
    return "\n".join(lines) + "\n"


def write():
    text = render()
    if text is None:
        return 0
    try:
        with open(OUT, encoding="utf-8") as handle:
            if handle.read() == text:
                return 0
    except OSError:
        pass
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    return 0


def main(argv):
    if len(argv) > 1 and argv[1] == "write":
        return write()
    if len(argv) > 1:
        print(__doc__, file=sys.stderr)
        return 2
    text = render()
    print(text if text is not None else "(no Epics or Stories yet: nothing to say)", end="" if text else "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
