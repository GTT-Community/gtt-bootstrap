#!/usr/bin/env python3
"""GTT - the person's order of execution: gtt-domain/order.md.

  gtt_order.py show [--json]                                  the order, what comes next and why an Epic is skipped (read by anyone)
  gtt_order.py set --sha SHA (--list EPIC-n,EPIC-n | --clear) [--via V] [--apply]
                                                              the person's act: save the whole list. SHA is the one of the list that was seen
                                                              (`show`); a list that changed meanwhile is refused and nothing is written. Without
                                                              --apply it writes nothing and says the effect: dates and dependencies
  gtt_order.py move EPIC-n (--first | --last | --before EPIC-m | --after EPIC-m | --out) --sha SHA [--via V] [--apply]
                                                              the same act, for one Epic: the list is worked out here from the one saved
  gtt_order.py ask [--via V] [--ade A] [--apply]              the agent opens the question of the order (no free text: the engine writes it)
  gtt_order.py check                                          the engine's checks (the list is well formed)

The list lives in its own file because the agent writes the backlog every day and must not be able to write this: the engine writes
`gtt-domain/order.md`, only inside an act of the person (`set`, `move`, or the answer to the question of the order). One function says what
comes next for everything in GTT: `gtt_backlog.execution_order`. A list may be partial; what is not in it comes after, by priority.
An Epic that is Completed or Cancelled leaves the list at its next save. Exit 0 = ok, 1 = refused, 3 = the list changed since it was shown,
4 = a person's proof is missing."""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

import gtt_backlog as bl  # noqa: E402
import gtt_human  # noqa: E402

FILE = bl.ORDER_FILE
EN = {"title": "# Execution order", "intro": "A person decides this, in Sonar or with `gtt order`. The agent reads it and never changes it.",
      "decided": "Decided", "by": "by"}
ES = {"title": "# Orden de ejecución", "intro": "Lo decide una persona, en Sonar o con `gtt order`. El agente lo lee y no lo cambia.",
      "decided": "Decidido", "by": "por"}
DECIDED = re.compile(r"^(?:Decided|Decidido):\s*(.+?)\s*$", re.M)


def language():
    try:
        value = (json.load(open(".gtt/methodology.json", encoding="utf-8")) or {}).get("language")
    except (OSError, ValueError):
        value = None
    return value if value in ("en", "es") else "en"


