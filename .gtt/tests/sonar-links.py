#!/usr/bin/env python3
"""A report that names something carries its Sonar link (gtt-link.sh) and the pending questions come with theirs.

  K1  every kind of ref has its place in Sonar and a ref with none is left out
  K2  the address: only the exact one, with its port, of a running server that says it holds THIS project; with no such server, no link - never a file
  K6  several projects at once: each gets the port of its own Sonar and never another's; the session line never offers a file
  K3  a review opens the card of the entry it is about
  K4  `gtt-pending.sh show` carries the link of each open question and review, and stays as it was when there is none to give
  K5  the contract every ADE reads says it

  python3 .gtt/tests/sonar-links.py [--project .] [--keep]
Exit 0 = every check held, 1 = at least one failed.
"""
import argparse
import http.server
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("acc", os.path.join(HERE, "bootstrap-acceptance.py"))
acc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acc)
write, bash = acc.write, acc.bash


def check(label, cond, detail=""):
    assert isinstance(label, str), "check(label, condition): the label comes first"
    acc.check(bool(cond), label, detail)


class Ping(http.server.BaseHTTPRequestHandler):
    """A stand-in Sonar server: it answers the ping saying which projects it holds."""

    def do_GET(self):
        body = json.dumps({"gtt": "sonar", "projects": self.server.projects}).encode() if self.path == "/_ping" else b"x"
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def sonar(projects):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Ping)
    server.projects = projects
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def stop(server):
    server.shutdown()
    server.server_close()


def announce(home, name, port):
    write(os.path.join(home, "sonar", "servers", name + ".json"), json.dumps({"pid": 1, "port": port}))


