#!/usr/bin/env python3
"""GTT - the Sonar link of what the agent names to the human.

  gtt_link.py REF [REF ...] [--json]     one line per ref that has a place in Sonar: `REF  URL`; a ref with none is left out

A report that says STORY-783, PROP-009 or REV-011 makes the person go and look for it. Sonar already has a place for each of these - the
Backlog for an Epic or a Story, the Inbox for a proposal, an idea or a review, Design for a decision, Health for a gap or a finding code -
and the page is addressed by its own address (`#/view=backlog&q=STORY-783`), so a link costs one call and nothing is searched or invented.

Sonar is raised only with `gtt sonar`, so the only address ever given is the exact one, with its port, of a server that is running now AND
says it holds this project: `gtt sonar` runs one server per project, and a port that answers for another project is not this one's. With no such
server nothing is printed and the person is told to run `gtt sonar`: never a file, never an address built by hand.

DATA-FREE HELPER: it reads what the project already knows (the pending events, to find the proposal a review is about) and decides nothing.
"""
import hashlib
import json
import os
import re
import sys
import urllib.parse
import urllib.request


def quote(value):
    return urllib.parse.quote(str(value), safe="")


def _review_entry(number):
    """The proposal or idea a REV is about, from its event file; None when it cannot be told."""
    try:
        import gtt_pending
        contract = gtt_pending.contract()
        for event in gtt_pending.events(contract):
            if event["kind"] == "REV" and int(event["number"]) == int(number):
                return event["fields"].get("entry")
    except Exception:
        return None
    return None


def _review_open(number):
    """True while the review still waits for the person: its card in the Plan holds the options (accept, urgent, low, park, reject)."""
    try:
        import gtt_pending
        contract = gtt_pending.contract()
        for event in gtt_pending.events(contract):
            if event["kind"] == "REV" and int(event["number"]) == int(number):
                return not event["attended"] and not event["answered"]
    except Exception:
        return False
    return False


def route(ref):
    """The address inside Sonar's page for a ref (`view=...&...`), or None when Sonar has no place for it."""
    r = ref.strip()
    if re.fullmatch(r"(?:EPIC|STORY)-[A-Za-z0-9]+", r):
        return f"view=backlog&q={quote(r)}"        # the Epics left the Plan: a Backlog from before 1.40 answers with the Plan on the same search
    if re.fullmatch(r"(?:PROP|IDEA)-\d+", r):
        return f"view=inbox&card={quote(r)}"
    m = re.fullmatch(r"REV-(\d+)", r)
    if m:
        if _review_open(m.group(1)):                   # waiting: the card with the buttons, not the entry's page (which only parks or rejects)
            name = f"REV-{int(m.group(1)):03d}"
            return f"view=plan&n={quote(name)}&at=need-{quote(name)}"
        entry = _review_entry(m.group(1))
        return f"view=inbox&card={quote(entry)}" if entry else "view=inbox"
    if re.fullmatch(r"(?:ASK|DEC)-\d+", r):
        return f"view=plan&n={quote(r)}&at=need-{quote(r)}"          # the very card, open
    if re.fullmatch(r"ADR-\d+", r):
        return "view=design&dt=adr"
    if re.fullmatch(r"(?:GAP|OBS)-\d+", r) or re.fullmatch(r"(?:GOV|DEF|DLV|GTT|CODE)-[A-Z0-9-]+", r):
        return f"view=health&hq={quote(r)}"
    return None


def gtt_home():
    return os.environ.get("GTT_HOME") or os.path.join(os.path.expanduser("~"), ".gtt")


def project_id(path):
    """The mark a Sonar server gives for a project it holds: a digest of its real folder (the CLI computes the same one)."""
    return hashlib.sha256(os.path.normcase(os.path.realpath(path)).encode("utf-8", "surrogateescape")).hexdigest()[:16]


def _port_of(path):
    try:
        with open(path, encoding="utf-8") as handle:
            port = int(json.load(handle)["port"])
        return port if 0 < port < 65536 else None
    except Exception:
        return None


def _holds(port, mark):
    """True when the server answering on `port` is a Sonar server that says it holds the project `mark`."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/_ping", timeout=0.6) as answer:
            said = json.loads(answer.read(65536))
            return answer.status == 200 and said.get("gtt") == "sonar" and mark in (said.get("projects") or [])
    except Exception:
        return False


def served_port(root="."):
    """The port of the running Sonar server that holds this project: its own first, else one opened over a folder that
    contains it. None when there is none."""
    folder = os.path.join(gtt_home(), "sonar", "servers")
    mark = project_id(root)
    own = f"{mark}.json"
    try:
        others = sorted(n for n in os.listdir(folder) if n.endswith(".json") and n != own)
    except OSError:
        return None
    for name in [own] + others:
        port = _port_of(os.path.join(folder, name))
        if port and _holds(port, mark):
            return port
    return None


def base():
    """(address up to the `#`, True) of the running Sonar of this project, or (None, False)."""
    port = served_port()
    return (f"http://127.0.0.1:{port}/", True) if port else (None, False)


def url_for(ref, prefix, served):
    """The link of one ref against an address `base()` gave, or None."""
    where = route(ref.strip().strip(".,;:()[]"))
    if where is None:
        return None
    if served:                                                       # a served page may hold several projects: say which
        where += "&repo=" + quote(os.path.abspath("."))
    return prefix + "#/" + where


def links(refs):
    """([(ref, url)], available): the refs that have a place, in the order given and without repeats."""
    prefix, served = base()
    if prefix is None:
        return [], False
    out, seen = [], set()
    for ref in refs:
        ref = (ref or "").strip().strip(".,;:()[]")
        if not ref or ref in seen:
            continue
        seen.add(ref)
        url = url_for(ref, prefix, served)
        if url:
            out.append((ref, url))
    return out, True


def main(argv):
    as_json = "--json" in argv
    refs = [a for a in argv[1:] if not a.startswith("--")]
    if not refs:
        print("usage: gtt-link.sh REF [REF ...] [--json]", file=sys.stderr)
        return 0
    found, available = links(refs)
    if not available:
        print("gtt-link: Sonar is not running for this project: the person raises it with `gtt sonar`, or lands on the card with `gtt sonar --at REF` (no link was made).  |  Sonar no está levantado para este proyecto: se levanta con `gtt sonar`, o abre la tarjeta con `gtt sonar --at REF`.", file=sys.stderr)
        return 0
    if as_json:
        print(json.dumps({"schema": 1, "links": [{"ref": r, "url": u} for r, u in found]}, indent=2, ensure_ascii=False))
    else:
        for ref, url in found:
            print(f"{ref}  {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
