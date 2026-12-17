#!/usr/bin/env python3
"""GTT - pending events (UserPromptSubmit hook).

On every message of the human it does these small things and nothing else:

  1. keeps the human's last messages, locally (.gtt/local/prompts.jsonl), so that an answer the agent records
     from the chat can be checked against their exact words (gtt-pending.sh record --quote);
  2. opens a new turn, so that the notice (gtt-pending.sh notice --report) is shown once per turn at most;
  3. tells the agent, in a few lines, what waits in gtt-domain/pending/: an answer to apply and mark, the events it
     may record an answer to, and - when something blocks and 24 h have passed - that the notice is overdue;
  4. tells the agent when something new in the inbox waits on it (an idea to triage, an accepted proposal with no
     package), so that what the person left in Sonar reaches a session that is already open.

It says nothing when there is nothing to say, and it does not repeat itself inside a session unless what is pending
changed, a new entry reached the inbox (or one became urgent) or the 24 h reminder is due. The logic lives in
.gtt/scripts/gtt_pending.py and gtt_project.py and the texts of the events in .gtt/contract/pending.json.

Exit 0 always. A broken hook must never block a prompt from being submitted.
"""

import hashlib
import json
import os
import sys

SCRIPTS = os.path.join(".gtt", "scripts")


def inbox_notice(state, session) -> str:
    """What reached the inbox since this session was last told: each entry once, and once more if it becomes urgent."""
    try:
        import gtt_project
        inbox = gtt_project.inbox_state()
        if not inbox:
            return ""
        urgent = set(inbox["now"]) | set(inbox["urgent"])
        waiting = inbox["new"] + inbox["accepted"]
        keys = {ref: ref + ("!" if ref in urgent else "") for ref in waiting}
        told = state.setdefault("inbox_told", {})
        before = told.pop(session, [])
        told[session] = sorted(keys.values())
        for old in list(told)[:-5]:
            told.pop(old)
        fresh = [ref for ref in waiting if keys[ref] not in before]
        if not fresh:
            return ""

        def named(refs):
            return ", ".join(refs[:6]) + (" and more" if len(refs) > 6 else "")

        parts = []
        for kind, verb in (("new", "triage"), ("accepted", "prepare the package of")):
            refs = [ref for ref in fresh if ref in inbox[kind]]
            if refs:
                parts.append(f"{verb} {named(refs)}")
        now = [ref for ref in fresh if ref in urgent]
        when = (f"{named(now)} is urgent: handle it in this answer; any other one at your next cut point." if now else
                "At your next cut point (no Story of yours In Progress): do not interrupt a Story for it.")
        return (f"Inbox: {'; '.join(parts)} (skill gtt-propose-change; `bash .gtt/scripts/gtt-inbox.sh list`). {when} "
                f"It decides nothing: the human does.")
    except (Exception, SystemExit):
        return ""


def order_notice(state, session) -> str:
    """The person changed the order of the Epics (gtt-domain/order.md) while this session was open: one line, once. The first message of a
    session says nothing: its next action already carries the order."""
    try:
        import gtt_backlog
        sha = gtt_backlog.order_sha(gtt_backlog.order_list())
        told = state.setdefault("order_told", {})
        before = told.get(session)
        told[session] = sha
        for old in list(told)[:-5]:
            told.pop(old)
        if before is None or before == sha:
            return ""
        import gtt_order
        return gtt_order.changed_text()
    except (Exception, SystemExit):
        return ""


def say(text) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}}))


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except Exception:
        return 0
    if not os.path.isfile(os.path.join(".gtt", "contract", "pending.json")):
        return 0
    try:
        sys.path.insert(0, SCRIPTS)
        sys.dont_write_bytecode = True
        import gtt_pending as engine

        c = engine.contract()
        session = str(event.get("session_id") or "unknown")
        prompt = str(event.get("prompt") or "")
        if prompt:
            engine.store_prompt(prompt, c)
        state = engine.begin_turn(session, prompt, c)

        # A migration of the project's gtt-domain, said to a session that was already open when the Bootstrap was updated (one that
        # starts reads it in its next action). Once per session; a message that finds nothing to say reads one small file.
        migrate = ""
        try:
            import gtt_domain_migrate
            migrate = gtt_domain_migrate.prompt_notice(session)
        except Exception:
            migrate = ""
        # What does not come from gtt-domain/pending/, said whether or not something waits there.
        other = " ".join(t for t in (inbox_notice(state, session), migrate, order_notice(state, session)) if t)
        engine.save_state(c, state)
        s = engine.summary(c)
        open_events = s["asks"] + s["decisions"]
        if not open_events and not s["to_apply"]:
            if other:
                say("GTT: " + other)
            return 0
        apply_lines = [f"{r['id']} is answered («{r['answer'][:60]}»): apply it where it belongs, cite it there, then "
                       f"`bash .gtt/scripts/gtt-pending.sh done {r['number']} --in <where> --apply`." for r in s["to_apply"]]
        wait_lines = []
        if open_events:
            names = ", ".join(r["id"] for r in open_events)
            wait_lines.append(f"Waiting for the human: {names}. If their message answers one, write it down with "
                              f"`bash .gtt/scripts/gtt-pending.sh record <n> <answer> --quote \"<their exact words>\" --apply` "
                              f"(`record all ok` for «ok» to every decision; a pasted block that starts `Respuesta para GTT:` goes through `bash .gtt/scripts/gtt-consult.sh answers --text '<block>' --apply`); never write the answer yourself. If you have not shown them yet, show the open questions "
                              f"to the human in the chat as one batch: run `bash .gtt/scripts/gtt-pending.sh show` and show its output. The files are the "
                              f"silent record: do not announce them.")
        due = engine.reminder_due(c, state)
        # What waits for the human is said once per session unless it changes; an answer to apply is said every turn.
        digest = hashlib.sha256("\n".join(wait_lines).encode("utf-8")).hexdigest()[:12]
        seen = state.setdefault("sessions", {})
        if seen.get(session) == digest and not due:
            wait_lines = []
        seen[session] = digest
        for old in list(seen)[:-5]:
            seen.pop(old)
        lines = apply_lines + wait_lines
        if due:
            lines.append("The human has not seen the pending block for 24 h and something blocks: end your report with "
                         "`bash .gtt/scripts/gtt-pending.sh show`, shown in the chat.")
        engine.save_state(c, state)
        if lines:
            say("GTT pending: " + " ".join(lines) + ((" GTT: " + other) if other else ""))
        elif other:
            say("GTT: " + other)
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