def link(cwd, *refs, home=None):
    env = dict(os.environ)
    if home:
        env["GTT_HOME"] = home
    done = subprocess.run(["bash", ".gtt/scripts/gtt-link.sh", *refs], cwd=cwd, capture_output=True, text=True, env=env)
    return done.returncode, done.stdout, done.stderr


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default=".")
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()
    project = os.path.abspath(args.project)
    tmp = tempfile.mkdtemp(prefix="gtt-sonar-links-")
    here = os.getcwd()
    server = None
    try:
        # K1 ----------------------------------------------------------------------------------------------------
        print("K1  a place in Sonar for each kind of ref")
        sys.path.insert(0, os.path.join(project, ".gtt", "scripts"))
        import gtt_link
        cases = {"STORY-783": "view=backlog&q=STORY-783", "STORY-ALR22c": "view=backlog&q=STORY-ALR22c", "EPIC-032": "view=backlog&q=EPIC-032",
                 "PROP-009": "view=inbox&card=PROP-009", "IDEA-004": "view=inbox&card=IDEA-004", "ASK-003": "view=plan&n=ASK-003&at=need-ASK-003",
                 "DEC-012": "view=plan&n=DEC-012&at=need-DEC-012", "ADR-013": "view=design&dt=adr", "GAP-006": "view=health&hq=GAP-006",
                 "GOV-GAP": "view=health&hq=GOV-GAP", "DLV-NO-PLAN": "view=health&hq=DLV-NO-PLAN"}
        for ref, want in cases.items():
            check(f"{ref} -> {want}", gtt_link.route(ref) == want, str(gtt_link.route(ref)))
        check("a ref that is not Sonar's is left out", gtt_link.route("P-783-1") is None and gtt_link.route("src/app.ts") is None and gtt_link.route("") is None)

        # K2 ----------------------------------------------------------------------------------------------------
        print("K2  the address")
        p = acc.fresh(project, tmp, "link")
        home = os.path.join(tmp, "home")
        os.makedirs(os.path.join(home, "sonar"))
        mark = gtt_link.project_id(p)
        rc, out, err = link(p, "STORY-1", home=home)
        check("with no Sonar running there is no link, and the person is told to raise it with `gtt sonar`", rc == 0 and out == "" and "gtt sonar" in err, out + err)
        write(os.path.join(p, ".gtt", "local", "sonar.html"), "<html></html>")
        rc, out, err = link(p, "STORY-1", home=home)
        check("a static page on disk gives no link either: never a file", out == "" and "file://" not in out + err, out + err)
        server = sonar([mark])
        port = server.server_address[1]
        announce(home, mark, port)
        rc, out, err = link(p, "STORY-1", "EPIC-2", "nonsense", "STORY-1", home=home)
        lines = out.strip().splitlines()
        check("with this project's Sonar running: the exact address with its port, naming the project, one line per ref that has a place, without repeats",
              len(lines) == 2 and lines[0].startswith(f"STORY-1  http://127.0.0.1:{port}/#/view=backlog&q=STORY-1&repo=") and "file://" not in out, out + err)
        rc, out, err = link(p, "--json", "PROP-1", home=home)
        check("--json is machine readable", json.loads(out)["links"][0]["ref"] == "PROP-1", out)
        stop(server)
        server = None
        rc, out, err = link(p, "STORY-1", home=home)
        check("a server that stopped answering gives no link", out == "" and "gtt sonar" in err, out + err)

        # K6 ----------------------------------------------------------------------------------------------------
        print("K6  several projects at once")
        names = ["one", "two", "three", "four"]
        many = {n: acc.fresh(project, tmp, "multi-" + n) for n in names}
        multi = os.path.join(tmp, "home-multi")
        servers = {n: sonar([gtt_link.project_id(many[n])]) for n in names}
        for n in names:
            announce(multi, gtt_link.project_id(many[n]), servers[n].server_address[1])
        got = {n: link(many[n], "STORY-1", home=multi)[1] for n in names}
        check("four projects, four Sonars: each gets the port of its own", all(got[n].startswith(f"STORY-1  http://127.0.0.1:{servers[n].server_address[1]}/") for n in names), str(got))
        announce(multi, gtt_link.project_id(many["one"]), servers["two"].server_address[1])
        rc, out, err = link(many["one"], "STORY-1", home=multi)
        check("a port that now answers for another project is never given as this one's", out == "" and "gtt sonar" in err, out + err)
        folder = sonar([gtt_link.project_id(many["one"]), gtt_link.project_id(many["three"])])
        announce(multi, "f-0000000000000000", folder.server_address[1])
        rc, out, err = link(many["one"], "STORY-1", home=multi)
        check("a Sonar opened over a folder that holds the project serves for its link", f":{folder.server_address[1]}/" in out and "repo=" in out, out + err)
        rc, out, err = link(many["three"], "STORY-1", home=multi)
        check("and the project's own Sonar is preferred to it", f":{servers['three'].server_address[1]}/" in out, out + err)

        def session_line(where):
            done = subprocess.run(["bash", ".gtt/scripts/gtt-sonar.sh", "start"], cwd=where, capture_output=True, text=True, env=dict(os.environ, GTT_HOME=multi, GTT_SONAR_NO_WATCH="1"))
            return done.stdout.strip()

        line = session_line(many["two"])
        check("the session line of a project whose Sonar runs gives its exact address", f"http://127.0.0.1:{servers['two'].server_address[1]}/" in line and "file://" not in line, line)
        stop(servers["four"])
        line = session_line(many["four"])
        check("with it not running, the line says to raise it with `gtt sonar` and offers no address", "gtt sonar" in line and "file://" not in line and "http://" not in line, line)
        for n in ("one", "two", "three"):
            stop(servers[n])
        stop(folder)

        # K3 + K4 -----------------------------------------------------------------------------------------------
        print("K3  a review opens the card of its entry; K4  the pending questions carry their link")
        canon = "> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md"
        write(os.path.join(p, "gtt-domain", "proposals", "drafts", "redis.md"),
              f"Proposed Context Change\n\n{canon}\nIn plain words: the team wants this change so the project and the people who read it speak the same words.\nFile: gtt-domain/context/glossary.md\nCurrent statement: order\nSuggested change: add a term\nReason: new word\nImpact: low\nRisk: low\n")
        rc, o, e = bash(p, ".gtt/scripts/gtt-inbox.sh", "add", "Change for redis", "--apply")
        idea = re.search(r"IDEA-\d+", o).group(0)
        rc, o, e = bash(p, ".gtt/scripts/gtt-inbox.sh", "propose", "--file", "gtt-domain/proposals/drafts/redis.md", "--level", "spec", "--form", "2",
                        "--origin", idea, "--slug", "redis", "--apply")
        check("(a proposal with its review is open)", rc == 0 and "REV-" in o, o + e)
        rev = re.search(r"REV-(\d+)", o).group(0)
        prop = re.search(r"proposals/(PROP-\d+)", o).group(1)
        server = sonar([mark])
        announce(home, mark, server.server_address[1])
        rc, out, err = link(p, rev, home=home)
        check(f"{rev}, while it waits, opens its own card in the Plan (the one with the options), not the entry's page", f"n={rev}" in out and f"at=need-{rev}" in out, out + err)
        os.environ["GTT_HOME"] = home
        rc, out, err = bash(p, ".gtt/scripts/gtt-pending.sh", "show")
        check("the pending batch carries the link of each question", "in Sonar: http" in out and f"need-{rev}" in out, out[-500:])
        check("a review says what it is, what is asked and where to answer, without the engine's sha, route or heading",
              f"Proposal {prop} · review {rev}" in out and "What do I do with it?" in out and "How to answer: write" in out
              and "sha:" not in out and "Route:" not in out and "# REV-" not in out, out[-900:])
        stop(server)
        server = None
        rc, plain, err = bash(p, ".gtt/scripts/gtt-pending.sh", "show")
        check("with Sonar not running the batch gives the one command that opens its card with the person's session, and no address",
              f"gtt sonar --at {rev}" in plain and "http://" not in plain, plain[-400:])
        rc, line, err = bash(p, ".gtt/scripts/gtt-pending.sh", "notice")
        check("the one-line notice says what is being asked and what the recommended option does, not a bare number",
              f"Proposal {prop}" in line and "I recommend option 1 (Accept" in line, line)

        server = sonar([mark])
        announce(home, mark, server.server_address[1])
        rc, o, e = bash(p, ".gtt/scripts/gtt-pending.sh", "answer", rev.split("-")[1].lstrip("0") or "0", "1", "--confirmed-by-human")
        rc, out, err = link(p, rev, home=home)
        check(f"once {rev} is answered its link is the entry's page, where it now lives", f"card={prop}" in out and "need-" not in out, o + e + out + err)
        stop(server)
        server = None

        # K5 ----------------------------------------------------------------------------------------------------
        print("K5  the contract every ADE reads")
        read = lambda rel: open(os.path.join(project, rel), encoding="utf-8").read()
        check("AGENTS.md says it and points at operations.md", "## Sonar links" in read("AGENTS.md") and "gtt-link.sh" in read("AGENTS.md") and "*Sonar links*" in read("AGENTS.md"))
        check("operations.md holds the table of refs", "## Sonar links" in read(".gtt/docs/agents/operations.md") and "`PROP-n`, `IDEA-n`, `REV-n`" in read(".gtt/docs/agents/operations.md"))
        check("the Claude table has a row for it", "gtt-link.sh" in read(".claude/CLAUDE.md"))
    finally:
        if server:
            server.shutdown()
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
