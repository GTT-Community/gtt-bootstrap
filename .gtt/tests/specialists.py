#!/usr/bin/env python3
"""GTT - the specialists (GTT-ORDEN-especialistas, criteria 1 to 12 and the project's own layer).

  python3 .gtt/tests/specialists.py

Builds a disposable demo project. Writes nothing in this repository."""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys

try:
    import tomllib
except ImportError:                                           # Python < 3.11: the TOML check is skipped, said out loud
    tomllib = None

os.environ.setdefault("GTT_SONAR_NO_WATCH", "1")
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
spec = importlib.util.spec_from_file_location("sonar_demo", os.path.join(ROOT, ".gtt", "tests", "fixtures", "sonar-demo.py"))
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)
COUNT, FAILS = 0, []
ROLES = ["designer", "challenger", "arch-reviewer", "tester", "inspector", "security"]
ADES = ["claude", "codex", "copilot", "kiro", "cursor", "antigravity", "openhands"]


def check(cond, label, detail=""):
    global COUNT
    COUNT += 1
    print(f"  ok    {label}" if cond else f"  FAIL  {label} {detail}")
    if not cond:
        FAILS.append(label)


def run(p, *argv):
    done = subprocess.run(["bash", *argv], cwd=p, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    return done.returncode, done.stdout, done.stderr


def spec_(p, *argv):
    return run(p, ".gtt/scripts/gtt-specialists.sh", *argv)


def write(p, rel, text):
    path = os.path.join(p, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def read(p, rel):
    try:
        return open(os.path.join(p, rel), encoding="utf-8").read()
    except OSError:
        return None


def work_sha(p):
    rc, out, _ = spec_(p, "need", "inspector", "STORY-002", "--json")
    return json.loads(out).get("sha") or json.loads(out).get("verdict", {}).get("sha")


def verdict(p, role, ref, word, **extra):
    sha = json.loads(spec_(p, "context", role, ref, "--json")[1])["subject"]["sha"]
    args = ["record", role, ref, "--verdict", word, "--sha", sha, "--apply"] + [x for k, v in extra.items() for x in (f"--{k}", str(v))]
    return spec_(p, *args)


def main():
    p = demo.build()
    try:
        everything(p)
    finally:
        shutil.rmtree(os.path.dirname(p), ignore_errors=True)
    print(f"\n{COUNT - len(FAILS)}/{COUNT} checks held")
    return 1 if FAILS else 0


def everything(p):
    contract = json.load(open(os.path.join(p, ".gtt", "contract", "specialists.json"), encoding="utf-8"))
    print("[1] the six definitions, in both languages, with no parallel context file")
    check(sorted(contract["roles"]) == sorted(ROLES), "the contract names the six roles", str(sorted(contract["roles"])))
    miss = [f"{r}.{l}" for r in ROLES for l in ("es", "en") if not (read(p, f".gtt/specialists/{r}.{l}.md") or "").strip()]
    check(not miss, "every role has an es and an en definition", str(miss))
    mentions = [r for r in ROLES for l in ("es", "en") if "contexto-agentes" in (read(p, f".gtt/specialists/{r}.{l}.md") or "")]
    check(not mentions, "no definition mentions contexto-agentes.md")
    check(all(contract["roles"][r]["capabilities"] and set(contract["roles"][r]["capabilities"]) <= set(contract["roles"][r]["capabilities_max"]) for r in ROLES),
          "every role starts inside its ceiling")
    writers = [r for r in ROLES if "write-tests" in contract["roles"][r]["capabilities_max"]]
    check(writers == ["tester"], "only the tester can ever write, and only tests", str(writers))
    models = json.dumps(contract["ades"])
    check("opus" in models and not any(name in json.dumps({k: v for k, v in contract.items() if k != "ades"}) for name in ("opus", "sonnet", "gpt")),
          "a model name appears only as an ADE default, never in a role or the gate")

    print("[2] the context of a role: only what it needs, each piece with file:line, `empty` where GTT has nothing")
    rc, out, err = spec_(p, "context", "inspector", "STORY-003", "--json")
    ctx = json.loads(out)
    titles = [x["title"] for x in ctx["pieces"]]
    check(rc == 0 and ctx["role"] == "inspector" and ctx["ref"] == "STORY-003", "context inspector STORY-003 answers", err[:200])
    check(all(re_ok(x["source"]) for x in ctx["pieces"]), "every piece says where it comes from", str([x["source"] for x in ctx["pieces"]])[:300])
    check(any(x["empty"] and "no commands declared" in x["text"] for x in ctx["pieces"]), "what GTT does not have says `empty`")
    check(not any("Vision" in t for t in titles), "the inspector does not get the vision (only what its work needs)", str(titles))
    ch = json.loads(spec_(p, "context", "challenger", "EPIC-001", "--json")[1])
    check(any("Vision" in x["title"] for x in ch["pieces"]) and any("EPIC-001" in x["title"] for x in ch["pieces"]), "the challenger gets the vision and the artifact")
    check(any("DEF-STORY-ESTIMATE" in x["text"] for x in ctx["pieces"]), "a finding GTT already computed is handed over to be cited, not redone")

    print("[3] the file of each ADE, from one definition")
    write(p, ".gtt/ade.json", json.dumps({"schema": 1, "primary": "claude", "participating": ADES, "excluded": [], "installed": {}}, indent=2))
    rc, out, err = spec_(p, "build")
    check(rc == 0 and "WOULD WRITE" in out, "build is a dry run without --apply", out[-200:])
    check(read(p, ".claude/agents/gtt-inspector.md") is None, "the dry run wrote nothing")
    rc, out, err = spec_(p, "build", "--apply")
    check(rc == 0 and "written" in out, "build --apply writes", err[:300])
    cl = read(p, ".claude/agents/gtt-inspector.md") or ""
    check("name: gtt-inspector" in cl and "tools: Read, Glob, Grep, Bash" in cl and "model: sonnet" in cl and "gtt:generated" in cl, "Claude: a subagent with its tools and the model of its level")
    check("tools: Read, Glob, Grep\n" in (read(p, ".claude/agents/gtt-challenger.md") or "") and "model: opus" in (read(p, ".claude/agents/gtt-challenger.md") or ""),
          "Claude: a judgment role reads only, on the judgment model")
    tester = read(p, ".claude/agents/gtt-tester.md") or ""
    check("Write, Edit" in tester and "Write" not in cl.split("---")[1], "Claude: only the tester gets Write and Edit")
    check("background" not in (read(p, ".claude/agents/gtt-designer.md") or "").split("---")[1], "Claude: background is a hint the skill gives, not written where it was not verified")
    cx = read(p, ".codex/agents/gtt-inspector.toml") or ""
    if tomllib:
        try:
            parsed = tomllib.loads(cx)
            check(parsed["name"] == "gtt-inspector" and "inspector" in parsed["developer_instructions"], "Codex: a valid TOML with its instructions")
        except Exception as exc:
            check(False, "Codex: a valid TOML", str(exc))
    check("an instruction" in cx or "instrucción" in cx or "instruction" in cx, "Codex: says its limits are an instruction (its ADE cannot restrict an agent's tools)")
    check('tools: ["read", "search", "execute"]' in (read(p, ".github/agents/gtt-inspector.agent.md") or ""), "Copilot: tool aliases")
    check('tools: ["read", "shell"]' in (read(p, ".kiro/agents/gtt-inspector.md") or ""), "Kiro: its own tool names")
    cur = read(p, ".cursor/agents/gtt-inspector.md") or ""
    check("readonly: true" in cur and "readonly: false" in (read(p, ".cursor/agents/gtt-tester.md") or ""), "Cursor: readonly is all it has, set for every role but the tester")
    ag = read(p, ".agents/agents/gtt-inspector.md") or ""
    check('"read_file"' in ag and '"run_command"' in ag, "Antigravity: only tool names its documentation lists")
    oh = read(p, ".agents/skills/gtt-inspector/SKILL.md") or ""
    check("same session" in oh or "misma sesión" in oh, "OpenHands: installed as a skill and marked as the same session")
    check(rc == 0 and spec_(p, "build")[1].count("WOULD") == 0, "a second build changes nothing")
    check(spec_(p, "check")[0] == 0, "check holds after a build")
    write(p, ".claude/agents/gtt-inspector.md", cl + "\nhand edited\n")
    check(spec_(p, "check")[0] == 1, "a hand-edited generated file is drift")
    write(p, ".claude/agents/gtt-inspector.md", cl)           # back to what GTT wrote
    meth = os.path.join(p, ".gtt", "methodology.json")
    before = open(meth, encoding="utf-8").read() if os.path.exists(meth) else None
    other = "es" if (json.loads(before).get("language") if before else "en") != "es" else "en"
    write(p, ".gtt/methodology.json", json.dumps(dict(json.loads(before) if before else {}, language=other)))
    rc, out, err = spec_(p, "check")
    check(rc == 0 and "NOTE" in err, "files built before the language was chosen are a note, not a failure (init chooses it after the install)", err[-200:])
    if before is None:
        os.remove(meth)
    else:
        write(p, ".gtt/methodology.json", before)
    spec_(p, "build", "--apply")
    check(read(p, ".claude/agents/gtt-inspector.md") == cl, "build restores it")

    print("[4] a file the project wrote is never overwritten")
    write(p, ".claude/agents/gtt-security.md", "---\nname: gtt-security\ndescription: mine\n---\nmy own agent\n")
    rc, out, err = spec_(p, "build", "--apply")
    check(rc == 1 and "CONFLICT" in out and read(p, ".claude/agents/gtt-security.md").endswith("my own agent\n"), "a file without the mark is a conflict, kept as it is")
    os.remove(os.path.join(p, ".claude/agents/gtt-security.md"))
    spec_(p, "build", "--apply")

    print("[5] the project's own layer: rules in, a ceiling that holds")
    write(p, "gtt-domain/specialists/inspector.md", "---\nlevel: judgment\ncapabilities: read,search,run,write-tests\n---\nIn this project money is kept in cents: flag any float.\n")
    out = spec_(p, "show", "inspector", "--json")[1]
    shown = json.loads(out)
    check("write-tests" not in shown["role"]["capabilities"] and shown["role"]["ignored"], "asking the inspector to write is ignored, and said", str(shown["role"]["ignored"]))
    check(shown["role"]["level"] == "judgment", "the level can change")
    spec_(p, "build", "--apply")
    cl2 = read(p, ".claude/agents/gtt-inspector.md") or ""
    check("money is kept in cents" in cl2 and "model: opus" in cl2 and "Write" not in cl2.split("---")[1], "the rules and the level reach the file; the ceiling holds")
    check(spec_(p, "check")[0] == 1, "check names the project's attempt to widen a reviewer")
    os.remove(os.path.join(p, "gtt-domain/specialists/inspector.md"))
    write(p, "gtt-domain/specialists/tester.md", "---\nenabled: false\n---\n")
    spec_(p, "build", "--apply")
    check(read(p, ".claude/agents/gtt-tester.md") is None and read(p, ".codex/agents/gtt-tester.toml") is None, "turning a role off removes only the files GTT wrote")
    os.remove(os.path.join(p, "gtt-domain/specialists/tester.md"))
    spec_(p, "build", "--apply")
    check(read(p, ".claude/agents/gtt-tester.md") is not None, "turning it on brings them back")
    write(p, "gtt-domain/specialists/settings.json", json.dumps({"models": {"claude": {"judgment": "my-judgment-model", "volume": "my-volume-model"}}, "adopted": "2026-01-01"}))
    spec_(p, "build", "--apply")
    check("model: my-volume-model" in (read(p, ".claude/agents/gtt-inspector.md") or ""), "the model of a level is the project's choice")
    write(p, "gtt-domain/specialists/settings.json", json.dumps({"adopted": "2026-01-01"}))
    spec_(p, "build", "--apply")

    print("[6] verdicts: recorded with the work they were about, a pass per version")
    rc, out, err = spec_(p, "need", "inspector", "STORY-002", "--json")
    need = json.loads(out)
    check(rc == 0 and need["action"] == "run", "nothing in force yet: run", out[:200])
    rc, out, err = spec_(p, "record", "inspector", "STORY-002", "--verdict", "APPROVED", "--sha", "deadbeef", "--apply")
    check(rc == 3 and "STALE" in err, "a verdict about work that is not the work as it is now is refused", err[:200])
    rc, out, err = spec_(p, "record", "inspector", "STORY-002", "--verdict", "FINE", "--sha", need["sha"], "--apply")
    check(rc == 1 and "not a verdict" in err, "a word that is not of that role's scale is refused", err[:200])
    rc, out, err = verdict(p, "inspector", "STORY-002", "aprobado con observaciones", ade="codex", model="a-model", findings=2)
    check(rc == 0, "a verdict in Spanish is read on the common scale", err[:200])
    line = json.loads((read(p, "gtt-domain/verdicts.jsonl") or "{}").splitlines()[-1])
    check(line["role"] == "inspector" and line["ref"] == "STORY-002" and line["level"] == "notes" and line["ade"] == "codex" and line["model"] == "a-model" and line["sha"], "the line carries role, ref, sha, level, ADE and model", str(line))
    check(json.loads(spec_(p, "need", "inspector", "STORY-002", "--json")[1])["action"] == "current", "the same work is not reviewed again: the verdict in force comes back")
    write(p, "src/parcelas/new.py", "x = 1\n")
    check(json.loads(spec_(p, "need", "inspector", "STORY-002", "--json")[1])["action"] == "run", "the work changed: a new pass")
    check(spec_(p, "verdicts", "--json")[0] == 0 and json.loads(spec_(p, "verdicts", "--json")[1])["intact"], "the ledger is intact")
    ledger = read(p, "gtt-domain/verdicts.jsonl")
    write(p, "gtt-domain/verdicts.jsonl", ledger.replace('"notes"', '"ok"'))
    check(not json.loads(spec_(p, "verdicts", "--json")[1])["intact"] and spec_(p, "check")[0] == 1, "a verdict edited by hand breaks the chain, and check says so")
    rc, out, err = verdict(p, "inspector", "STORY-002", "APPROVED")
    check(rc != 0 and "not intact" in (out + err), "nothing is recorded over a broken ledger")
    write(p, "gtt-domain/verdicts.jsonl", ledger)

    print("[7] two stops in a row: a question for the person, not a third round")
    r1 = verdict(p, "inspector", "STORY-002", "REJECTED")
    write(p, "src/parcelas/more.py", "y = 2\n")
    r2 = verdict(p, "inspector", "STORY-002", "REJECTED")
    check(r1[0] == 0 and r2[0] == 0, "two rejections recorded", r1[2] + r2[2])
    check("two stops" in r2[1] and os.listdir(os.path.join(p, "gtt-domain", "pending")), "the second one opens a question", r2[1][:300])
    need = json.loads(spec_(p, "need", "inspector", "STORY-002", "--json")[1])
    check(need["action"] == "ask-the-person", "need says it is the person's to decide", str(need))
    os.remove(os.path.join(p, "src/parcelas/new.py"))
    os.remove(os.path.join(p, "src/parcelas/more.py"))

    print("[8] closing a Story: the profile decides how")
    write(p, "src/parcelas/s8.py", "z = 3\n")                  # the work is not the one of the verdict recorded at [6]
    agent = lambda ref, status: run(p, ".gtt/scripts/gtt-agent.sh", "story-set", ref, "--sha", sha_of(p, ref), "--fields", json.dumps({"Status": status}), "--apply")
    write(p, ".gtt/methodology.json", json.dumps({"profile": "medium"}))
    rc, out, err = agent("STORY-002", "Done")
    check(rc == 5 and "cannot be closed yet" in err and "Inspector" in err, "medium refuses the close with one line that says what lacks", err[:250])
    write(p, ".gtt/methodology.json", json.dumps({"profile": "light"}))
    rc, out, err = agent("STORY-002", "Done")
    check(rc == 0 and "notice" in out, "light closes it and says what lacks", (out + err)[:250])
    write(p, "gtt-domain/backlog.md", demo.BACKLOG)
    subprocess.run(["git", "checkout", "--", "gtt-domain/backlog.md"], cwd=p)
    write(p, ".gtt/methodology.json", json.dumps({"profile": "medium"}))
    verdict(p, "inspector", "STORY-002", "APPROVED")
    rc, out, err = agent("STORY-002", "Done")
    check(rc == 0, "medium lets it close once the inspector approved the work as it is", (out + err)[:250])
    subprocess.run(["git", "checkout", "--", "gtt-domain/backlog.md"], cwd=p)
    write(p, "gtt-domain/specialists/settings.json", json.dumps({"adopted": "2026-01-01"}))

    print("[9] a rigor zone asks for its specialist")
    stack = read(p, "gtt-domain/context/stack.md")
    write(p, "gtt-domain/context/stack.md", stack + "\n```gtt-specialists\nsecurity | src/auth/** | security\ncommand | tests | pytest -q\n```\n")
    write(p, "src/auth/login.py", "def login(): pass\n")
    verdict(p, "inspector", "STORY-002", "APPROVED")
    rc, out, err = spec_(p, "gate", "STORY-002", "--json")
    lacks = json.loads(out)["lacks"]
    check(any("Security" in x and "src/auth" not in x and "security" in x.lower() for x in lacks) or any("Security" in x for x in lacks), "touching src/auth also asks for the security reviewer", str(lacks))
    rc, out, err = agent("STORY-002", "Done")
    check(rc == 5 and "Security" in err, "and the close is refused until it has", err[:250])
    verdict(p, "security", "STORY-002", "NO FINDINGS")
    check(json.loads(spec_(p, "gate", "STORY-002", "--json")[1])["lacks"] == [], "with both verdicts nothing lacks")
    verdict(p, "inspector", "STORY-002", "REJECTED")
    check(any("REJECTED" in x for x in json.loads(spec_(p, "gate", "STORY-002", "--json")[1])["lacks"]), "a stop is not a pass")

    print("[10] the person closes it anyway, with a reason")
    rc, out, err = spec_(p, "override", "STORY-002", "--reason", "the owner accepts the risk this week")
    check(rc == 1 and "person's act" in err, "an agent cannot: it needs the person's confirmation", err[:200])
    rc, out, err = spec_(p, "override", "STORY-002", "--reason", "x", "--confirmed-by-human", "--confirmed")
    check(rc == 1 and "why" in err, "a reason of a few words is refused")
    rc, out, err = spec_(p, "override", "STORY-002", "--reason", "the owner accepts the risk this week", "--confirmed-by-human", "--confirmed", "--by", "Ana")
    check(rc == 0 and json.loads(spec_(p, "gate", "STORY-002", "--json")[1])["lacks"] == [], "with the person's reason the gate opens")
    check(json.loads((read(p, "gtt-domain/verdicts.jsonl")).splitlines()[-1])["reason"] == "the owner accepts the risk this week", "the reason is in the ledger")
    check(any(json.loads(l).get("op") == "verdict.override" and json.loads(l).get("actor") == "human"
              for l in (read(p, ".gtt/local/activity.jsonl") or "").splitlines()), "and in the journal, as the person's act")

    print("[11] editing a role in the project: the agent drafts, the person applies what they saw")
    draft = "---\nlevel: judgment\n---\nAlso check that every endpoint has a rate limit.\n"
    write(p, "tmp-draft.md", draft)
    rc, out, err = spec_(p, "propose", "inspector", "--file", "tmp-draft.md", "--apply")
    check(rc == 0 and read(p, ".gtt/local/specialist-drafts/inspector.md") and read(p, "gtt-domain/specialists/inspector.md") is None, "propose stages a draft and changes nothing in the project", err[:200])
    wide = "---\ncapabilities: read,search,run,write-tests\n---\nwrite as you like\n"
    write(p, "tmp-wide.md", wide)
    rc, out, err = spec_(p, "propose", "inspector", "--file", "tmp-wide.md", "--apply")
    check(rc == 1 and "cannot widen" in err, "a draft that widens a reviewer is refused before it is staged", err[:200])
    rc, out, err = spec_(p, "apply", "inspector")
    check(rc == 0 and "rate limit" in out and "dry run" in out and read(p, "gtt-domain/specialists/inspector.md") is None, "apply without a yes shows what would change", out[:200])
    shown_sha = hashlib.sha256(out.encode("utf-8")).hexdigest()
    rc, out2, err = spec_(p, "apply", "inspector", "--confirmed-by-human", "--confirmed", "--dry-sha", "0" * 64)
    check(rc == 3 and "STALE" in err and read(p, "gtt-domain/specialists/inspector.md") is None, "a yes bound to something else is refused", err[:200])
    rc, out2, err = spec_(p, "apply", "inspector", "--confirmed", "--dry-sha", shown_sha)
    check(rc == 1 and "person's act" in err, "without the person's confirmation it is refused")
    rc, out2, err = spec_(p, "apply", "inspector", "--confirmed-by-human", "--confirmed", "--dry-sha", shown_sha)
    check(rc == 0 and "rate limit" in (read(p, "gtt-domain/specialists/inspector.md") or "") and "rate limit" in (read(p, ".claude/agents/gtt-inspector.md") or ""),
          "with what the person saw, the layer is written and the files rebuilt", (out2 + err)[:300])
    check(read(p, ".gtt/local/specialist-drafts/inspector.md") is None, "the draft is gone once applied")

    print("[12] what GTT detects: closed without review, only after the specialists were adopted")
    write(p, "gtt-domain/specialists/settings.json", json.dumps({"adopted": "2099-01-01"}))
    done = subprocess.run(["git", "diff", "--stat"], cwd=p, capture_output=True, text=True).stdout
    rc, out, err = run(p, ".gtt/scripts/gtt-findings.sh", "list", "--json")
    codes = {f["code"] for f in json.loads(out)["findings"]} if rc == 0 else set()
    check("QA-STORY-NO-REVIEW" not in codes, "a Story closed before the specialists were adopted raises nothing")
    write(p, "gtt-domain/specialists/settings.json", json.dumps({"adopted": "2026-01-01"}))
    # STORY-001 is Done, closed 2026-11-02, with no inspector verdict at all.
    rc, out, err = run(p, ".gtt/scripts/gtt-findings.sh", "list", "--json")
    found = json.loads(out)["findings"]
    codes = {f["code"] for f in found}
    check("QA-STORY-NO-REVIEW" in codes, "a Story closed after adoption with no inspector verdict is a finding", str(sorted(codes)))
    check(all(f["owner"] in ("agent", "human") for f in found if f["code"].startswith("QA-")), "each finding says whose it is")
    check(os.path.isfile(os.path.join(p, ".gtt", "specialists", "inspector.en.md")), "the base is untouched by all of it")

    print("[13] the doors: the agent reads and records; the person's acts are not its to take")
    ops = json.load(open(os.path.join(p, ".gtt", "contract", "operations.json"), encoding="utf-8"))["operations"]
    mine = {k for k, o in ops.items() if k.startswith(("specialist.", "verdict."))}
    check({"specialist.list", "specialist.show", "specialist.context", "verdict.list", "verdict.need", "verdict.record", "specialist.propose"} <= {k for k in mine if "mcp" in ops[k]["doors"]},
          "the agent's door offers the reading and the record")
    check(all(ops[k]["who"] == "human" and "mcp" not in ops[k]["doors"] and ops[k]["human_authority"] for k in ("specialist.apply", "verdict.override")),
          "applying a layer and overriding are the person's, and the agent's door never offers them")
    rc, out, err = run(p, ".gtt/scripts/gtt-contract.sh", "run", "specialist.apply", "role=inspector", "via=mcp", "apply=true")
    check(rc != 0, "the contract runner refuses a human act without the person's confirmation", (out + err)[:200])
    rc, out, err = run(p, ".gtt/scripts/gtt-contract.sh", "run", "verdict.list")
    check(rc == 0 and json.loads(out)["verdicts"], "verdict.list answers through the contract")


    print("[14] the next action offers the tester and the designer, and is silent when it has nothing to offer")
    hint = lambda planned, story="STORY-003": subprocess.run([sys.executable, "-c", "import sys;sys.path.insert(0,'.gtt/scripts');import gtt_specialists as g;print(g.next_hint(%r,%r))" % (story, planned)],
                                                            cwd=p, capture_output=True, text=True).stdout.strip()
    said = hint(["STORY-003", "STORY-004", "STORY-005", "STORY-006"])
    check("context tester STORY-003" in said and "context designer" in said, "before a Story starts it offers the tester, and the designer ahead of the next ones", said)
    check("designer" not in hint(["STORY-003"]) and "tester" in hint(["STORY-003"]), "with no Stories ahead it offers only the tester")
    check(len(said.splitlines()) == 1, "and it is one line: an offer, never an obstacle", said)


def re_ok(source):
    import re
    return bool(re.search(r"[\w./-]+(:\d+)?$", source)) and source != ""


def sha_of(p, ref):
    return subprocess.run([sys.executable, "-c", f"import sys;sys.path.insert(0,'.gtt/scripts');import gtt_backlog as b;print(b.block_sha(b.DEFAULT,'{ref}'))"],
                          cwd=p, capture_output=True, text=True).stdout.strip()


if __name__ == "__main__":
    sys.exit(main())