def emit(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def today():
    return datetime.date.today().isoformat()


def read_list():
    return bl.order_list(FILE)


def sha_of(refs=None):
    return bl.order_sha(read_list() if refs is None else refs)


def decided():
    """{by, at, via, text} of the `Decided` line, or None."""
    try:
        with open(FILE, encoding="utf-8") as handle:
            found = DECIDED.search(handle.read())
    except OSError:
        return None
    if not found:
        return None
    parts = [p.strip() for p in found.group(1).split("·")]
    return {"by": parts[0] if parts else "", "at": parts[1] if len(parts) > 1 else "", "via": parts[2] if len(parts) > 2 else "", "text": found.group(1)}


def write_list(refs, who, via):
    """The only writer of gtt-domain/order.md. An empty list removes the file. Atomic."""
    refs = [r for r in dict.fromkeys(refs)]
    if not refs:
        try:
            os.remove(FILE)
        except OSError:
            pass
        return
    t = ES if language() == "es" else EN
    text = "\n".join([t["title"], "", t["intro"], "", "```gtt-order", *refs, "```", "",
                      f"{t['decided']}: {who or '?'} · {today()} · {via or 'cli'}", ""])
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = FILE + ".gtt-tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    os.replace(tmp, FILE)


def human_name():
    try:
        import gtt_inbox
        return gtt_inbox.human_name(None) or "?"
    except (Exception, SystemExit):
        return os.environ.get("GTT_BY") or "?"


def door_name(via):
    return {"sonar": "Sonar", "cli": "gtt", "chat": "chat"}.get((via or "cli").lower(), via or "cli")


# ------------------------------------------------------------------------------------------------ what the order says

def explain(row, epics):
    """One short reason an Epic that cannot start is skipped, in plain words."""
    title = {e["id"]: e for e in epics}
    out = []
    for why in row["why_not"]:
        kind, _, arg = why.partition(":")
        if kind == "proposed":
            out.append("waits for your approval")
        elif kind == "depends":
            out.append(f"depends on {arg}, which is not finished")
        elif kind == "blocked":
            out.append("its Stories are blocked")
        elif kind == "no_ready_story":
            out.append("has no Story ready")
        elif kind == "waits_human":
            out.append(f"{arg} waits for you")
        elif kind == "unknown_dep":
            out.append(f"`Depends on` names {arg}, which does not exist")
    return "; ".join(out)


def waits_of(findings):
    """The Stories that wait for the person (a definition finding that is theirs): skipped for the next that can start. One reading for every part of GTT."""
    return {f["ref"] for f in findings or [] if f.get("plane") == "definition" and f.get("owner") == "human" and str(f.get("ref") or "").startswith("STORY-")}


def view(loaded=None, hypothetical=None, waits=None):
    """What `show` says, as data: the list and its sha, who decided it, the Epics in the order they are taken with where each stands."""
    if loaded is None:
        loaded = bl.load(bl.DEFAULT)
    if loaded is None:
        return {"schema": 1, "kind": "gtt-order", "list": [], "sha": sha_of([]), "epics": [], "next": None}
    stories, epics = loaded
    rows = bl.execution_order(loaded, hypothetical=hypothetical, waits=waits)
    names = {e["id"]: e for e in epics}
    listed = read_list()
    meta = decided()
    first = next((r for r in rows if r["can_start"] and r["lane"] not in bl.busy_fronts(loaded)), None)
    return {"schema": 1, "kind": "gtt-order", "list": listed, "sha": bl.order_sha(listed),
            "decided_by": (meta or {}).get("by"), "decided_at": (meta or {}).get("at"), "decided_via": (meta or {}).get("via"),
            "next": {"epic": first["ref"], "story": first["next_story"], "via": first["via"]} if first else None,
            "epics": [{"ref": r["ref"], "title": (names.get(r["ref"]) or {}).get("title"), "pos": r["pos"], "via": r["via"], "listed": r["listed"],
                       "lane": r["lane"], "can_start": r["can_start"], "why_not": r["why_not"], "reason": explain(r, epics),
                       "next_story": r["next_story"]} for r in rows],
            "dead": [r for r in listed if r not in names or bl.normal(names[r]["status"]) in bl.CLOSED_EPIC]}


def cmd_show(args):
    data = view()
    if args.json:
        emit(data)
        return 0
    if not data["epics"]:
        print("gtt-order: no open Epic in gtt-domain/backlog.md: nothing to order")
        return 0
    if data["list"]:
        by = f" ({data['decided_by']}, {data['decided_at']})" if data.get("decided_by") else ""
        print(f"Your order{by}: " + ", ".join(data["list"]))
    else:
        print("No order written: the agent follows what is under way, then urgent, then the backlog (by priority).")
    for r in data["epics"]:
        mark = {"in_progress": "under way", "urgent": "urgent", "list": "your order", "backlog": "backlog"}[r["via"]]
        line = f"  {r['pos']:>3}  {r['ref']}  {mark}"
        if r["can_start"]:
            line += f"  next: {r['next_story']}" if r["next_story"] else ""
        else:
            line += f"  skipped: {r['reason']}"
        print(line)
    if data["next"]:
        print(f"Next: {data['next']['story']} (in {data['next']['epic']})")
    else:
        print("Next: nothing can start now")
    for ref in data["dead"]:
        print(f"  {ref} is in the list but is closed or does not exist: it leaves the list at the next save")
    print(f"sha {data['sha']}")
    return 0


def changed_text():
    """The line a session already open hears when the order changed: what comes after the Story under way, or what comes next. '' when nothing can start."""
    loaded = bl.load(bl.DEFAULT)
    if loaded is None:
        return ""
    stories, _epics = loaded
    rows = bl.execution_order(loaded)
    working = [x for x in stories if bl.normal(x["status"]) == "In Progress"]
    mine = {x["epic"] for x in working}
    after = next((r for r in rows if r["can_start"] and r["ref"] not in mine and r["lane"] not in bl.busy_fronts(loaded)), None) or \
        next((r for r in rows if r["can_start"] and r["ref"] not in mine), None)
    if after is None:
        return ""
    if working:
        return f"The order changed: after {working[0]['id']} comes {after['ref']} (its Story {after['next_story']}). Do not leave {working[0]['id']} half done."
    return f"The order changed: {after['ref']} comes next (Story {after['next_story']})."


def skipped_text(passed, chosen, spanish):
    """«EPIC-110 espera tu aprobación; sigo con EPIC-111.»: said by the next action when the Epics of the person's list before the chosen one cannot start."""
    parts = []
    for r in passed[:3]:
        reasons = [w for w in r["why_not"] if not w.startswith(("waits_human:", "unknown_dep:"))]
        if not reasons:
            continue
        kind, _, arg = reasons[0].partition(":")
        words = {"proposed": ("espera tu aprobación", "waits for your approval"),
                 "depends": (f"depende de {arg}, que no terminó", f"depends on {arg}, which is not done"),
                 "blocked": ("tiene historias bloqueadas", "has blocked Stories"),
                 "no_ready_story": ("no tiene historia lista", "has no Story ready")}[kind]
        parts.append(f"{r['ref']} " + (words[0] if spanish else words[1]))
    if not parts:
        return ""
    return "; ".join(parts) + (f"; sigo con {chosen['ref']}. " if spanish else f"; going on with {chosen['ref']}. ")


# ------------------------------------------------------------------------------------------------ the proposal and its question

def proposal(loaded=None):
    """The whole order GTT proposes: what is under way, urgent first, then what unblocks others, then the backlog, always after what each depends on.
    It is `execution_order` without the person's list: the engine computes it, never the agent."""
    return [r["ref"] for r in bl.execution_order(loaded, order=[])]


def plan(rows, loaded, waits=None):
    """None, or {refs, first, candidates, sha}: the question of the order is due. It is due when the person's list holds nothing that can start,
    what comes next is not an Epic already under way (never between the Stories of one Epic) and two or more Epics could be the next."""
    busy = bl.busy_fronts(loaded)
    free = [r for r in rows if r["can_start"] and r["lane"] not in busy]
    if not free or any(r["listed"] and r["can_start"] for r in rows) or free[0]["in_progress"]:
        return None
    candidates = [r["ref"] for r in free if not r["in_progress"]]
    if len(candidates) < 2:
        return None
    refs = proposal(loaded)
    state = [(r["ref"], r["can_start"], r["via"]) for r in rows]
    sha = hashlib.sha256(json.dumps([refs, state], sort_keys=True).encode("utf-8")).hexdigest()[:16]
    return {"refs": refs, "first": free[0]["ref"], "candidates": candidates, "sha": sha}


def open_order_asks(c=None):
    import gtt_pending as gp
    c = c or gp.contract()
    return [e for e in gp.events(c) if e["kind"] == "ASK" and e["fields"].get("order") and not e["attended"]], c


def ask_hint(rows, chosen, spanish, loaded=None):
    """What the next action adds when the order must be asked: the way to ask it once (or that it is asked), and that work goes on with the first
    Epic meanwhile. Empty when the list answers it."""
    loaded = loaded or bl.load(bl.DEFAULT)
    found = plan(rows, loaded)
    if found is None:
        return ""
    try:
        asks, _c = open_order_asks()
    except (Exception, SystemExit):
        asks = []
    mine = [a for a in asks if a["fields"].get("order") == found["sha"]]
    first = ", ".join(found["candidates"][:4])
    if mine:
        return (f"La pregunta del orden (ASK-{mine[0]['number']:03d}) sigue abierta: mientras no responda, sigue con {found['first']}, la recomendada, y no escribas ninguna lista." if spanish else
                f"The question of the order (ASK-{mine[0]['number']:03d}) is open: until it is answered, go on with {found['first']}, the recommended one, and write no list.")
    return (f"Sin orden para lo que sigue y {len(found['candidates'])} Épicas podrían ir ahora ({first}): pregúntalo una sola vez con "
            f"`bash .gtt/scripts/gtt-order.sh ask --apply` y, mientras no responda, sigue con {found['first']} (la recomendada) sin escribir ninguna lista." if spanish else
            f"There is no order for what comes next and {len(found['candidates'])} Epics could go now ({first}): ask it once with "
            f"`bash .gtt/scripts/gtt-order.sh ask --apply` and, until it is answered, go on with {found['first']} (the recommended one), writing no list.")


def texts(found, spanish):
    refs = found["refs"]
    show = ", ".join(refs[:3]) + ("…" if len(refs) > 3 else "")
    first = found["first"]
    if spanish:
        return {
            "header": "Orden de las Épicas",
            "question": "¿En qué orden sigo con las Épicas?",
            "why": "Tu orden no dice cuál sigue; sin respuesta sigo con la primera.",
            "context": f"Terminé una Épica y no hay ninguna de tu lista que pueda empezar. Pueden ir ahora {len(found['candidates'])} Épicas ({', '.join(found['candidates'][:4])}). "
                       "Propongo un orden: lo urgente, lo que destraba a otras y después el del backlog, con lo que otra necesita antes.",
            "options": [f"Sigue este orden: {show} | Escribo la lista de {len(refs)} Épicas y no vuelvo a preguntar; sin respuesta sigo solo con {first}",
                        f"Solo {first}, y después me preguntas | Sigo con {first}, no escribo ninguna lista y pregunto al terminarla",
                        f"Lo ordeno yo en Sonar | Sigo con {first} mientras tanto y espero tu lista; no escribo nada"]}
    return {
        "header": "Epic order",
        "question": "In what order should I take the Epics?",
        "why": "Your order does not say which is next; with no answer I take the first.",
        "context": f"I finished an Epic and none in your list can start. {len(found['candidates'])} Epics could go now ({', '.join(found['candidates'][:4])}). "
                   "I propose an order: what is urgent, what unblocks others, then the backlog's, with what another needs first.",
        "options": [f"Follow this order: {show} | I write the list of {len(refs)} Epics and do not ask again; with no answer I take only {first}",
                    f"Only {first}, then ask me | I take {first}, write no list and ask when it is done",
                    f"I will order it in Sonar | I take {first} meanwhile and wait for your list; I write nothing"]}


def cmd_ask(args):
    """The agent asks the order once, with the engine's own words: no free text goes in."""
    import gtt_pending as gp
    c = gp.contract()
    loaded = bl.load(bl.DEFAULT)
    if loaded is None:
        print("gtt-order: no backlog", file=sys.stderr)
        return 1
    close_stale(c, loaded)
    found = plan(bl.execution_order(loaded), loaded)
    if found is None:
        print("gtt-order: the order does not need asking now (the list says what comes next, or there is only one candidate)")
        return 0
    asks, _c = open_order_asks(c)
    if any(a["fields"].get("order") == found["sha"] for a in asks):
        print(f"gtt-order: the question is already open (ASK-{asks[0]['number']:03d})")
        return 0
    if len([e for e in gp.events(c) if e["kind"] == "ASK" and not e["attended"] and not e["answered"]]) >= c["limits"]["max_open_asks"]:
        print("gtt-order: the person has questions open already; the order is asked later (until then the first Epic goes on)")
        return 0
    spanish = language() == "es"
    spec = texts(found, spanish)
    terms = []
    number = gp.next_number(c)
    text = gp.render_ask(number, {"type": "product", "question": spec["question"], "why": spec["why"], "context": spec["context"], "terms": terms,
                                  "cites": [], "options": spec["options"], "recommended": 1, "blocks": None, "header": spec["header"], "order": found["sha"]}, c)
    ok, path = gp.create(text, number, c, args.apply)
    if not ok:
        return 1
    print(f"gtt-order: {'created' if args.apply else 'dry run - would create'} {path}")
    if not args.apply:
        print("(nothing written; re-run with --apply)")
    elif args.via:
        import gtt_agent
        gtt_agent.log("order.ask", f"ASK-{number:03d}", args.via, args.ade)
    return 0


def close_stale(c, loaded=None):
    """An open question of the order whose proposal no longer holds (the backlog moved on, or the list was written another way) is closed:
    nobody is asked about a situation that is gone. Returns the refs closed."""
    import gtt_pending as gp
    loaded = loaded or bl.load(bl.DEFAULT)
    asks, _c = open_order_asks(c)
    if not asks:
        return []
    found = plan(bl.execution_order(loaded), loaded) if loaded else None
    closed = []
    for ev in asks:
        if ev["answered"] and not ev["attended"]:
            continue                                # answered: its own answer settles it
        if found is None or ev["fields"].get("order") != found["sha"]:
            gp.mark(ev, c, "-", what="stale")
            closed.append(f"ASK-{ev['number']:03d}")
    return closed


def apply_answer(ev, option, who, via, c):
    """The answer to the question of the order, in the person's act. Option 1 writes the whole list as the engine computes it NOW; if the
    situation changed since the question was opened (its sha) nothing is written and a new question opens. Options 2 and 3, and any other
    answer, write nothing. Returns (ok, message, where)."""
    loaded = bl.load(bl.DEFAULT)
    found = plan(bl.execution_order(loaded), loaded) if loaded else None
    if option == 1:
        if found is None or ev["fields"].get("order") != found["sha"]:
            import gtt_pending as gp
            gp.mark(ev, c, "-", what="stale")
            again = None
            if found is not None:
                spec = argparse.Namespace(apply=True, via=None, ade=None)
                cmd_ask(spec)
                asks, _c = open_order_asks(c)
                again = asks[-1]["number"] if asks else None
            return False, ("the list of the question is no longer the one that applies (the backlog changed): nothing was written" +
                           (f"; a new question is open (ASK-{again:03d})" if again else "")), None
        write_list(found["refs"], who, door_name(via))
        return True, f"gtt-domain/order.md written: {len(found['refs'])} Epics, first {found['first']}", FILE
    return True, ("nothing written: " + ("the agent takes only the first Epic and asks again when it ends" if option == 2 else
                                         "the person orders in Sonar") if option in (2, 3) else "nothing written"), "-"


# ------------------------------------------------------------------------------------------------ the person's act

def parse_list(text):
    refs = [r.strip().upper() for r in re.split(r"[,\s]+", text or "") if r.strip()]
    return refs


def refuse(code, message, **fields):
    print(json.dumps(dict({"ok": False, "error": message}, **fields), ensure_ascii=False))
    print(f"gtt-order: {message}", file=sys.stderr)
    return code


def clean_list(refs, loaded):
    """(refs, error): known Epics only; closed ones leave the list."""
    epics = {e["id"]: e for e in loaded[1]}
    out = []
    for ref in refs:
        if not bl.ORDER_REF.match(ref):
            return None, f"`{ref}` is not an Epic (EPIC-n)"
        if ref not in epics:
            return None, f"{ref} is not in {bl.DEFAULT}"
        if bl.normal(epics[ref]["status"]) in bl.CLOSED_EPIC:
            continue
        if ref not in out:
            out.append(ref)
    return out, None


def effect(new, loaded):
    """The effect of saving `new`, computed by the plan and written nowhere: the first Epic, the dates that move, the dependencies the list breaks."""
    before = view(loaded)
    after = view(loaded, hypothetical={"order": new})
    rows = {r["ref"]: r for r in after["epics"]}
    breaks = []
    stories, epics = loaded
    for e in epics:
        if e["id"] in new:
            for d in bl.EPIC_REF.findall(e["fields"].get("Depends on", "")):
                if d in rows and rows[d]["pos"] > rows[e["id"]]["pos"] and bl.normal(next(x for x in epics if x["id"] == d)["status"]) not in bl.CLOSED_EPIC:
                    breaks.append({"epic": e["id"], "depends_on": d})
    dates = None
    try:
        import gtt_delivery as dl
        dates = dl.effect_of({"order": new})
    except (Exception, SystemExit):
        dates = None
    return {"next_before": before["next"], "next_after": after["next"], "moves": (dates or {}).get("moves", []),
            "eta_before": (dates or {}).get("eta_before"), "eta_after": (dates or {}).get("eta_after"),
            "has_dates": bool(dates and dates.get("estimated")), "breaks": breaks}


def save(new, sha, via, apply, bind):
    loaded = bl.load(bl.DEFAULT)
    if loaded is None:
        return refuse(2, f"cannot read {bl.DEFAULT}")
    clean, problem = clean_list(new, loaded)
    if problem:
        return refuse(1, problem)
    if sha != sha_of():
        print(json.dumps({"ok": False, "stale": True, "error": "STALE: the order changed while you were choosing"}))
        print("gtt-order: STALE - the saved order is not the one that was shown; nothing was written.", file=sys.stderr)
        return 3
    found = effect(clean, loaded)
    if not apply:
        emit({"ok": True, "dry_run": True, "list": clean, "sha": sha, "effect": found})
        return 0
    gtt_human.require("order.set", bind=bind)
    write_list(clean, human_name(), door_name(via))
    try:
        import gtt_activity
        gtt_activity.human(via or "cli", "order.set", None)
    except Exception:
        pass
    try:
        import gtt_pending as gp
        close_stale(gp.contract(), loaded)
    except (Exception, SystemExit):
        pass
    emit({"ok": True, "list": clean, "sha": sha_of(), "effect": found})
    return 0


def cmd_set(args):
    if bool(args.clear) == bool(args.list):
        return refuse(1, "give the whole list (--list EPIC-n,EPIC-m) or --clear")
    new = [] if args.clear else parse_list(args.list)
    bind = {"sha": args.sha, "list": args.list if not args.clear else None, "clear": "true" if args.clear else None}
    return save(new, args.sha, args.via, args.apply, bind)


def cmd_move(args):
    loaded = bl.load(bl.DEFAULT)
    if loaded is None:
        return refuse(2, f"cannot read {bl.DEFAULT}")
    ref = args.ref.upper()
    current = [r for r in read_list() if r != ref]
    if ref not in {e["id"] for e in loaded[1]}:
        return refuse(1, f"{ref} is not in {bl.DEFAULT}")
    if args.out:
        new = current
    elif args.first:
        new = [ref] + current
    elif args.last:
        new = current + [ref]
    else:
        anchor = (args.before or args.after or "").upper()
        if anchor not in current:
            if anchor not in {e["id"] for e in loaded[1]}:
                return refuse(1, f"{anchor} is not in {bl.DEFAULT}")
            current = [r["ref"] for r in bl.execution_order(loaded) if r["ref"] != ref]      # next to an Epic that is not listed: the whole order as it is, written
        at = current.index(anchor) + (1 if args.after else 0)
        new = current[:at] + [ref] + current[at:]
    return save(new, args.sha, args.via, args.apply, {"sha": args.sha, "list": ",".join(new) if new else None, "clear": "true" if not new else None})


def cmd_check(_args):
    refs = read_list()
    loaded = bl.load(bl.DEFAULT)
    if loaded is None:
        return 0
    known = {e["id"]: e for e in loaded[1]}
    for ref in refs:
        if ref not in known:
            print(f"gtt-order: NOTE - {ref} is in the order and not in the backlog; it is ignored")
        elif bl.normal(known[ref]["status"]) in bl.CLOSED_EPIC:
            print(f"gtt-order: NOTE - {ref} is closed; it leaves the order at the next save")
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description="GTT order of execution")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("show"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("set"); p.add_argument("--sha", required=True); p.add_argument("--list"); p.add_argument("--clear", action="store_true")
    p.add_argument("--via"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("move"); p.add_argument("ref"); p.add_argument("--sha", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--first", action="store_true"); g.add_argument("--last", action="store_true"); g.add_argument("--out", action="store_true")
    g.add_argument("--before"); g.add_argument("--after")
    p.add_argument("--via"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("ask"); p.add_argument("--via"); p.add_argument("--ade"); p.add_argument("--apply", action="store_true")
    p = sub.add_parser("check")
    args = parser.parse_args(argv)
    return {"show": cmd_show, "set": cmd_set, "move": cmd_move, "ask": cmd_ask, "check": cmd_check}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
