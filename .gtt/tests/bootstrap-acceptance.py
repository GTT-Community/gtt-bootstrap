#!/usr/bin/env python3
"""GTT Bootstrap 1.0 - acceptance tests for the CLI v1.0 contract.

Every scenario runs on a DISPOSABLE copy of this project in a temp directory; the project itself is never
modified. The tests drive the Bootstrap only through its contracts (gtt-contract.sh: release, negotiate,
show, run <declared operation>) exactly as a CLI would, and cover the acceptance list of the task:
release identity, compatibility (compatible -> PASS, incompatible -> REFUSE with the project unchanged),
profiles, ADE, questionnaire, export, recovery, evolution without CLI change, unsupported capability.

  python .gtt/tests/bootstrap-acceptance.py [--project .] [--keep]

Exit 0 = every check held, 1 = at least one failed.
"""

import argparse
import atexit
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
PLAIN_CONTEXT = "A decision for the person who was not in the session: what is being decided and what it unblocks."

FAILS, COUNT = [], 0

# The person's own ~/.gtt (their register of consultation threads...) never receives what a test registers: every run gets a home of its own.
os.environ["GTT_HOME"] = tempfile.mkdtemp(prefix="gtt-home-")
atexit.register(shutil.rmtree, os.environ["GTT_HOME"], ignore_errors=True)

# The release under test, read once from the release descriptor: the suite carries no version literal.
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "contract", "release.json"), encoding="utf-8") as _handle:
    VERSION = json.load(_handle)["bootstrap"]["version"]


def check(cond, label, detail=""):
    global COUNT
    COUNT += 1
    if cond:
        print(f"  ok    {label}")
    else:
        print(f"  FAIL  {label} {detail}")
        FAILS.append(label)


def bash(cwd, *cmd):
    p = subprocess.run(["bash", *cmd], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout, p.stderr


def accepted_prop(p, level="spec", slug="change", idea_text=None):
    """A PROP the human accepted, by the real route of the inbox (idea, propose, triage, answer in the chat): returns its ref.
    After the freeze `gtt-stage.sh` arms a governed set only for such an entry (`--origin PROP-n`)."""
    CANON = "> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md"
    forms = {"spec": ("2", "Proposed Context Change\n\nIn plain words: the team wants this change so the project and the people who read it speak the same words.\nFile: gtt-domain/context/glossary.md\nCurrent statement: order\nSuggested change: add a term\nReason: new word\nImpact: low\nRisk: low\n"),
             "arch": ("1", "Proposed Architecture Change\n\nIn plain words: the team wants this change so the project and the people who read it speak the same words.\nCurrent decision: sessions live in memory\nSuggested change: sessions live in Redis\nReason: horizontal scaling\n"
                           "Impact: one new service\nRisk: operational\nAffected files: gtt-domain/context/architecture.md\nAlternatives considered: sticky sessions\n")}
    form, body = forms[level]
    first, _, rest = body.partition("\n")
    write(os.path.join(p, "gtt-domain", "proposals", "drafts", slug + ".md"), f"{first}\n\n{CANON}\n{rest}")
    rc, o, e = bash(p, ".gtt/scripts/gtt-inbox.sh", "add", idea_text or f"Change for {slug}", "--apply")
    idea = re.search(r"IDEA-\d+", o).group(0)
    rc, o, e = bash(p, ".gtt/scripts/gtt-inbox.sh", "propose", "--file", f"gtt-domain/proposals/drafts/{slug}.md", "--level", level, "--form", form,
                    "--origin", idea, "--slug", slug, "--apply")
    rev, prop = re.search(r"REV-(\d+)", o).group(1), re.search(r"proposals/(PROP-\d+)", o).group(1)
    bash(p, ".gtt/scripts/gtt-inbox.sh", "triage", idea, "--result", level, "--to", prop, "--apply")
    rc, o, e = bash(p, ".gtt/scripts/gtt-pending.sh", "answer", rev, "1", "--confirmed-by-human")
    check(rc == 0, f"{prop} accepted by the human ({level}) through the real route", o + e)
    return prop


def contract(cwd, *args):
    return bash(cwd, ".gtt/scripts/gtt-contract.sh", *args)


def op(cwd, name, **kw):
    """Run a declared operation the way a CLI would: name + typed name=value arguments, envelope out."""
    args = [f"{k}={('true' if v is True else 'false' if v is False else v)}" for k, v in kw.items()]
    rc, out, err = contract(cwd, "run", name, *args, "--envelope")
    try:
        return rc, json.loads(out), err
    except ValueError:
        return rc, {"exit_code": rc, "stdout": out, "stderr": err}, err


def data(env):
    try:
        return json.loads(env["stdout"])
    except ValueError:
        return None


def tree_hash(root):
    digest = hashlib.sha256()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in ("__pycache__", ".git"))
        for name in sorted(filenames):
            path = os.path.join(dirpath, name)
            digest.update(os.path.relpath(path, root).encode())
            digest.update(open(path, "rb").read())
    return digest.hexdigest()


def write(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def save_json(path, obj):
    write(path, json.dumps(obj, indent=2) + "\n")


def fresh(project, tmp, name):
    """A disposable copy of the project. GTT_TEST_PORTABLE_ENGINE names a staged portable engine to prove
    before the human installs it: the copy gets that file as its engine, the project is not touched."""
    dst = os.path.join(tmp, name)
    shutil.copytree(project, dst, ignore=shutil.ignore_patterns("__pycache__", ".git"))
    staged = os.environ.get("GTT_TEST_PORTABLE_ENGINE")
    if staged:
        shutil.copy2(os.path.abspath(staged), os.path.join(dst, ".gtt", "scripts", "gtt_protect.py"))
    return dst


def make_host(project, tmp, name):
    """A host project: portable core + Engine + domain, no overlay installed."""
    host = os.path.join(tmp, name)
    os.makedirs(host)
    for item in ("AGENTS.md",):
        shutil.copy2(os.path.join(project, item), host)
    for item in (".gtt", "gtt-domain"):
        shutil.copytree(os.path.join(project, item), os.path.join(host, item), ignore=shutil.ignore_patterns("__pycache__"))
    os.makedirs(os.path.join(host, "docs", "ideas"))                  # the inbox's README is part of the scaffold (manifest.yaml)
    shutil.copy2(os.path.join(project, "docs", "ideas", "README.md"), os.path.join(host, "docs", "ideas"))
    staged = os.environ.get("GTT_TEST_PORTABLE_ENGINE")
    if staged:
        shutil.copy2(os.path.abspath(staged), os.path.join(host, ".gtt", "scripts", "gtt_protect.py"))
    return host


# ------------------------------------------------------------------ scenarios

def release_identity(project, tmp):
    print("[release identity] the CLI can identify the exact Bootstrap release")
    p = fresh(project, tmp, "rel")
    rc, out, _ = contract(p, "release", "--json")
    rel = json.loads(out)
    b = rel["bootstrap"]
    check(rc == 0 and b["id"] == "gtt-bootstrap" and b["version"] == VERSION and re.fullmatch(r"\d+\.\d+\.\d+", VERSION) is not None and b["schema_version"] == 1 and b["channel"] == "stable",
          "id, version, schema_version and channel are machine-readable", out[:200])
    check(rel["scaffold"]["version"] == 2 and rel["scaffold"]["version"] != b["version"], "scaffold version is distinct from the release version")
    check(all(isinstance(v, int) for v in rel["contracts"].values()) and "export_policy" in rel["contracts"], "every contract has a version")
    rc, out, _ = contract(p, "capabilities", "--json")
    ids = {c["id"] for c in json.loads(out)["capabilities"]}
    need = {"project.detect", "ade.detect", "ade.install", "template.materialize", "methodology.profile", "validation",
            "freeze", "session-context", "export-policy", "recovery", "developer-experience"}
    check(need <= ids, "the capability registry lists the required capabilities", str(need - ids))
    rc, out, _ = contract(p, "operations", "--json")
    ops = json.loads(out)["operations"]
    check(all(isinstance(o["version"], int) for o in ops.values()), "the operation registry is versioned")
    rc, out, err = contract(p, "check")
    check(rc == 0, "the contract check passes", out + err)


def compatibility(project, tmp):
    print("[compatibility] compatible CLI -> PASS; incompatible -> REFUSE with the project unchanged")
    p = fresh(project, tmp, "compat")
    before = tree_hash(p)
    good = ("--cli-version", "1.0.0", "--cli-capabilities", "contract.negotiate.v1,operation.execute.v1", "--cli-schemas", "1")
    rc, out, _ = contract(p, "negotiate", *good, "--json")
    check(rc == 0 and json.loads(out)["compatible"], "a compatible CLI passes")
    cases = [("older CLI", ("--cli-version", "0.9.9", "--cli-capabilities", "contract.negotiate.v1,operation.execute.v1", "--cli-schemas", "1")),
             ("unsupported schema", ("--cli-version", "1.0.0", "--cli-capabilities", "contract.negotiate.v1,operation.execute.v1", "--cli-schemas", "2")),
             ("missing capability", ("--cli-version", "1.0.0", "--cli-capabilities", "contract.negotiate.v1", "--cli-schemas", "1")),
             ("no version declared", ("--cli-capabilities", "contract.negotiate.v1,operation.execute.v1", "--cli-schemas", "1")),
             ("no schemas declared", ("--cli-version", "1.0.0", "--cli-capabilities", "contract.negotiate.v1,operation.execute.v1")),
             ("garbage version", ("--cli-version", "one", "--cli-capabilities", "contract.negotiate.v1,operation.execute.v1", "--cli-schemas", "1"))]
    for label, args in cases:
        rc, out, _ = contract(p, "negotiate", *args, "--json")
        check(rc == 3 and not json.loads(out)["compatible"] and json.loads(out)["reasons"], f"{label}: REFUSE with reasons")
    rel = read_json(os.path.join(p, ".gtt/contract/release.json"))
    rel["compatibility"]["cli"]["max_version"] = "1.4.0"
    save_json(os.path.join(p, ".gtt/contract/release.json"), rel)
    rc, out, _ = contract(p, "negotiate", "--cli-version", "2.0.0", "--cli-capabilities", "contract.negotiate.v1,operation.execute.v1", "--cli-schemas", "1")
    check(rc == 3, "a CLI newer than max_version is refused")
    rel["compatibility"]["cli"]["max_version"] = None
    save_json(os.path.join(p, ".gtt/contract/release.json"), rel)
    check(tree_hash(p) != before, "(sanity) the copy was edited only by this test")
    q = fresh(project, tmp, "compat2")
    h = tree_hash(q)
    contract(q, "negotiate", "--cli-version", "0.1.0", "--cli-schemas", "9")
    check(tree_hash(q) == h, "a refusal never modifies the project")


def profiles(project, tmp):
    print("[profiles] Light, Medium, Hard and Team are Bootstrap-defined; the human selects, the CLI records")
    p = fresh(project, tmp, "prof")
    rc, out, _ = contract(p, "show", "profiles")
    spec = json.loads(out)
    check([x["id"] for x in spec["supported"]] == ["light", "medium", "hard", "team"] and spec["strictness_order"] == ["light", "medium", "hard", "team"],
          "four supported plans, ordered light < medium < hard < team")
    check(spec["selection"]["policy"] == "ask" and spec["selection"]["unselected"]["gates_from"] == spec["default"] == "medium",
          "the plan is asked for, never inferred; medium is only the gate fallback of an unselected project")
    check(all(spec["profiles"][x]["plan"]["policy"]["human"]["confirmation"][k] == "required"
              for x in spec["strictness_order"] for k in ("governed_decision", "destructive")),
          "no plan delegates a governed decision or a destructive operation")
    check(spec["profiles"]["team"]["gates"] == spec["profiles"]["hard"]["gates"] and spec["profiles"]["team"]["plan"]["policy"]["collaboration"]["ci"] == "required",
          "Team is the Hard gates plus collaboration requirements (CI required)")
    check(all(not i["relaxable"] for i in spec["invariants"]) and {"human-decision-authority", "provenance-tags", "freeze-semantics"} <= {i["id"] for i in spec["invariants"]},
          "the mandatory invariants are defined and none is relaxable")
    check(all(spec["profiles"][x]["relaxes"] == [] for x in ("medium", "hard", "team")) and spec["profiles"]["light"]["relaxes"],
          "only Light relaxes anything, and says exactly how")
    rc, env, _ = op(p, "methodology.profile.get")
    got = data(env)
    check(got["profile"] == "medium" and got["source"] == "default" and got["selected"] is False,
          "no selection -> reported as not selected; medium gates apply as a fallback")
    rc, text, _ = bash(p, ".gtt/scripts/gtt-project.sh", "profile", "get")
    check("plan: not selected" in text, "the unselected state is stated in plain words", text)
    for choice in ("light", "medium", "team", "hard"):
        rc, env, _ = op(p, "methodology.profile.set", profile=choice, language="es", apply=True)
        state = read_json(os.path.join(p, ".gtt/methodology.json"))
        check(rc == 0 and state["profile"] == choice and state["language"] == "es", f"{choice} is valid and recorded")
    rc, env, _ = op(p, "methodology.profile.set", profile="extreme", apply=True)
    check(rc == 5, "an unsupported profile is refused by the argument schema")
    rc, env, _ = op(p, "methodology.profile.set", profile="light")
    check(rc == 0 and read_json(os.path.join(p, ".gtt/methodology.json"))["profile"] == "hard", "without apply it is a dry run")
    # the Bootstrap applies the semantics: gates differ by profile. The minimum floor (language, runtime,
    # primary datastore) is decided first: without it no profile freezes.
    stack_path = os.path.join(p, "gtt-domain", "context", "stack.md")
    with open(stack_path, encoding="utf-8") as handle:
        stack_text = handle.read()
    for layer, tech in (("Language", "TypeScript | 5 | ADR-001"), ("Runtime", "Node.js | 22 | ADR-001"),
                        ("Datastore (primary)", "PostgreSQL | 16 | ADR-001")):
        stack_text = stack_text.replace(f"| {layer} | | | |", f"| {layer} | {tech} |")
    write(stack_path, stack_text)
    results = {}
    for choice in ("light", "medium", "team", "hard"):
        op(p, "methodology.profile.set", profile=choice, apply=True)
        results[choice] = bash(p, ".gtt/scripts/gtt-check-provenance.sh", "--pre-freeze")[0]
    check(results["light"] == 0 and results["medium"] == 0 and results["hard"] == 1 and results["team"] == 1,
          "Hard and Team refuse freeze where Light and Medium accept (warnings block, manifest required)", str(results))
    got = data(op(p, "methodology.profile.get")[1])
    check(got["selected"] is True and got["plan"]["label"] == "Hard", "a selected plan is reported with its label and policy")
    op(p, "methodology.profile.set", profile="hard", apply=True)
    hard = bash(p, ".gtt/scripts/gtt-check-provenance.sh", "--pre-freeze")
    out = hard[1] + hard[2]
    check("requires a source manifest" in out and "blocks freeze" in out, "the Hard failures cite the profile", out[-300:])
    # frozen: relaxing is a governed change
    write(os.path.join(p, "gtt-domain/.frozen"), "2026-01-01T00:00:00Z\n")
    rc, env, err = op(p, "methodology.profile.set", profile="light", apply=True)
    check(env["exit_code"] == 1 and "governed change" in env["stderr"] and read_json(os.path.join(p, ".gtt/methodology.json"))["profile"] == "hard",
          "a frozen project refuses a less strict profile", env["stderr"][:200])
    op(p, "methodology.profile.set", profile="team", apply=True)
    rc, env, err = op(p, "methodology.profile.set", profile="hard", apply=True)
    check(env["exit_code"] == 1 and read_json(os.path.join(p, ".gtt/methodology.json"))["profile"] == "team",
          "a frozen project accepts a stricter plan (team) and then refuses to step back to hard")
    # the governed way down: only an Accepted ADR that records exactly this change authorises it
    state_file = os.path.join(p, ".gtt/methodology.json")
    rc, env, err = op(p, "methodology.profile.set", profile="hard", adr="ADR-099", apply=True)
    check(env["exit_code"] == 1 and "gtt-propose-change, form 7" in env["stderr"] and read_json(state_file)["profile"] == "team",
          "a frozen project names the governed path and refuses when the ADR does not exist", env["stderr"][:200])
    adr_path = os.path.join(p, "gtt-domain/adr/ADR-099-relax-plan.md")
    write(adr_path, "# ADR-099 - Relax plan\n\n- Status: Proposed\n- Autonomy Profile: team -> hard\n")
    rc, env, err = op(p, "methodology.profile.set", profile="hard", adr="ADR-099", apply=True)
    check(env["exit_code"] == 1 and read_json(state_file)["profile"] == "team", "an ADR that is not Accepted does not authorise the change")
    write(adr_path, "# ADR-099 - Relax plan\n\n- Status: Accepted\n- Autonomy Profile: team -> medium\n")
    rc, env, err = op(p, "methodology.profile.set", profile="hard", adr="ADR-099", apply=True)
    check(env["exit_code"] == 1 and read_json(state_file)["profile"] == "team", "an ADR recording another change does not authorise this one")
    write(adr_path, "# ADR-099 - Relax plan\n\n- Status: Accepted\n- Autonomy Profile: team -> hard\n")
    rc, env, err = op(p, "methodology.profile.set", profile="hard", adr="ADR-099", apply=True)
    check(env["exit_code"] == 0 and read_json(state_file)["profile"] == "hard",
          "an Accepted ADR that records exactly team -> hard authorises the less strict plan after the freeze", env.get("stderr", "")[:200])
    # the contracts themselves refuse to weaken an invariant
    bad = fresh(project, tmp, "prof-bad")
    spec = read_json(os.path.join(bad, ".gtt/contract/profiles.json"))
    spec["profiles"]["light"]["relaxes"].append({"control": "freeze-semantics", "how": "skip it"})
    save_json(os.path.join(bad, ".gtt/contract/profiles.json"), spec)
    rc, out, _ = contract(bad, "check")
    check(rc == 1 and "relaxes the invariant" in out, "a profile that relaxes an invariant fails the contract check", out)
    spec = read_json(os.path.join(bad, ".gtt/contract/profiles.json"))
    spec["profiles"]["light"]["relaxes"].pop()
    spec["invariants"][0]["relaxable"] = True
    save_json(os.path.join(bad, ".gtt/contract/profiles.json"), spec)
    rc, out, _ = contract(bad, "check")
    check(rc == 1 and "must not be relaxable" in out, "an invariant marked relaxable fails the check", out)
    spec = read_json(os.path.join(bad, ".gtt/contract/profiles.json"))
    spec["invariants"][0]["relaxable"] = False
    spec["profiles"]["light"]["plan"]["policy"]["human"]["confirmation"]["destructive"] = "not_required"
    spec["selection"]["policy"] = "infer"
    save_json(os.path.join(bad, ".gtt/contract/profiles.json"), spec)
    rc, out, _ = contract(bad, "check")
    check(rc == 1 and "no plan delegates it" in out and "never inferred" in out,
          "a plan that delegates a destructive operation, or a selection that is inferred, fails the check", out)


def ade(project, tmp):
    print("[ADE] detect, participate, primary, secondary, validate, change primary")
    host = make_host(project, tmp, "ade-host")
    write(os.path.join(host, ".kiro", "user-notes.md"), "the host's own\n")
    rc, out, _ = contract(host, "show", "ade-registry")
    reg = json.loads(out)
    row = {a["id"]: a for a in reg["ades"]}
    need = {"id", "name", "detect", "install", "validate", "owned_paths", "handoff", "invoke", "version"}
    check(sorted(row) == ["antigravity", "claude", "codex", "copilot", "cursor", "kiro", "openhands"] and all(need <= set(a) for a in reg["ades"]),
          "the ADE registry is machine-readable with the required fields")
    check(reg["participation_states"] == ["detected", "participating", "primary", "excluded"], "participation states are defined")
    rc, env, _ = op(host, "ade.detect")
    cand = {c["id"]: c for c in data(env)["candidates"]}
    check(rc == 0 and cand["kiro"]["status"] == "candidate", "detect yields candidates, never participation")
    rc, env, _ = op(host, "ade.install", **{"from": project, "participating": "claude,codex", "primary": "claude"})
    check(rc == 0 and not os.path.exists(os.path.join(host, ".gtt/ade.json")), "install is a dry run by default")
    rc, env, _ = op(host, "ade.install", **{"from": project, "participating": "claude,codex", "primary": "claude", "apply": True})
    check(rc == 0 and os.path.isfile(os.path.join(host, ".claude/CLAUDE.md")), "participating ADEs are installed", env["stderr"])
    rc, env, _ = op(host, "ade.state")
    st = data(env)
    check(st["primary"] == "claude" and st["participating"] == ["claude", "codex"] and st["excluded"] == ["antigravity", "copilot", "cursor", "kiro", "openhands"], "primary + secondary + excluded recorded")
    rc, env, _ = op(host, "ade.validate")
    check(rc == 0, "the resulting state validates")
    before_claude = tree_hash(os.path.join(host, ".claude"))
    rc, env, _ = op(host, "ade.set-primary", ade="copilot", apply=True)
    check(rc != 0, "the Primary must be a participating ADE")
    rc, env, _ = op(host, "ade.set-primary", ade="codex", apply=True)
    st = data(op(host, "ade.state")[1])
    check(rc == 0 and st["primary"] == "codex" and st["participating"] == ["claude", "codex"], "changing the Primary preserves the secondary ADEs")
    check(tree_hash(os.path.join(host, ".claude")) == before_claude and os.path.exists(os.path.join(host, ".kiro/user-notes.md")),
          "changing the Primary reinstalls and removes nothing")
    rc, env, _ = op(host, "ade.validate")
    check(rc == 0, "the state validates after the change")
    state = read_json(os.path.join(host, ".gtt/ade.json"))
    state["primary"] = "kiro"
    save_json(os.path.join(host, ".gtt/ade.json"), state)
    rc, env, _ = op(host, "ade.validate")
    check(rc == 1, "exactly one Primary, and it participates: a violating state fails validation")


def cursor_and_openhands(project, tmp):
    print("[ADE] Cursor and OpenHands: registry-driven overlays, only GTT's own files owned")
    reg = {a["id"]: a for a in json.loads(contract(project, "show", "ade-registry")[1])["ades"]}
    check(reg["cursor"]["owned_paths"] == [".cursor/rules/gtt.mdc", ".cursor/rules/gtt-implementation.mdc", ".cursor/hooks.json"]
          and reg["cursor"]["handoff"]["instruction_entry"] == ".cursor/rules/gtt.mdc",
          "Cursor integrates through two project rules and a hooks file, and GTT owns exactly those")
    check(reg["openhands"]["owned_paths"] == [".agents/skills/gtt/SKILL.md", ".openhands/hooks.json"] and reg["openhands"]["handoff"]["instruction_entry"].endswith("GENTS.md"),
          "OpenHands reads the portable contract as its entry point, plus one repository skill and a hooks file")
    with open(os.path.join(project, ".cursor/rules/gtt.mdc"), encoding="utf-8") as handle:
        rule = handle.read()
    check(rule.startswith("---\n") and "alwaysApply: true" in rule.split("---")[1] and "@gtt" in rule,
          "the Cursor rule is always applied and tells Cursor how to speak for GTT")
    with open(os.path.join(project, ".agents/skills/gtt/SKILL.md"), encoding="utf-8") as handle:
        front = handle.read().split("---")[1]
    check("name: gtt\n" in front and "description:" in front, "the OpenHands skill carries the name and description its loader requires")
    host = make_host(project, tmp, "co-host")
    write(os.path.join(host, ".cursor", "rules", "team.mdc"), "---\nalwaysApply: true\n---\nthe host's own\n")
    write(os.path.join(host, ".openhands", "setup.sh"), "echo the host's own\n")
    cand = {c["id"]: c for c in data(op(host, "ade.detect")[1])["candidates"]}
    check(cand["cursor"]["status"] == "candidate" and cand["openhands"]["status"] == "candidate", "both are detected as candidates, never as participating")
    rc, env, _ = op(host, "ade.install", **{"from": project, "participating": "cursor,openhands", "primary": "cursor", "apply": True})
    st = data(op(host, "ade.state")[1])
    check(rc == 0 and st["primary"] == "cursor" and st["participating"] == ["cursor", "openhands"] and st["excluded"] == ["antigravity", "claude", "codex", "copilot", "kiro"],
          "a project may run on Cursor and OpenHands alone", env["stderr"][-300:])
    check(all(os.path.isfile(os.path.join(host, f)) for f in (".cursor/rules/gtt.mdc", ".cursor/rules/gtt-implementation.mdc", ".agents/skills/gtt/SKILL.md"))
          and not os.path.exists(os.path.join(host, ".claude")) and not os.path.exists(os.path.join(host, ".kiro")),
          "only the chosen overlays are installed")
    check(os.path.isfile(os.path.join(host, ".cursor/rules/team.mdc")) and os.path.isfile(os.path.join(host, ".openhands/setup.sh")),
          "the host's own Cursor rule and OpenHands setup are untouched")
    rc, env, _ = op(host, "ade.validate")
    check(rc == 0, "the Cursor + OpenHands state validates", env["stderr"][-300:])
    pol = data(op(host, "export-policy")[1])["clean_export"]
    check(".cursor/rules/gtt.mdc" in pol["exclude"] and ".cursor/rules/team.mdc" not in pol["exclude"]
          and ".cursor/" not in pol["exclude"] and ".agents/" not in pol["exclude"],
          "export excludes GTT's own rule files, never the host's or the ADE directories by name", str(pol["exclude"])[-300:])


def antigravity(project, tmp):
    print("[ADE] Antigravity: its own id, four owned files inside a shared .agents/, never a merge")
    owned = [".agents/rules/gtt.md", ".agents/rules/gtt-implementation.md", ".agents/hooks.json", ".agents/workflows/gtt.md"]
    reg = {a["id"]: a for a in json.loads(contract(project, "show", "ade-registry")[1])["ades"]}
    check(reg["antigravity"]["owned_paths"] == owned and reg["antigravity"]["handoff"]["instruction_entry"].endswith("GENTS.md")
          and reg["antigravity"]["enforcement"] == "realtime-hook-unverified",
          "Antigravity is an ADE of its own: the portable contract as entry point, two rules, the /gtt workflow and a hooks file, hook unverified")
    with open(os.path.join(project, ".agents/rules/gtt.md"), encoding="utf-8") as handle:
        rule = handle.read()
    check(rule.startswith("---\n") and "trigger: always_on" in rule.split("---")[1] and "@gtt" in rule and "gtt-session-context.sh" in rule,
          "the Antigravity rule is always on, says how to speak for GTT and tells the agent to run the session service")
    check(len(rule) < 12000 and "## Non-negotiable rules" not in rule and "## Human Promotion Boundary" not in rule,
          "the rule is short and refers to the agent contract instead of copying it")
    check("first answer" in rule and "whatever the user's first message says" in rule and "## Next action" in rule
          and "Initial Design Questionnaire" in rule and "starts or resumes" in rule and ".agents/workflows/gtt.md" in rule,
          "the Antigravity rule starts or resumes an open questionnaire in its first answer, whatever the first message says")
    with open(os.path.join(project, ".agents/workflows/gtt.md"), encoding="utf-8") as handle:
        flow = handle.read()
    manifest = open(os.path.join(project, ".gtt/scaffold/manifest.yaml"), encoding="utf-8").read()
    check(flow.startswith("---\n") and "description:" in flow.split("---")[1] and "gtt-session-context.sh" in flow and "## Next action" in flow
          and "@gtt · Initial Design Questionnaire" in flow and "[PROPUESTA]" in flow
          and re.search(r"id: antigravity,[^\n]*owned: \[[^\]]*\.agents/workflows/gtt\.md", manifest),
          "the /gtt workflow is declared in the manifest as Antigravity's and starts or resumes what GTT is waiting on")
    hooks = read_json(os.path.join(project, ".agents/hooks.json"))
    entry = hooks["gtt-protect"]["PreToolUse"][0]
    check("gtt_protect.py hook --format antigravity" in entry["hooks"][0]["command"]
          and set(entry["matcher"].split("|")) == {"run_command", "write_to_file", "replace_file_content", "multi_replace_file_content"},
          ".agents/hooks.json points Antigravity's pre-tool hook at the shared engine, for its shell and write tools")

    host = make_host(project, tmp, "ag-host")
    write(os.path.join(host, ".agents", "skills", "other", "SKILL.md"), "---\nname: other\ndescription: the host's own\n---\n")
    cand = {c["id"]: c for c in data(op(host, "ade.detect")[1])["candidates"]}
    check(not cand["antigravity"]["signals"], "a shared .agents/skills/ does not make Antigravity a candidate")
    write(os.path.join(host, ".agents", "rules", "team.md"), "---\ntrigger: always_on\n---\nthe host's own\n")
    cand = {c["id"]: c for c in data(op(host, "ade.detect")[1])["candidates"]}
    check(cand["antigravity"]["status"] == "candidate" and cand["antigravity"]["signals"], "its own rules directory makes it a candidate, never a participant")
    rc, env, _ = op(host, "ade.install", **{"from": project, "participating": "antigravty", "primary": "antigravty", "apply": True})
    check(rc != 0 and not os.path.exists(os.path.join(host, ".gtt/ade.json")), "an unknown ADE id is refused and nothing is written")
    rc, env, _ = op(host, "ade.install", **{"from": project, "participating": "antigravity", "primary": "antigravity"})
    check(rc == 0 and not os.path.exists(os.path.join(host, ".gtt/ade.json")) and not os.path.exists(os.path.join(host, ".agents/hooks.json")),
          "install is a dry run by default")
    rc, env, _ = op(host, "ade.install", **{"from": project, "participating": "antigravity,openhands", "primary": "antigravity", "apply": True})
    st = data(op(host, "ade.state")[1])
    check(rc == 0 and st["primary"] == "antigravity" and st["participating"] == ["antigravity", "openhands"],
          "Antigravity can be the Primary ADE, and shares .agents/ with OpenHands without a conflict", env["stderr"][-300:])
    check(all(os.path.isfile(os.path.join(host, f)) for f in owned + [".agents/skills/gtt/SKILL.md"]) and not os.path.exists(os.path.join(host, ".claude")),
          "exactly the chosen overlays are installed")
    rc, env, _ = op(host, "ade.validate")
    check(rc == 0, "the Antigravity + OpenHands state validates", env["stderr"][-300:])
    pol = data(op(host, "export-policy")[1])["clean_export"]
    check(all(f in pol["exclude"] for f in owned) and ".agents/rules/team.md" not in pol["exclude"] and ".agents/" not in pol["exclude"],
          "export excludes GTT's three files, never the host's rule or .agents/ by name", str(pol["exclude"])[-300:])
    rc, env, _ = op(host, "ade.remove", ades="openhands", apply=True)
    check(rc == 0 and not os.path.exists(os.path.join(host, ".agents/skills/gtt/SKILL.md")) and all(os.path.isfile(os.path.join(host, f)) for f in owned),
          "removing OpenHands leaves Antigravity's files in the shared directory", env["stderr"][-300:])
    check(os.path.isfile(os.path.join(host, ".agents/rules/team.md")) and os.path.isfile(os.path.join(host, ".agents/skills/other/SKILL.md")),
          "the host's own files under .agents/ are untouched by install and remove")

    for name, own in (("ag-hooks", ".agents/hooks.json"), ("ag-rule", ".agents/rules/gtt.md")):
        host = make_host(project, tmp, name)
        write(os.path.join(host, own), "the host's own\n")
        rc, env, _ = op(host, "ade.install", **{"from": project, "participating": "antigravity", "primary": "antigravity", "apply": True})
        with open(os.path.join(host, own), encoding="utf-8") as handle:
            kept = handle.read() == "the host's own\n"
        written = [f for f in owned if f != own and os.path.exists(os.path.join(host, f))]
        check(rc != 0 and kept and not written and not os.path.exists(os.path.join(host, ".gtt/ade.json")),
              f"a host that already has {own} is a reported conflict: nothing written, nothing merged", env["stderr"][-200:])

    host = make_host(project, tmp, "ag-alone")
    op(host, "ade.install", **{"from": project, "participating": "openhands", "primary": "openhands", "apply": True})
    cand = {c["id"]: c for c in data(op(host, "ade.detect")[1])["candidates"]}
    rc, env, _ = op(host, "ade.validate")
    check(cand["antigravity"]["status"] == "excluded" and not cand["antigravity"]["signals"] and "antigravity" not in env["stdout"],
          "a project that runs OpenHands alone shows no trace of Antigravity")


def questionnaire(project, tmp):
    print("[questionnaire] no design -> contract -> materialize -> ADE handoff")
    rc, out, _ = contract(project, "show", "initial-design")
    q = json.loads(out)["scaffold"]["initial_design"]["questionnaire"]
    check(q["template"] == ".gtt/scaffold/templates/gtt-initial-design-questionnaire.md" and q["output"] and q["version"] and q["contract_version"],
          "the CLI discovers template, output, version and contract_version from the Bootstrap")
    check(q["handoff"]["reader"] == "the Primary ADE", "the handoff names the Primary ADE")
    rc, out, _ = contract(project, "show", "elicitation")
    eli = json.loads(out)
    ids = {d["id"] for d in eli["directives"]}
    need = {"inspect-existing-evidence", "ask-progressively", "avoid-redundant-questions", "identify-missing-information", "identify-conflicts",
            "mark-proposals", "preserve-provenance", "ask-human-for-decisions", "do-not-invent-architecture"}
    check(need <= ids, "the guided-elicitation contract has every required directive", str(need - ids))
    host = make_host(project, tmp, "q-host")
    rc, env, _ = op(host, "project.detect")
    det = data(env)
    check(det["questionnaire"]["offer"] and det["design_sources"]["candidates_at_root"] == [], "no design document -> the questionnaire is offered")
    write(os.path.join(host, "design-notes.md"), "# notes\n")
    det = data(op(host, "project.detect")[1])
    check(not det["questionnaire"]["offer"] and det["design_sources"]["candidates_at_root"] == ["design-notes.md"],
          "a candidate document is reported, not assumed, and the questionnaire is not offered")
    check(det["assessment"]["offer"] and det["assessment"]["template"] == "design-assessment" and det["assessment"]["verdicts"] == ["STRONG", "ADEQUATE", "POOR"]
          and not det["design_sources"]["multiple"] and not det["design_sources"]["resolution"]["required"],
          "a design document -> its assessment is offered")
    write(os.path.join(host, "requirements.md"), "# reqs\n")
    det = data(op(host, "project.detect")[1])
    check(det["design_sources"]["multiple"] and det["design_sources"]["resolution"]["required"]
          and det["design_sources"]["resolution"]["options"] == ["CONSOLIDATE", "KEEP_AS_SOURCES"] and "never inferred" in det["design_sources"]["resolution"]["decided_by"],
          "several documents -> consolidate or keep as sources, decided by the human")
    rc, env, _ = op(host, "template.materialize", id="design-assessment", apply=True)
    with open(os.path.join(host, "gtt-domain/proposals/bootstrap/design-assessment.md"), encoding="utf-8") as handle:
        text = handle.read()
    check(rc == 0 and all(x in text for x in ("## 4. Minimum floor", "The technology stack is decided", "`POOR`", "CONSOLIDATE", "KEEP_AS_SOURCES", "[PROPUESTA]")),
          "the assessment carries the floor (stack decided), the verdict and the stack options", env["stderr"])
    check(data(op(host, "project.detect")[1])["assessment"]["working_copy_exists"], "the assessment working copy is detected")
    os.remove(os.path.join(host, "gtt-domain/proposals/bootstrap/design-assessment.md"))
    os.remove(os.path.join(host, "requirements.md"))
    os.remove(os.path.join(host, "design-notes.md"))
    rc, env, _ = op(host, "template.materialize", id="initial-design-questionnaire", apply=True)
    target = os.path.join(host, q["output"])
    same = os.path.isfile(target) and open(target, "rb").read() == open(os.path.join(host, q["template"]), "rb").read()
    check(rc == 0 and same, "materialize creates the working copy verbatim (the CLI holds no copy)", env["stderr"])
    rc, env, _ = op(host, "template.materialize", id="initial-design-questionnaire", apply=True)
    check(rc == 1 and "CONFLICT" in env["stderr"], "a filled working copy is never overwritten")
    bad = fresh(project, tmp, "q-bad")
    tpl = os.path.join(bad, q["template"])
    text = open(tpl, encoding="utf-8").read().replace("Operating Contract for the ADE", "Renamed")
    write(tpl, text)
    rc, out, _ = contract(bad, "check")
    check(rc == 1 and "elicitation directive" in out, "the elicitation contract stays tied to the questionnaire's own structure", out[-200:])


def think_plan(project, tmp):
    print("[think-plan] THINK runs in order: Epics or context before it are out of order, only the human skips a step")
    host = make_host(project, tmp, "questionnaire-host")
    open(os.path.join(host, ".gtt/ade.json"), "w").write("{}")
    write(os.path.join(host, "design.md"), "# Design\nA school system.\n")

    def plan():
        rc, out, err = bash(host, ".gtt/scripts/gtt-project.sh", "think-plan", "--json")
        return json.loads(out)

    p = plan()
    check(p["active"] and p["current"] == "depth" and not p["violations"], "a design document with nothing done: THINK starts at the depth")
    rc, out, err = bash(host, ".gtt/scripts/gtt-project.sh", "next-action")
    check("think-plan" in out and "NEXT: depth" in out, "the next action names the THINK step, whatever the first message says")
    backlog = os.path.join(host, "gtt-domain/backlog.md")
    write(backlog, open(backlog, encoding="utf-8").read() + "\n### EPIC-001 \u2014 Base\n\n- **Status:** Proposed\n")
    p = plan()
    check(p["violations"] and "depth" in p["violations"][0], "Epics cut before THINK finished are reported out of order")
    rc, out, err = bash(host, ".gtt/scripts/gtt-project.sh", "think-plan", "--gate")
    check(rc == 1 and "FAIL  THINK" in err, "the gate fails on it")
    for step in ("depth", "assessment", "guidelines"):
        bash(host, ".gtt/scripts/gtt-project.sh", "think-plan", "skip", step, "--by", "tester", "--reason", "test", "--apply")
    bash(host, ".gtt/scripts/gtt-project.sh", "think-plan", "skip", "questionnaire", "--by", "tester", "--reason", "test", "--apply")
    rc, out, err = bash(host, ".gtt/scripts/gtt-project.sh", "think-plan", "--gate")
    check(rc == 0 and not plan()["violations"], "the steps the human skipped let the gate pass; the skip names who")
    rc, out, err = bash(host, ".gtt/scripts/gtt-project.sh", "think-plan", "skip", "depth", "--apply")
    check(rc != 0, "a skip without who and why is refused")


def elicitation_start(project, tmp):
    print("[questionnaire] computed state, a Next action while it is open, resumed from the working copy")
    eli = json.loads(contract(project, "show", "elicitation")[1])
    check(eli["start"]["when"] == "on-first-turn" and "AGENTS.md" in eli["start"]["applies_to"]
          and eli["state"]["values"] == ["absent", "pending", "in-progress", "complete"] and eli["state"]["authority"].startswith("none")
          and eli["handoff"]["next_action"] and any("[PROPUESTA]" in r for r in eli["persistence"]["rules"]),
          "the contract says when the questionnaire starts, how its state is computed and how progress persists, for every ADE")
    template = open(os.path.join(project, ".gtt/scaffold/templates/gtt-initial-design-questionnaire.md"), encoding="utf-8").read()
    check({"one-question-per-turn", "conversation-is-evidence", "plain-language"} <= {d["id"] for d in eli["directives"]}
          and "## How each turn looks" in template and "**One question per message.**" in template
          and "Never ask for a name, a purpose or a problem the human has" in template and "no \"THINK Depth\"" in template,
          "the interview is a conversation: one question per message, what the human said is evidence, plain words")
    check(all(h in template for h in ("## 4.5 Vision", "## 4.6 Key terms", "## 13.5 Design principles", "## 14.6 Where it runs", "## Minimum floor"))
          and "reach-the-floor" in {d["id"] for d in eli["directives"]} and len(eli["minimum_viable_design"]["floor"]["lines"]) == 5
          and "QUICK included" in template,
          "the questionnaire covers the vision, the key terms and the principles, and reaches architecture and stack at every depth")
    check("numbered-options" in {d["id"] for d in eli["directives"]} and "**Answer with a number.**" in template and "Other (write it)" in template
          and "typing is never required" in template,
          "every question offers numbered options, so the human can answer with a number")
    rule = " ".join(open(os.path.join(project, ".agents/rules/gtt.md"), encoding="utf-8").read().split())
    check("one question per message" in rule and "never edit or disable `.agents/hooks.json`" in rule,
          "the Antigravity rule asks one question at a time and never works around a blocked write")
    host = make_host(project, tmp, "eli-host")
    tpl = os.path.join(host, ".gtt/scaffold/templates/gtt-initial-design-questionnaire.md")
    copy = os.path.join(host, "gtt-domain/proposals/bootstrap/initial-design-questionnaire.md")

    def state():
        rc, out, err = bash(host, ".gtt/scripts/gtt-project.sh", "elicitation", "--json")
        return json.loads(out) if rc == 0 else {"state": f"error {err[-200:]}"}

    def session(where):
        bash(where, ".gtt/scripts/gtt-status.sh")
        with open(os.path.join(where, "gtt-domain", "session.md"), encoding="utf-8") as handle:
            return handle.read()

    def edit(fn):
        with open(copy, encoding="utf-8") as handle:
            text = handle.read()
        write(copy, fn(text))

    def readiness(value):
        return lambda t: t[:t.index("Status:", t.index("## Readiness"))] + "Status: " + value + t[t.index("Status:", t.index("## Readiness")) + 7:]

    st = state()
    body = session(host)
    check(st["state"] == "absent" and st["next_action"] is None and "## Next action" not in body
          and data(op(host, "project.detect")[1])["questionnaire"]["state"] == "absent",
          "no working copy -> absent, and the session shows no Next action")
    op(host, "template.materialize", id="initial-design-questionnaire", apply=True)
    st = state()
    body = session(host)
    check(st["state"] == "pending" and st["slots"]["answered"] == 0 and st["slots"]["total"] > 40
          and data(op(host, "project.detect")[1])["questionnaire"]["state"] == "pending",
          "a working copy as materialized -> pending, in the detection the CLI reads too", str(st)[:300])
    check("## Next action" in body and body.index("## Next action") < body.index("## Review")
          and "Initial Design Questionnaire pending" in body and "gtt-domain/proposals/bootstrap/initial-design-questionnaire.md" in body,
          "pending -> the session opens with a Next action naming the questionnaire and its path")
    rc, env, _ = op(host, "session-context")
    check(rc == 0 and data(env)["operational"]["elicitation"]["state"] == "pending", "and the structured session context carries the state")
    before = open(copy, "rb").read()
    edit(lambda t: t.replace("<!-- ADE populates this section -->", "Opción sugerida [PROPUESTA]", 1))
    after_edit = open(copy, "rb").read()
    st = state()
    check(st["state"] == "in-progress" and st["slots"]["answered"] == 1 and st["readiness"] is None
          and open(copy, "rb").read() == after_edit != before,
          "one section recorded, even as a [PROPUESTA] -> in-progress; computing the state never writes the copy", str(st)[:300])
    body = session(host)
    check("Initial Design Questionnaire in-progress (1/" in body and "resume" in body, "in-progress -> the Next action says how far it got, to resume there")
    edit(readiness("READY"))
    st = state()
    body = session(host)
    check(st["state"] == "in-progress" and st["readiness"] == "READY" and st["floor"] == {"lines": 5, "met": 0} and any("floor" in f for f in st["findings"])
          and "the floor is not met" in body and "architecture and stack still to decide" in body,
          "READY below the floor -> still in-progress: the architecture and the stack are not decided yet", str(st)[:300])

    def floor_met(text, keep_one=False):
        rows = re.findall(r"^\| (?:The problem|The architectural|The technology|The datastore|Who builds)[^\n]*\| \| \|$", text, re.M)
        for i, row in enumerate(rows):
            if not (keep_one and i == 1):
                text = text.replace(row, row[:-len("| | |")] + "| MET | 13, 14 |", 1)
        return text
    edit(lambda t: floor_met(t, keep_one=True))
    check(state()["state"] == "in-progress", "one floor line still open (the architectural style) keeps it in-progress")
    edit(floor_met)
    st = state()
    body = session(host)
    check(st["state"] == "in-progress" and st["floor"] == {"lines": 5, "met": 5} and st["human_review"] == "pending" and "awaiting the human's review" in body,
          "the floor met but the human review not recorded -> still in-progress, waiting for the review")
    edit(lambda t: t.replace("Reviewed by:\n", "Reviewed by: MG\n", 1))
    st = state()
    body = session(host)
    check(st["state"] == "complete" and st["next_action"] is None and "## Next action" not in body
          and data(op(host, "project.detect")[1])["questionnaire"]["state"] == "complete",
          "readiness READY, every floor line MET and the review recorded -> complete, and the Next action is gone")
    edit(readiness("READY_WITH_OPEN_ITEMS"))
    check(state()["state"] == "complete", "READY_WITH_OPEN_ITEMS is complete too")
    edit(readiness("NOT_READY"))
    check(state()["state"] == "in-progress", "NOT_READY is not complete")
    edit(readiness("MAYBE"))
    st = state()
    check(st["state"] == "in-progress" and st["readiness"] is None and any("MAYBE" in f for f in st["findings"]),
          "an unknown readiness is reported, never read as complete")
    with open(tpl, encoding="utf-8") as handle:
        legacy = re.sub(r"\n``` text\nReviewed by:\nDate:\n```\n", "\n", handle.read())
    legacy = re.sub(r"## Minimum floor\n.*?(?=## Readiness)", "", legacy, flags=re.S)
    write(copy, readiness("READY")(legacy))
    st = state()
    check(st["state"] == "complete" and st["human_review"] == "not recorded in this copy",
          "a copy materialized before the review record and the floor table existed is complete on its readiness")
    write(copy, open(tpl, encoding="utf-8").read())
    edit(lambda t: t.replace("THINK Depth:\n", "THINK Depth: QUICK\n", 1))
    check(state()["state"] == "in-progress", "a THINK Depth chosen means the interview started")

    # The freeze removes gtt-domain/proposals/bootstrap/; a working copy that appears afterwards is the case to cover.
    f, rc, out = frozen_project(project, tmp, "eli-frozen")
    write(os.path.join(f, "gtt-domain/proposals/bootstrap/initial-design-questionnaire.md"),
          open(os.path.join(f, ".gtt/scaffold/templates/gtt-initial-design-questionnaire.md"), encoding="utf-8").read())
    rc, sout, _ = bash(f, ".gtt/scripts/gtt-project.sh", "elicitation", "--json")
    st = json.loads(sout) if rc == 0 else {}
    check(st.get("state") == "pending" and st.get("frozen") and st.get("next_action") is None and "## Next action" not in session(f),
          "a frozen project shows no Next action, even with the questionnaire still pending", str(st)[:300])

    bad = fresh(project, tmp, "eli-contract")
    path = os.path.join(bad, ".gtt/contract/elicitation.json")
    good = read_json(path)
    for label, mutate in (("start", lambda d: d.pop("start")), ("state", lambda d: d["state"].update(values=["pending", "complete"])),
                          ("persistence", lambda d: d["persistence"].update(rules=[])), ("next_action", lambda d: d["handoff"].pop("next_action"))):
        broken = json.loads(json.dumps(good))
        mutate(broken)
        save_json(path, broken)
        rc, out, _ = contract(bad, "check")
        check(rc == 1 and f"elicitation.{'handoff.' if label == 'next_action' else ''}{label}" in out,
              f"the contract check fails when elicitation.{label} is missing or wrong", out[-200:])
    save_json(path, good)
    tpl_bad = os.path.join(bad, ".gtt/scaffold/templates/gtt-initial-design-questionnaire.md")
    original_tpl = open(tpl_bad, encoding="utf-8").read()
    write(tpl_bad, original_tpl.replace("Reviewed by:", "Seen by:"))
    rc, out, _ = contract(bad, "check")
    check(rc == 1 and "Reviewed by:" in out, "and when the questionnaire loses the review record the complete state depends on", out[-200:])
    write(tpl_bad, original_tpl.replace("| The datastore is decided, or the design states that it needs none | | |\n", ""))
    rc, out, _ = contract(bad, "check")
    check(rc == 1 and "floor" in out, "and when a floor line is missing from the questionnaire", out[-200:])


def sources(project, tmp):
    print("[initial sources] selected source != governed authority")
    p = fresh(project, tmp, "src")
    write(os.path.join(p, "docs/spec.md"), "# spec\n")
    rc, env, _ = op(p, "source.select", path="docs/spec.md", type="design-document", version="2.1", by="cli")
    check(rc == 0 and not os.path.exists(os.path.join(p, ".gtt/selected-sources.json")), "select is a dry run by default")
    rc, env, _ = op(p, "source.select", path="docs/spec.md", type="design-document", version="2.1", by="cli", apply=True)
    rows = data(op(p, "source.list")[1])["selected"]
    r = rows[0]
    check(rc == 0 and r["path"] == "docs/spec.md" and r["type"] == "design-document" and r["version"] == "2.1" and r["selected_by"] == "cli"
          and r["authority_status"] == "unassigned" and r["precedence_status"] == "unassigned",
          "path, type, selection metadata and version are kept; authority and precedence are unassigned")
    rc, env, _ = op(p, "source.select", path="docs/spec.md", type="design-document", apply=True)
    check(rc == 1, "a source is selected once")
    rc, env, _ = op(p, "source.select", path="docs/none.md", type="other", apply=True)
    check(rc == 1, "a source that does not exist is refused")
    rc, env, _ = op(p, "source.select", path="../outside.md", type="other", apply=True)
    check(rc != 0, "a path outside the project is refused")
    write(os.path.join(p, "gtt-domain/context/sources.md"),
          "# Sources\n\n> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v2.1.md\n\n"
          "```gtt-sources\nspec | docs/spec.md | 2.1 | primary | 1 | active\n```\n")
    r = data(op(p, "source.list")[1])["selected"][0]
    check(r["governed"] and r["authority_status"] == "primary" and r["precedence_status"] == 1,
          "authority and precedence appear only once a human declares them in the governed manifest")
    check("never inferred" in data(op(p, "source.list")[1])["rule"], "the Bootstrap states that authority is never inferred")


def export_and_clean(project, tmp):
    print("[export policy] Bootstrap policy -> CLI export -> correct GTT exclusions")
    host = make_host(project, tmp, "exp-host")
    write(os.path.join(host, ".claude", "keep-me.txt"), "the host's own claude file\n")
    op(host, "ade.install", **{"from": project, "participating": "claude,codex", "primary": "claude", "apply": True})
    pol = data(op(host, "export-policy")[1])["clean_export"]
    check(all(x in pol["exclude"] for x in (".gtt/", "gtt-domain/", "AGENTS.md", "readme-gtt.md", "SOURCE-BRIEF.*")), "GTT-owned content is excluded")
    check(".claude/CLAUDE.md" in pol["exclude"] and ".claude/keep-me.txt" not in pol["exclude"],
          "ADE overlays come from the ownership ledger; the host's own ADE files are not excluded")
    check(".claude" not in pol["exclude"] and ".claude/" not in pol["exclude"], "an ADE directory is never excluded by name")
    with open(os.path.join(host, ".claude/CLAUDE.md"), "a", encoding="utf-8") as handle:
        handle.write("local edit\n")
    pol = data(op(host, "export-policy")[1])["clean_export"]
    check(any(".claude/CLAUDE.md" in c for c in pol["requires_confirmation"]) and ".claude/CLAUDE.md" not in pol["exclude"],
          "a modified GTT file needs confirmation instead of being dropped silently")
    before = tree_hash(host)
    rc, env, _ = op(host, "clean.plan")
    plan = data(env)
    check(rc == 0 and plan["removes_nothing"] and ".gtt/" in plan["would_remove"] and "export --clean" in plan["distinct_from"], "clean.plan is distinct from export --clean")
    check(tree_hash(host) == before, "neither policy nor plan modified the project")


def recovery(project, tmp):
    print("[recovery] snapshot -> clean -> detect -> restore -> validate")
    host = make_host(project, tmp, "rec-host")
    op(host, "ade.install", **{"from": project, "participating": "claude,codex", "primary": "codex", "apply": True})
    op(host, "methodology.profile.set", profile="hard", language="es", apply=True)
    write(os.path.join(host, "docs/spec.md"), "# spec\n")
    op(host, "source.select", path="docs/spec.md", type="design-document", by="cli", apply=True)
    snap_path = os.path.join(tmp, "snapshot.json")
    rc, env, _ = op(host, "recovery.snapshot", output=snap_path)
    snap = read_json(snap_path)
    for key in ("bootstrap", "compatibility", "ade", "methodology", "sources", "operational", "recovery"):
        check(key in snap, f"snapshot carries `{key}`")
    check(snap["bootstrap"]["version"] == VERSION and snap["ade"]["primary"] == "codex" and snap["methodology"] == {"profile": "hard", "language": "es"}
          and snap["sources"]["selected"][0]["path"] == "docs/spec.md", "identity, Primary, profile, language and selected sources are preserved")
    rc, env, _ = op(host, "recovery.snapshot", output=snap_path)
    check(env["exit_code"] == 1, "a snapshot is never overwritten")
    # clean the GTT configuration
    op(host, "ade.remove", all=True, apply=True)
    for f in (".gtt/methodology.json", ".gtt/selected-sources.json"):
        if os.path.exists(os.path.join(host, f)):
            os.remove(os.path.join(host, f))
    det = data(op(host, "project.detect")[1])
    check(not det["ade_configured"] and det["methodology"]["source"] == "default", "detect sees the cleaned project")
    rc, env, _ = op(host, "recovery.restore", snapshot=snap_path)
    check(rc == 0 and not os.path.exists(os.path.join(host, ".gtt/methodology.json")), "restore is a dry run by default")
    rc, env, _ = op(host, "recovery.restore", snapshot=snap_path, **{"from": project, "apply": True})
    st = data(op(host, "ade.state")[1])
    check(rc == 0 and st["primary"] == "codex" and st["participating"] == ["claude", "codex"], "the ADE state is restored (overlays reinstalled from the catalog)", env["stderr"])
    check(data(op(host, "methodology.profile.get")[1])["profile"] == "hard" and data(op(host, "methodology.profile.get")[1])["language"] == "es",
          "profile and language are restored")
    check(data(op(host, "source.list")[1])["selected"][0]["path"] == "docs/spec.md", "selected sources are restored")
    rc, env, _ = op(host, "ade.validate")
    check(rc == 0, "the restored ADE state validates")
    rc, env, _ = op(host, "recovery.restore", snapshot=snap_path, apply=True)
    check(not os.path.exists(os.path.join(host, "gtt-domain/.frozen")), "restore never writes a freeze marker")
    # refusals
    for label, mutate in (("newer schema", lambda s: s.update(schema=2)),
                          ("another bootstrap", lambda s: s["bootstrap"].update(id="someone-else")),
                          ("missing field", lambda s: s.pop("ade")),
                          ("unknown profile", lambda s: s["methodology"].update(profile="extreme"))):
        bad = json.loads(json.dumps(snap))
        mutate(bad)
        path = os.path.join(tmp, f"bad-{label.replace(' ', '-')}.json")
        save_json(path, bad)
        rc, env, _ = op(host, "recovery.restore", snapshot=path, apply=True)
        check(env["exit_code"] == 1 and "REFUSED" in env["stderr"], f"restore refuses: {label}")
    write(os.path.join(host, "gtt-domain/.frozen"), "2026-01-01T00:00:00Z\n")
    relax = json.loads(json.dumps(snap))
    relax["methodology"]["profile"] = "light"
    path = os.path.join(tmp, "relax.json")
    save_json(path, relax)
    rc, env, _ = op(host, "recovery.restore", snapshot=path, apply=True)
    check(env["exit_code"] == 1 and "relax" in env["stderr"], "a frozen project refuses a snapshot that would relax the profile")


def session_status_validation(project, tmp):
    print("[session / status / validation] deterministic, structured, derived from the project")
    p = fresh(project, tmp, "ssv")
    subprocess.run(["git", "init", "-q"], cwd=p)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A"], cwd=p)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "test commit"], cwd=p)
    write(os.path.join(p, "untracked.txt"), "x\n")
    rc, env, _ = op(p, "session-context")
    s = data(env)
    need = {"freeze", "change_request", "proposals", "validation", "git", "operational", "artifacts"}
    check(rc == 0 and need <= set(s), "the session contract identifies freeze, change request, proposals, validation, git, operational state and artifacts", str(need - set(s)))
    check(s["authority"] == "none" and s["operational_only"] and "NOT authority" in s["markers"], "it declares itself non-authoritative")
    check(s["git"]["available"] and s["git"]["uncommitted_paths"] >= 1 and s["git"]["recent_commits"][0].endswith("test commit"), "git state comes from the repository")
    check(s["change_request"] == "missing" and s["freeze"]["frozen"] is False, "freeze and the retired change request come from the actual files")
    rc, env, _ = op(p, "status")
    st = data(env)
    need = {"bootstrap", "ade", "methodology", "sources", "governance", "freeze", "validation", "session"}
    check(rc == 0 and need <= set(st) and st["bootstrap"]["version"] == VERSION, "the status contract has every section", str(need - set(st)))
    rc, env, _ = op(p, "validation.run")
    v = data(env)
    check(rc == 0 and v["result"] == "pass" and any(c["check"].startswith("gtt-check-contract.sh") and c["result"] == "pass" for c in v["checks"]),
          "validation.run is one structured entry point that includes the contract gate", str(v)[:300])
    write(os.path.join(p, "gtt-domain/context/architecture.md"), "# Architecture\n\n[PROPUESTA] something\n")
    rc, env, _ = op(p, "validation.run")
    v = data(env)
    check(rc == 1 and v["result"] == "fail" and "gtt-check-provenance.sh" in v["failing"], "a violation surfaces as a failing check", str(v)[:200])
    check(any("[PROPUESTA]" in m for m in v["messages"]) and not any(c["check"].startswith(("FAIL", "WARN")) for c in v["checks"]),
          "detail lines are reported as messages, never mistaken for checks", str(v)[:200])
    rc, env, _ = op(p, "session-context.text")
    check(rc == 0 and "GTT-SESSION-CONTEXT" in env["stdout"], "the text session context remains available")


def developer_experience(project, tmp):
    print("[developer experience] deterministic work is done, not asked; reports are brief; protected operations still need the human")
    p = fresh(project, tmp, "dx")
    spec = json.loads(contract(p, "show", "profiles")[1])
    dx = spec["developer_experience"]
    check(all(dx[k] is True for k in ("minimize_interruption", "automatic_deterministic_operations", "concise_reports", "details_on_demand")),
          "the policy is declared for every plan")
    check(dx["protected_operations"]["agent_executes"] is False and len(dx["stop_conditions"]) == 6,
          "protected operations stay with the human; STOP has a closed list of reasons")
    planes = spec["two_planes"]
    check([level["id"] for level in planes["levels"]] == ["NOTICE", "WARNING", "GOVERNANCE", "BLOCKING"]
          and [level["work"] for level in planes["levels"]][:3] == ["continues"] * 3,
          "the two planes are data: four named levels, and work continues at every one but BLOCKING")
    check("Stories and the working plan" in planes["work"]["holds"] and "Epics (goal and scope)" in planes["governance"]["holds"]
          and "no approval" in planes["work"]["authority"],
          "Epics belong to Governance; Stories and the implementation belong to Work, which asks for no approval")
    ids = {inv["id"] for inv in spec["invariants"]}
    check({"autonomous-work", "non-blocking-continuity", "explicit-blocking", "deterministic-first", "session-state-is-derived"} <= ids
          and not any(inv["relaxable"] for inv in spec["invariants"]),
          "autonomous work, non-blocking continuity and explicit blocking are invariants no plan relaxes")
    check(data(op(p, "methodology.profile.get")[1])["developer_experience"]["report"]["default"] == "brief",
          "the CLI receives the policy with the plan")
    talk = data(op(p, "methodology.profile.get")[1])["developer_experience"]["dialogue"]
    check(talk["marker"] == "@gtt" and all(e.startswith("@gtt") for e in talk["examples"]) and talk["authority"].startswith("none"),
          "GTT's dialogue is identified by its marker, which carries no authority")
    with open(os.path.join(p, ".gtt/scaffold/templates/gtt-initial-design-questionnaire.md"), encoding="utf-8") as handle:
        check("`@gtt · Initial Design Questionnaire`" in handle.read(), "the questionnaire tells the ADE to open every turn with the marker")
    q = fresh(project, tmp, "dx-marker")
    broken = read_json(os.path.join(q, ".gtt/contract/profiles.json"))
    broken["developer_experience"]["dialogue"]["authority"] = "the marker approves"
    save_json(os.path.join(q, ".gtt/contract/profiles.json"), broken)
    rc, out, err = bash(q, ".gtt/scripts/gtt-check-contract.sh")
    check(rc == 1 and "dialogue.authority must be none" in out + err, "a marker that claims authority fails the contract check", (out + err)[-200:])
    # the next free id is determined, never asked for
    h = tree_hash(p)
    rc, env, _ = op(p, "artifact.next-id", kind="adr")
    first = data(env)
    check(rc == 0 and first["id"] not in first["occupied"] and "ADR-001" in first["occupied"], "the next free ADR id is determined from the project", str(first))
    check(data(op(p, "artifact.next-id", kind="epic")[1])["id"] == "EPIC-001", "a template example Epic does not occupy an id")
    got = data(op(p, "artifact.next-id", kind="adr", requested="ADR-001")[1])
    check(got["requested"]["free"] is False and got["id"] == first["id"], "an occupied id resolves to the next free one, with no question")
    check(tree_hash(p) == h, "resolving an id reserves and writes nothing")
    write(os.path.join(p, "gtt-domain/adr", first["id"] + "-example.md"), "# " + first["id"] + " - example\n")
    after = data(op(p, "artifact.next-id", kind="adr")[1])
    check(int(after["id"].split("-")[1]) == int(first["id"].split("-")[1]) + 1, "a newly taken id moves the answer on")
    os.remove(os.path.join(p, "gtt-domain/adr", first["id"] + "-example.md"))
    rc, env, _ = op(p, "artifact.next-id", kind="widget")
    check(rc == 5, "an unknown kind is refused by the argument schema")
    # post-operation maintenance: one run, brief by default, detail on demand
    rc, out, err = bash(p, ".gtt/scripts/gtt-maintain.sh")
    lines = [l for l in out.splitlines() if l.strip()]
    check(rc == 0 and len(lines) <= 4 and not any(l.startswith("PASS") for l in lines) and "Validation:" in out,
          "maintain reports in a few lines", out + err)
    rc, out, _ = bash(p, ".gtt/scripts/gtt-maintain.sh", "--verbose")
    check(rc == 0 and "PASS" in out and "gtt-validate: OK" in out, "the full detail is available on demand")
    rc, env, _ = op(p, "maintain")
    check(rc == 0 and env["exit_code"] == 0, "maintain runs through the operation registry")
    for cmd in (["init", "-q", "."], ["add", "-A"], ["-c", "user.name=gtt", "-c", "user.email=gtt@example.invalid", "commit", "-qm", "base"],
                ["mv", ".gtt/docs/usage.md", ".gtt/docs/usage-moved.md"]):       # a real rename, as a developer would do it
        subprocess.run(["git", *cmd], cwd=p, capture_output=True, check=True)
    rc, out, _ = bash(p, ".gtt/scripts/gtt-maintain.sh")
    check(rc == 1 and "need reconciling" in out and "gtt-reconcile.sh" in out and os.path.isfile(os.path.join(p, ".gtt/docs/usage-moved.md")),
          "maintain does not rewrite references on its own: it stops with the exact command", out)
    # the same rule, a different effect per plan
    expect = {"light": (True, "use", []), "medium": (False, "use", ["agent_context_sync", "reference_updates", "relevant_change"]),
              "hard": (False, "propose", ["agent_context_sync", "identity_resolution", "reference_updates", "relevant_change"]),
              "team": (False, "propose", ["agent_context_sync", "identity_resolution", "reference_updates", "relevant_change"])}
    for choice, (reconciles, resolution, extra) in expect.items():
        op(p, "methodology.profile.set", profile=choice, apply=True)
        got = data(op(p, "methodology.profile.get")[1])["interaction"]
        check(got["maintain_reconciles_moves"] is reconciles and got["id_resolution"] == resolution
              and sorted(set(got["asks_for"]) - {"governed_decision", "destructive"}) == extra
              and {"governed_decision", "destructive"} <= set(got["asks_for"]),
              f"{choice}: asks for governed decisions, destructive operations and {extra or 'nothing else'}", str(got))
        check(data(op(p, "artifact.next-id", kind="adr")[1])["resolution"] == resolution, f"{choice}: an id is to {resolution}")
        if not reconciles:
            rc, out, _ = bash(p, ".gtt/scripts/gtt-maintain.sh")
            check(rc == 1 and "need reconciling" in out and choice in out, f"{choice}: maintain stops before rewriting references", out)
    op(p, "methodology.profile.set", profile="light", apply=True)
    rc, out, err = bash(p, ".gtt/scripts/gtt-maintain.sh")
    check(rc == 0 and "Reconciled 1 moved artifact(s)" in out and "usage-moved.md" in out,
          "light: maintain reconciles the unambiguous move, says so, and validates", out + err)
    os.remove(os.path.join(p, ".gtt/docs/usage-moved.md"))
    rc, out, _ = bash(p, ".gtt/scripts/gtt-maintain.sh")
    check(rc == 1 and "need your decision" in out, "light: a missing artifact is still a decision, never resolved automatically", out)
    check(all(os.access(f, os.X_OK) for f in glob.glob(os.path.join(p, ".gtt/scripts/*.sh")) + glob.glob(os.path.join(p, "gtt-domain/proposals/*.sh"))),
          "every shipped script is directly executable")
    # lower friction can never hand a protected operation to the agent
    bad = fresh(project, tmp, "dx-bad")
    spec = read_json(os.path.join(bad, ".gtt/contract/profiles.json"))
    spec["developer_experience"]["protected_operations"]["agent_executes"] = True
    spec["developer_experience"]["automatic_operations"].append({"what": "freeze", "operation": "freeze"})
    save_json(os.path.join(bad, ".gtt/contract/profiles.json"), spec)
    rc, out, _ = contract(bad, "check")
    check(rc == 1 and "agent_executes must be false" in out and "needs human authority" in out,
          "a policy that automates a human-authority operation fails the contract check", out)


def fresh_host(project, tmp):
    print("[fresh host] install -> reconcile the catalog identity -> index -> validation.run")
    host = make_host(project, tmp, "fresh-host")
    for kit in ("readme-gtt.md", "readme-gtt.es.md"):
        shutil.copy2(os.path.join(project, kit), host)
    rc, env, _ = op(host, "ade.install", **{"from": project, "participating": "claude", "primary": "claude", "apply": True})
    rc, env, _ = op(host, "validation.run")
    check(env["exit_code"] == 1 and "gtt-check-integrity.sh" in data(env)["failing"],
          "a fresh host still carries the catalog's identity manifest: integrity fails until it is reconciled")
    before = tree_hash(host)
    rc, env, _ = op(host, "reconcile", retire_missing=True)
    check(rc == 0 and "dry run" in env["stdout"] and tree_hash(host) == before, "reconcile retire_missing is a dry run by default")
    rc, env, _ = op(host, "reconcile", retire_missing=True, apply=True)
    check(rc == 0, "reconcile retire_missing apply=true retires only registered paths that are gone", env["stderr"][:200])
    rc, env, _ = op(host, "index")
    rc, env, _ = op(host, "validation.run")
    check(env["exit_code"] == 0 and data(env)["result"] == "pass", "after reconcile and index the fresh host validates", str(data(env))[:200])


def any_ade_alone(project, tmp):
    print("[ADE matrix] every ADE works alone: install -> reconcile -> index -> validation.run")
    for ade in ("antigravity", "claude", "codex", "copilot", "cursor", "kiro", "openhands"):
        host = make_host(project, tmp, f"alone-{ade}")
        for kit in ("readme-gtt.md", "readme-gtt.es.md"):
            shutil.copy2(os.path.join(project, kit), host)
        rc, env, _ = op(host, "ade.install", **{"from": project, "participating": ade, "primary": ade, "apply": True})
        op(host, "reconcile", retire_missing=True, apply=True)
        op(host, "index")
        rc, env, _ = op(host, "validation.run")
        v = data(env)
        check(env["exit_code"] == 0 and v["result"] == "pass", f"a project whose only ADE is {ade} validates", str(v.get("failing"))[:200] + str(v.get("messages"))[:200])
        if ade != "claude":
            check(any(c["result"] == "skipped" and c["check"].startswith("gtt-check-session-adapter.sh claude") for c in v["checks"]),
                  f"{ade}: the session adapter of an ADE that does not participate is skipped, never failed")
    host = make_host(project, tmp, "alone-claude-broken")
    for kit in ("readme-gtt.md", "readme-gtt.es.md"):
        shutil.copy2(os.path.join(project, kit), host)
    op(host, "ade.install", **{"from": project, "participating": "claude", "primary": "claude", "apply": True})
    op(host, "reconcile", retire_missing=True, apply=True)
    op(host, "index")
    os.remove(os.path.join(host, ".claude/hooks/session-start.py"))
    rc, env, _ = op(host, "validation.run")
    check(env["exit_code"] == 1 and any(f.startswith("gtt-check-session-adapter.sh claude") for f in data(env)["failing"]),
          "a participating ADE's session adapter is still checked against its native paths", str(data(env)["failing"])[:200])


def protection_hooks(project, tmp):
    print("[protection hooks] Cursor and OpenHands: one engine, each ADE's documented payload in, its deny shape out")
    p = fresh(project, tmp, "hooks")
    root = p.replace("\\", "/")
    engine = os.path.join(".gtt", "scripts", "gtt_protect.py")
    governed_file = "AGENTS" + ".md"
    script = "gtt-domain/proposals/apply-ADR-009-x.sh"

    def hook(fmt, event):
        proc = subprocess.run([sys.executable, engine, "hook", "--format", fmt], cwd=p, input=json.dumps(event) if isinstance(event, dict) else event,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        try:
            return proc.returncode, json.loads(proc.stdout)
        except ValueError:
            return proc.returncode, None

    def cursor(tool, **tool_input):
        return hook("cursor", {"hook_event_name": "preToolUse", "tool_name": tool, "tool_input": tool_input, "workspace_roots": [root]})

    def openhands(tool, **tool_input):
        return hook("openhands", {"event_type": "PreToolUse", "tool_name": tool, "tool_input": tool_input, "working_dir": root})

    def ag(tool, **args):
        return hook("antigravity", {"toolCall": {"name": tool, "args": args}, "stepIdx": 1, "workspacePaths": [root]})

    rc, out = ag("write_to_file", TargetFile=f"{root}/{governed_file}", CodeContent="x")
    check(rc == 2 and out["decision"] == "deny" and out["reason"], "Antigravity: a write to the agent contract is denied, in Antigravity's shape")
    check(ag("write_to_file", TargetFile=f"{root}/src/app.py")[0] == 0 and ag("write_to_file", TargetFile=f"{root}/gtt-domain/proposals/PROPOSAL-x.md")[0] == 0,
          "Antigravity: implementation code and the proposals directory stay writable")
    rc, out = ag("run_command", CommandLine=f"bash {script}", Cwd=root)
    check(rc == 2 and "run by the human" in out["reason"], "Antigravity: an agent never executes a promotion script")
    check(ag("run_command", CommandLine=f"cat {governed_file}")[0] == 0 and ag("run_command", CommandLine=f"sed -i s/a/b/ {governed_file}")[0] == 2,
          "Antigravity: reading a governed file stays allowed, mutating it through the shell is denied")
    check(ag("run_command", CommandLine="rm .agents/hooks.json")[0] == 2 and ag("write_to_file", TargetFile=f"{root}/.agents/hooks.json")[0] == 2,
          "Antigravity: the agent cannot disarm its own protection")
    # The command in .agents/hooks.json itself, started from the root and from .agents/ as Antigravity may do.
    # GTT_TEST_ANTIGRAVITY_HOOKS names a staged hooks.json to prove before the human promotes it.
    hooks_file = os.environ.get("GTT_TEST_ANTIGRAVITY_HOOKS") or os.path.join(p, ".agents", "hooks.json")
    ag_command = read_json(hooks_file)["gtt-protect"]["PreToolUse"][0]["hooks"][0]["command"]

    def ag_cmd(where, target, at=p):
        event = json.dumps({"toolCall": {"name": "write_to_file", "args": {"TargetFile": f"{root}/{target}"}}, "stepIdx": 1, "workspacePaths": [root]})
        proc = subprocess.run(["sh", "-c", ag_command], cwd=os.path.join(at, where), input=event, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return proc.returncode, proc.stderr
    for where in ("", ".agents"):
        label = where or "the project root"
        check(ag_cmd(where, "gtt-domain/proposals/bootstrap/initial-design-questionnaire.md")[0] == 0 and ag_cmd(where, governed_file)[0] == 2,
              f"Antigravity: the hook command decides alike when started from {label} - the working copy is writable, the contract is not")
    broken = fresh(project, tmp, "ag-hook-broken")
    write(os.path.join(broken, ".gtt", "scripts", "gtt_protect.py"), "this is not python (\n")
    rc, err = ag_cmd(".agents", "src/app.py", at=broken)
    check(rc == 0 and "NOT checked" in err, "Antigravity: a hook that cannot run never blocks the call, and says it was not checked", err[-200:])
    check(ag("read_file", TargetFile=f"{root}/{governed_file}") == (0, None) and hook("antigravity", {"invocationNum": 1, "workspacePaths": [root]}) == (0, None),
          "Antigravity: an unknown tool and an event that is not a tool call pass untouched")
    check(hook("antigravity", "not json") == (0, None) and hook("antigravity", {"toolCall": {"name": "write_to_file"}}) == (0, None)
          and hook("antigravity", {"toolCall": "x"}) == (0, None),
          "Antigravity: a malformed event never blocks a session")

    def raw(fmt, event, cwd=None):
        proc = subprocess.run([sys.executable, engine, "hook", "--format", fmt], cwd=cwd or p, input=json.dumps(event),
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        return proc.returncode, proc.stdout, proc.stderr

    def kiro(tool, **tool_input):
        return raw("kiro", {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input})

    def copilot(tool, **tool_args):
        return hook("copilot", {"sessionId": "s", "timestamp": 1, "cwd": root, "toolName": tool, "toolArgs": tool_args})

    rc, out, err = kiro("fs_write", path=f"{root}/{governed_file}", command="create")
    check(rc == 2 and out == "" and "governed paths" in err, "Kiro: a write to the agent contract exits 2, the reason on stderr and nothing on stdout", out + err)
    check(kiro("fs_write", path=f"{root}/src/app.py") == (0, "", "") and kiro("fs_write", path="gtt-domain/proposals/PROPOSAL-x.md") == (0, "", ""),
          "Kiro: implementation code and the proposals directory stay writable, and an allow prints nothing into the agent's context")
    rc, out, err = kiro("execute_bash", command=f"bash {script}")
    check(rc == 2 and "run by the human" in err, "Kiro: an agent never executes a promotion script")
    check(kiro("execute_bash", command=f"cat {governed_file}")[0] == 0 and kiro("execute_bash", command=f"sed -i s/a/b/ {governed_file}")[0] == 2,
          "Kiro: reading a governed file through the shell stays allowed, mutating it is denied")
    check(kiro("fs_read", path=f"{root}/{governed_file}")[0] == 0 and kiro("some_new_tool", path=f"{root}/{governed_file}")[0] == 0,
          "Kiro: a read, or a tool whose name this engine does not know, is never denied by a guess")
    check(raw("kiro", {"toolName": "strReplace", "toolInput": {"path": f"{root}/{governed_file}", "old_str": "x"}})[0] == 2,
          "Kiro: the event is read whichever of the known spellings its fields use")
    check(subprocess.run([sys.executable, engine, "hook", "--format", "kiro"], cwd=p, input="not json", capture_output=True, text=True).returncode == 0
          and raw("kiro", {"tool_name": "fs_write"})[0] == 0 and raw("kiro", {"tool_name": "fs_write", "tool_input": "x"})[0] == 0,
          "Kiro: a malformed event never blocks a session")
    protect = read_json(os.path.join(p, ".kiro/hooks/gtt-protect.json"))
    drift = read_json(os.path.join(p, ".kiro/hooks/detect-drift.json"))
    check(protect["version"] == "v1" and protect["hooks"][0]["trigger"] == "PreToolUse" and protect["hooks"][0]["name"]
          and protect["hooks"][0]["action"]["type"] == "command" and "gtt_protect.py hook --format kiro" in protect["hooks"][0]["action"]["command"]
          and "matcher" not in protect["hooks"][0],
          "Kiro: the pre-tool hook is in the documented v1 schema and has no matcher - the engine decides what is a write")
    check(drift["version"] == "v1" and drift["hooks"][0]["trigger"] == "PostToolUse" and drift["hooks"][0]["action"]["type"] == "command"
          and "gtt-observe.sh observe" in drift["hooks"][0]["action"]["command"],
          "Kiro: drift observation is a PostToolUse hook in the same schema")
    kiro_command = protect["hooks"][0]["action"]["command"]
    event = json.dumps({"tool_name": "fs_write", "tool_input": {"path": governed_file}})
    proc = subprocess.run(["bash", "-c", kiro_command], cwd=p, input=event, capture_output=True, text=True, encoding="utf-8", errors="replace")
    check(proc.returncode == 2 and "governed paths" in proc.stderr, "Kiro: the command the hook file runs denies with exit 2", proc.stdout + proc.stderr)
    template = os.path.join(p, ".gtt/scaffold/ade/kiro-permissions.yaml")
    with open(template, encoding="utf-8") as handle:
        rules = handle.read()
    check(not os.path.exists(os.path.join(p, ".kiro/permissions.yaml")) and "\nrules:\n" in rules and "capability: fs_write" in rules
          and "effect: deny" in rules and "workspace-roots" in rules,
          "Kiro: the repository carries no permissions.yaml Kiro would not read - the rules are a template in Kiro's format, for the human")
    check("kiro-permissions.yaml" in bash(p, ".gtt/scripts/gtt-ade.sh", "list")[1], "gtt-ade.sh points the human at that template")

    rc, out = copilot("create", path=f"{root}/{governed_file}", file_text="x")
    check(rc == 0 and out["permissionDecision"] == "deny" and "governed paths" in out["permissionDecisionReason"],
          "Copilot: a write to the agent contract is denied in Copilot's shape - the JSON decision, with exit 0")
    check(copilot("create", path=f"{root}/src/app.py") == (0, None) and copilot("edit", path="gtt-domain/proposals/PROPOSAL-x.md", old_str="a") == (0, None),
          "Copilot: implementation code and the proposals directory stay writable")
    rc, out = copilot("bash", command=f"bash {script}")
    check(rc == 0 and out["permissionDecision"] == "deny" and "run by the human" in out["permissionDecisionReason"], "Copilot: an agent never executes a promotion script")
    check(copilot("bash", command=f"cat {governed_file}") == (0, None) and copilot("view", path=f"{root}/{governed_file}") == (0, None),
          "Copilot: reading a governed file stays allowed, by shell and by tool")
    rc, out = copilot("powershell", command=f"Remove-Item {governed_file}")
    check(rc == 0 and out and out["permissionDecision"] == "deny", "Copilot: the powershell tool is decided by the same rules")
    rc, out = hook("copilot", {"cwd": root, "toolName": "edit", "toolArgs": json.dumps({"path": governed_file})})
    check(rc == 0 and out and out["permissionDecision"] == "deny", "Copilot: toolArgs is read whether it arrives parsed or as a JSON string")
    rc, out = hook("copilot", {"cwd": os.path.join(p, "src"), "toolName": "create", "toolArgs": {"path": f"{root}/{governed_file}"}})
    check(rc == 0 and out and out["permissionDecision"] == "deny", "Copilot: a session started below the root is still resolved to the project")
    check(hook("copilot", "not json") == (0, None) and hook("copilot", {"toolName": "create"}) == (0, None)
          and hook("copilot", {"toolName": "apply_patch", "toolArgs": {"patch": "x"}}) == (0, None) and hook("copilot", {"source": "startup", "cwd": root}) == (0, None),
          "Copilot: a malformed event, a tool it cannot read and an event that is not a tool call all pass, with exit 0")
    hooks_file = read_json(os.path.join(p, ".github/hooks/gtt-protect.json"))
    entry = hooks_file["hooks"]["preToolUse"][0]
    check(hooks_file["version"] == 1 and entry["type"] == "command" and "gtt_protect.py hook --format copilot" in entry["bash"]
          and "gtt_protect.py hook --format copilot" in entry["powershell"] and "bash " not in entry["powershell"],
          "Copilot: the hooks file is in the documented shape, with a bash and a powershell entry that does not assume bash")
    proc = subprocess.run(["bash", "-c", entry["bash"]], cwd=p, input=json.dumps({"cwd": root, "toolName": "create", "toolArgs": {"path": governed_file}}),
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    check(proc.returncode == 0 and '"permissionDecision": "deny"' in proc.stdout, "Copilot: the command the hooks file runs denies through the JSON decision", proc.stdout + proc.stderr)
    with open(os.path.join(p, ".github/instructions/gtt.instructions.md"), encoding="utf-8") as handle:
        instructions = handle.read()
    check(instructions.startswith('---\napplyTo: "**"\n---\n') and not os.path.exists(os.path.join(p, ".copilot")),
          "Copilot: the overlay is a path-specific instructions file that applies to every path, where Copilot reads it - not under .copilot/")

    broken = fresh(project, tmp, "hooks-broken")
    write(os.path.join(broken, ".gtt", "scripts", "gtt_protect.py"), "this is not python (\n")
    event = json.dumps({"cwd": broken.replace("\\", "/"), "toolName": "create", "toolArgs": {"path": governed_file}})
    proc = subprocess.run(["bash", "-c", entry["bash"]], cwd=broken, input=event, capture_output=True, text=True, encoding="utf-8", errors="replace")
    check(proc.returncode == 0 and "permissionDecision" not in proc.stdout and "NOT checked" in proc.stderr,
          "Copilot fails closed, so a broken engine is an allow with a warning: exit 0, no decision, and it says the call was not checked", proc.stdout + proc.stderr)
    proc = subprocess.run(["bash", "-c", kiro_command], cwd=broken, input=event, capture_output=True, text=True, encoding="utf-8", errors="replace")
    check(proc.returncode == 0 and "NOT checked" in proc.stderr, "Kiro: a broken engine never blocks a session either, and says so", proc.stdout + proc.stderr)

    for name, cfg in ((".cursor/hooks.json", lambda d: d["hooks"]["preToolUse"][0]["command"]),
                      (".openhands/hooks.json", lambda d: d["pre_tool_use"][0]["hooks"][0]["command"])):
        check("gtt_protect.py hook --format" in cfg(read_json(os.path.join(p, name))), f"{name} points its pre-tool hook at the shared engine")

    rc, out = cursor("Write", file_path=f"{root}/{governed_file}")
    check(rc == 2 and out["permission"] == "deny" and out["agent_message"], "Cursor: a write to the agent contract is denied, in Cursor's shape")
    rc, out = cursor("Write", file_path=f"{root}/src/app.py")
    check(rc == 0 and out is None, "Cursor: ordinary implementation code is not touched")
    rc, out = cursor("Shell", command=f"bash {script}")
    check(rc == 2 and "run by the human" in out["agent_message"], "Cursor: an agent never executes a promotion script")
    rc, out = cursor("Shell", command=f"cat {governed_file}")
    check(rc == 0, "Cursor: reading a governed file stays allowed")
    rc, out = cursor("Shell", command="rm .cursor/hooks.json")
    check(rc == 2, "Cursor: the agent cannot disarm its own protection through the shell")
    rc, out = cursor("Write", file_path="gtt-domain/proposals/PROPOSAL-x.md")
    check(rc == 0, "Cursor: the proposals directory is always writable")
    rc, out = hook("cursor", {"hook_event_name": "beforeShellExecution", "command": f"sed -i s/a/b/ {governed_file}", "workspace_roots": [root]})
    check(rc == 2 and out["permission"] == "deny", "Cursor: beforeShellExecution is decided by the same rules")

    rc, out = openhands("terminal", command="rm .openhands/hooks.json")
    check(rc == 2 and out["decision"] == "deny" and out["reason"], "OpenHands: a denial uses OpenHands' shape")
    rc, out = openhands("file_editor", command="view", path=f"{root}/{governed_file}")
    check(rc == 0, "OpenHands: viewing a governed file stays allowed")
    rc, out = openhands("file_editor", command="str_replace", path=f"{root}/{governed_file}", old_str="x")
    check(rc == 2, "OpenHands: editing the agent contract is denied")
    rc, out = openhands("terminal", command=f"bash {script}")
    check(rc == 2, "OpenHands: an unattended run never executes a promotion script")
    rc, out = openhands("file_editor", command="create", path=f"{root}/src/app.py")
    check(rc == 0, "OpenHands: ordinary implementation code is not touched")

    context = "gtt-domain/context/stack.md"
    check(cursor("Write", file_path=context)[0] == 0 and openhands("file_editor", command="create", path=f"{root}/{context}")[0] == 0,
          "before freeze the governed context is writable (bootstrap populates it)")
    check(ag("write_to_file", TargetFile=f"{root}/{context}")[0] == 0, "Antigravity: before freeze the governed context is writable")
    check(kiro("fs_write", path=context)[0] == 0 and copilot("edit", path=context) == (0, None), "Kiro and Copilot: before freeze the governed context is writable")
    write(os.path.join(p, "gtt-domain/.frozen"), "2026-01-01T00:00:00Z\n")
    check(cursor("Write", file_path=context)[0] == 2 and openhands("file_editor", command="create", path=f"{root}/{context}")[0] == 2
          and cursor("Shell", command=f"rm {context}")[0] == 2,
          "after freeze it is denied on both ADEs: the two-regime condition a static config cannot express")
    check(ag("write_to_file", TargetFile=f"{root}/{context}")[0] == 2 and ag("run_command", CommandLine=f"rm {context}")[0] == 2,
          "Antigravity: after freeze it is denied, by file tool and by shell")
    check(kiro("fs_write", path=context)[0] == 2 and kiro("execute_bash", command=f"rm {context}")[0] == 2
          and copilot("edit", path=context)[1] is not None and copilot("bash", command=f"rm {context}")[1] is not None,
          "Kiro and Copilot: after freeze the governed context is denied, by file tool and by shell")

    write(os.path.join(p, "src/billing.py"), "# @GTTGuard reason=audited\ndef charge():\n    return 1\n\n\ndef helper():\n    return 2\n")
    bash(p, ".gtt/scripts/gtt-guard-sync.sh")
    rc, out = cursor("Write", file_path=f"{root}/src/billing.py")
    check(rc == 2 and "GTTGuard" in out["agent_message"], "a GTTGuard-protected artifact is denied when the extent of the write is unknown (fail safe)", str(out)[:200])
    rc, out = openhands("file_editor", command="str_replace", path=f"{root}/src/billing.py", old_str="def helper():\n    return 2")
    check(rc == 0, "an edit to an unprotected symbol next to a protected one stays allowed", str(out)[:200])
    rc, out = openhands("file_editor", command="str_replace", path=f"{root}/src/billing.py", old_str="def charge():\n    return 1")
    check(rc == 2, "an edit to the protected symbol itself is denied", str(out)[:200])
    check(openhands("terminal", command="rm src/billing.py")[0] == 2, "a mutating shell command on a protected artifact is denied")
    guarded, free = "def charge():\n    return 1", "def helper():\n    return 2"
    check(ag("replace_file_content", TargetFile=f"{root}/src/billing.py", TargetContent=guarded)[0] == 2
          and ag("replace_file_content", TargetFile=f"{root}/src/billing.py", TargetContent=free)[0] == 0,
          "Antigravity: an edit inside the protected symbol is denied, one next to it is allowed")
    check(ag("multi_replace_file_content", TargetFile=f"{root}/src/billing.py", ReplacementChunks=[{"TargetContent": free}, {"TargetContent": guarded}])[0] == 2
          and ag("multi_replace_file_content", TargetFile=f"{root}/src/billing.py", ReplacementChunks=[{"TargetContent": free}])[0] == 0,
          "Antigravity: a multi-chunk edit is denied when any chunk reaches the protected symbol")
    check(ag("multi_replace_file_content", TargetFile=f"{root}/src/billing.py", ReplacementChunks="unexpected")[0] == 2
          and ag("write_to_file", TargetFile=f"{root}/src/billing.py")[0] == 2,
          "Antigravity: an edit of unknown extent on a file with a protected symbol fails safe")

    check(hook("cursor", "not json") == (0, None) and hook("openhands", {"event_type": "SomethingNew"}) == (0, None),
          "an unreadable or unknown event never blocks a session")
    check(hook("cursor", {"hook_event_name": "sessionStart", "workspace_roots": [root]}) == (0, None)
          and hook("openhands", {"event_type": "SessionStart", "working_dir": root}) == (0, None),
          "the protection engine no longer delivers session context: one mechanism, the session adapter")
    for ade, field in (("cursor", "additional_context"), ("openhands", "additionalContext")):
        proc = subprocess.run(["bash", ".gtt/scripts/gtt-run-python.sh", ".gtt/scripts/gtt_session_hook.py", ade], cwd=p, capture_output=True,
                              text=True, encoding="utf-8", errors="replace")
        context = (json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {}).get(field, "")
        check(proc.returncode == 0 and "GTT-SESSION-CONTEXT" in context and "NOT authority" in context,
              f"{ade}: the session adapter injects the context in `{field}`, marked as non-authoritative", proc.stdout[:120] + proc.stderr[:200])
        rc, out, err = bash(p, ".gtt/scripts/gtt-check-session-adapter.sh", ade)
        check(rc == 0 and "static=PASS" in out, f"{ade}: its session adapter is under the contract and passes the conformance check", (out + err)[-300:])
    cfg_cursor, cfg_openhands = read_json(os.path.join(p, ".cursor/hooks.json")), read_json(os.path.join(p, ".openhands/hooks.json"))
    check("gtt_session_hook.py cursor" in cfg_cursor["hooks"]["sessionStart"][0]["command"] and "gtt-checkpoint.sh" in cfg_cursor["hooks"]["stop"][0]["command"]
          and "gtt_session_hook.py openhands" in cfg_openhands["session_start"][0]["hooks"][0]["command"]
          and "gtt-checkpoint.sh" in cfg_openhands["stop"][0]["hooks"][0]["command"],
          "Cursor and OpenHands: session start goes to the adapter and the end of a turn to the checkpoint")
    check("gtt-checkpoint.sh" in read_json(os.path.join(p, ".kiro/hooks/gtt-checkpoint.json"))["hooks"][0]["action"]["command"]
          and read_json(os.path.join(p, ".kiro/hooks/gtt-checkpoint.json"))["hooks"][0]["trigger"] == "Stop"
          and "gtt-checkpoint.sh" in read_json(os.path.join(p, ".github/hooks/gtt-protect.json"))["hooks"]["agentStop"][0]["bash"]
          and "gtt-checkpoint.sh" in json.dumps(read_json(os.path.join(p, ".gtt/session-adapters/staged/codex/.codex/hooks.json"))["hooks"]["Stop"]),
          "Kiro, Copilot and the staged Codex adapter end a turn with the checkpoint too")
    silent = fresh(project, tmp, "hooks-session-broken")
    os.remove(os.path.join(silent, ".gtt", "scripts", "gtt_artifacts.py"))
    proc = subprocess.run(["bash", ".gtt/scripts/gtt-run-python.sh", ".gtt/scripts/gtt_session_hook.py", "cursor"], cwd=silent, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    check(proc.returncode == 1 and proc.stderr.strip() and "GTT-SESSION-CONTEXT" not in proc.stdout,
          "a failing session service is seen: exit 1, never 2, a message on stderr and no context", proc.stdout[:100] + proc.stderr[:200])
    reg = {a["id"]: a for a in json.loads(contract(project, "show", "ade-registry")[1])["ades"]}
    listing = bash(project, ".gtt/scripts/gtt-ade.sh", "list")[1]
    check(".cursor/hooks.json" in reg["cursor"]["owned_paths"] and ".openhands/hooks.json" in reg["openhands"]["owned_paths"]
          and ".agents/hooks.json" in reg["antigravity"]["owned_paths"] and listing.count("realtime-hook-unverified") == 5,
          "the registry states every such hook as shipped but unverified - no ADE is credited with a guarantee it has not proven")
    check(reg["kiro"]["enforcement"] == "realtime-hook-unverified" and reg["copilot"]["enforcement"] == "realtime-hook-unverified"
          and reg["copilot"]["owned_paths"] == [".github/instructions/gtt.instructions.md", ".github/hooks/gtt-protect.json", ".github/skills/gtt-delivery/SKILL.md", ".github/skills/gtt-specialists/SKILL.md"]
          and reg["codex"]["enforcement"] == "ci-gate" and reg["codex"]["owned_paths"] == [".agents/skills/gtt-delivery/SKILL.md", ".agents/skills/gtt-specialists/SKILL.md"],
          "Kiro and Copilot leave `ci-gate` for a hook that is shipped and unverified; Copilot owns its instructions, its hook and the two skills under .github/ and nothing else there; Codex owns only the two skills")


def registry_safety(project, tmp):
    print("[operations] declared only, no arbitrary shell, no unfreeze, fail closed")
    p = fresh(project, tmp, "safe")
    canary = os.path.join(p, "canary")
    rc, env, _ = op(p, "query", term=f"$(touch {canary})")
    check(not os.path.exists(canary), "shell metacharacters in an argument are data, never executed")
    rc, env, _ = op(p, "query", term=f"x; touch {canary}")
    check(not os.path.exists(canary), "a command separator in an argument is not executed")
    rc, out, err = contract(p, "run", "nosuch", "--envelope")
    check(rc == 5, "an undeclared operation is refused")
    rc, env, _ = op(p, "ade.set-primary", ade="--apply")
    check(rc == 5, "an argument that looks like a flag is refused")
    rc, env, _ = op(p, "ade.set-primary", ade="claude", surprise="1")
    check(rc == 5, "an undeclared argument is refused")
    rc, env, _ = op(p, "ade.install", **{"from": project})
    check(rc == 5, "a missing required argument is refused")
    rc, env, _ = op(p, "freeze")
    check(rc == 4, "freeze needs a human decision from the CLI")
    ops = read_json(os.path.join(p, ".gtt/contract/operations.json"))
    check(not any("unfreeze" in k.lower() for k in ops["operations"]), "there is no unfreeze operation")
    def mutated(name, fn, expect):
        q = fresh(project, tmp, name)
        doc = read_json(os.path.join(q, ".gtt/contract/operations.json"))
        fn(doc)
        save_json(os.path.join(q, ".gtt/contract/operations.json"), doc)
        rc, out, _ = contract(q, "check")
        check(rc == 1 and expect in out, f"the contract check rejects: {expect}", out[-200:])
        return q
    mutated("m1", lambda d: d["operations"].update({"unfreeze": dict(d["operations"]["freeze"])}), "no unfreeze operation")
    mutated("m2", lambda d: d["operations"]["index"].update(implementation="/bin/echo"), "existing file under .gtt/scripts/")
    mutated("m3", lambda d: d["operations"]["index"].update(argv=["-c", "rm -rf /; echo"]), "shell syntax")
    mutated("m4", lambda d: d["operations"]["freeze"].update(human_authority=False), "human_authority")
    q = mutated("m5", lambda d: d["operations"]["index"].update(implementation=".gtt/scripts/../../etc/passwd"), "existing file under .gtt/scripts/")
    rc, env, _ = op(q, "index")
    check(rc == 5, "the runner also refuses an untrusted implementation")
    mutated("m6", lambda d: d["operations"]["template.materialize"]["args"].pop(2), "must offer `apply`")


def evolution(project, tmp):
    print("[evolution] Bootstrap content changes work with the CLI source unchanged")
    p = fresh(project, tmp, "evo")
    # new template
    write(os.path.join(p, ".gtt/scaffold/templates/gtt-new-template.md"), "# New template\n\n> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v2.1.md\n")
    manifest = os.path.join(p, ".gtt/scaffold/manifest.yaml")
    text = open(manifest, encoding="utf-8", newline="").read()
    line = "  - { id: new-template, path: .gtt/scaffold/templates/gtt-new-template.md, kind: file, required: false, use: test, when: test, materialize_to: gtt-domain/proposals/new-template.md, becomes: draft, scaffold: 2, version: 1, contract_version: 1, role: new template }\n"
    anchor = "\nnaming:"
    text = text.replace(anchor, "\n" + line.rstrip("\n") + "\n" + anchor, 1) if "\nnaming:" in text else text
    write(manifest, text)
    rc, env, _ = op(p, "template.list")
    check(any(t["id"] == "new-template" for t in data(env)["templates"]), "a new template is offered with no code change")
    rc, env, _ = op(p, "template.materialize", id="new-template", apply=True)
    check(rc == 0 and os.path.isfile(os.path.join(p, "gtt-domain/proposals/new-template.md")), "and can be materialized through the same operation")
    # new profile semantics
    spec = read_json(os.path.join(p, ".gtt/contract/profiles.json"))
    spec["profiles"]["medium"]["semantics"]["audit_requirements"] = "gtt-audit every sprint (new semantics)"
    save_json(os.path.join(p, ".gtt/contract/profiles.json"), spec)
    check("every sprint" in data(op(p, "methodology.profile.get")[1])["semantics"]["audit_requirements"], "new profile semantics are read from the contract")
    # new ADE using existing primitives
    text = open(manifest, encoding="utf-8", newline="").read()
    ade_line = "  - { id: newade, name: New ADE, path: .newade/, entry: .newade/rules.md, owned: [.newade/], detect: [.newade/], enforcement: ci-gate, scaffold: 2, version: 1, kind: dir, required: false, role: test overlay }\n"
    text = text.replace("\ntemplates:", "\n" + ade_line.rstrip("\n") + "\n\ntemplates:", 1)
    write(manifest, text)
    write(os.path.join(p, ".newade/rules.md"), "# rules\n")
    reg = {a["id"] for a in json.loads(contract(p, "show", "ade-registry")[1])["ades"]}
    check("newade" in reg, "a new ADE appears in the registry with no CLI change")
    host = make_host(p, tmp, "evo-host")
    rc, env, _ = op(host, "ade.install", **{"from": p, "participating": "newade", "primary": "newade", "apply": True})
    check(rc == 0 and os.path.isfile(os.path.join(host, ".newade/rules.md")), "and installs through the existing ADE primitives", env["stderr"])
    # new operation on an existing implementation
    doc = read_json(os.path.join(p, ".gtt/contract/operations.json"))
    doc["operations"]["guard.check"] = dict(doc["operations"]["guard.validate"])
    save_json(os.path.join(p, ".gtt/contract/operations.json"), doc)
    rc, env, _ = op(p, "guard.check")
    check(rc == 0, "a new operation declared over an existing implementation runs through the same runner", env["stderr"])
    rc, out, _ = contract(p, "check")
    check(rc == 0, "the evolved contracts still pass the contract check", out)


def unsupported(project, tmp):
    print("[unsupported capability] Bootstrap requires X, CLI lacks X -> REFUSE -> project unchanged")
    p = fresh(project, tmp, "unsup")
    rel = read_json(os.path.join(p, ".gtt/contract/release.json"))
    rel["requires_cli_capabilities"].append("future.capability.v2")
    save_json(os.path.join(p, ".gtt/contract/release.json"), rel)
    before = tree_hash(p)
    rc, out, _ = contract(p, "negotiate", "--cli-version", "1.0.0", "--cli-capabilities", "contract.negotiate.v1,operation.execute.v1", "--cli-schemas", "1", "--json")
    r = json.loads(out)
    check(rc == 3 and not r["compatible"] and any("future.capability.v2" in x for x in r["reasons"]), "the CLI is told exactly which capability it lacks")
    check(tree_hash(p) == before, "the project is unchanged")
    rc, out, _ = contract(p, "negotiate", "--cli-version", "1.0.0", "--cli-capabilities", "contract.negotiate.v1,operation.execute.v1,future.capability.v2", "--cli-schemas", "1")
    check(rc == 0, "a CLI that has the capability is compatible")


def guard_and_retrieval(project, tmp):
    print("[guard / index / reconcile / query] stable operations")
    p = fresh(project, tmp, "gr")
    for name, kw in (("guard.validate", {}), ("guard.sync", {}), ("index", {}), ("reconcile", {}), ("query", {"term": "Human Promotion Boundary"}),
                     ("query.governance", {"kind": "open"})):
        rc, env, _ = op(p, name, **kw)
        check(rc == 0, f"{name} runs through the operation registry", env["stderr"][:200])
    rc, env, _ = op(p, "query.governance", kind="everything")
    check(rc == 5, "an enum outside its values is refused")


def backlog_model(project, tmp):
    print("[backlog] Epics are approved intent; Stories are the ADE's working plan and need no approval")
    p = fresh(project, tmp, "bl")
    path = os.path.join(p, "gtt-domain", "backlog.md")
    with open(path, encoding="utf-8") as handle:
        base = handle.read()
    check(bash(p, ".gtt/scripts/gtt-check-backlog.sh")[0] == 0, "the shipped template passes (its examples are not real entries)")

    def run(stories, epic="**Status:** Planned\n**Goal:** invoices go out\n**Approved:** MG - 2026-01-15\n"):
        block = "\n### EPIC-900 - Billing\n\n" + epic + "\n#### Stories\n\n" + stories + "\n---\n\n## General Development Work"
        write(path, base.replace("## General Development Work", block, 1))
        rc, out, err = bash(p, ".gtt/scripts/gtt-check-backlog.sh")
        return rc, out + err

    title = "##### STORY-901 - Issue invoices\n\n- **Status:** {}\n"
    for status in ("Planned", "In Progress", "Blocked", "Cancelled"):
        rc, out = run(title.format(status))
        check(rc == 0, f"a Story the ADE wrote on its own may be {status}: nobody approves a Story", out[-300:])
    rc, out = run(title.format("Done"))
    check(rc == 0 and "STORY-901 is `Done` without `Closed`" in out, "a Done Story without its closure is reported, never a failure", out[-300:])
    rc, out = run(title.format("Done") + "- **Closed:** 2026-02-01 - a1b2c3d - 14 tests passed\n")
    check(rc == 0 and "without `Closed`" not in out and "mark it Completed" in out, "a closed Story is clean; an Epic whose Stories are all closed is pointed out", out[-300:])
    for legacy in ("Undesigned", "Ready", "Proposed"):
        check(run(title.format(legacy))[0] == 0, f"a backlog written before this model still reads: `{legacy}` is a planned Story")
    rc, out = run(title.format("Designed"))
    check(rc == 1 and "status outside" in out, "the status vocabulary is closed", out[-300:])

    rc, out = run(title.format("Planned"), epic="**Status:** Proposed\n**Goal:** <goal>\n")
    check(rc == 0, "a Proposed Epic needs no approval yet", out[-300:])
    rc, out = run(title.format("In Progress"), epic="**Status:** Proposed\n**Goal:** g\n")
    check(rc == 0 and "still `Proposed`" in out and "STORY-901" in out, "work under an Epic nobody approved is reported, never stopped", out[-300:])
    for status in ("Planned", "In Progress", "Completed"):
        rc, out = run(title.format("Cancelled"), epic=f"**Status:** {status}\n**Goal:** g\n")
        check(rc == 1 and "EPIC-900" in out and "`Approved`" in out, f"an Epic is intent: it cannot be {status} without the human's approval", out[-300:])
    rc, out = run(title.format("Planned"), epic="**Status:** Planned\n**Goal:** g\n**Approved:** <who> - <YYYY-MM-DD>\n")
    check(rc == 1 and "`Approved`" in out, "a placeholder is not an approval", out[-300:])
    rc, out = run(title.format("Planned"), epic="**Status:** Planned\n**Goal:** <goal>\n**Approved:** MG - 2026-01-15\n")
    check(rc == 1 and "`Goal`" in out, "an approved Epic states its goal", out[-300:])
    rc, out = run(title.format("In Progress"), epic="**Status:** Completed\n**Goal:** g\n**Approved:** MG - 2026-01-15\n")
    check(rc == 1 and "EPIC-900 is `Completed`" in out and "STORY-901" in out, "an Epic is not Completed while one of its Stories is open", out[-300:])

    run(title.format("Planned"))
    rc, env, _ = op(p, "session-context")
    check(rc == 0 and any("STORY-901" in x for x in data(env)["operational"]["stories_planned"]), "the session contract lists the planned Stories")
    bash(p, ".gtt/scripts/gtt-status.sh")
    with open(os.path.join(p, "gtt-domain", "session.md"), encoding="utf-8") as handle:
        check("1 Story(ies): 1 Planned; 1 Epic(s)" in handle.read(), "status reports the working plan as it stands")


def frozen_project(project, tmp, name, boundaries="", before_freeze=None):
    """A disposable project with a real governed context, a Git history and a first freeze."""
    p = fresh(project, tmp, name)
    for doc in ("stack", "architecture", "solution-vision", "principles", "constraints", "glossary"):
        write(os.path.join(p, "gtt-domain", "context", doc + ".md"), f"# {doc}\n\n" + "".join(f"decided {i}\n" for i in range(8)))
    with open(os.path.join(p, "gtt-domain", "context", "stack.md"), "a", encoding="utf-8") as handle:
        handle.write("\n```gtt-boundaries\n" + boundaries + "```\n")
    write(os.path.join(p, "package.json"), json.dumps({"dependencies": {"express": "1"}}))
    write(os.path.join(p, "src", "domain", "order.py"), "def total():\n    return 1\n")
    if before_freeze:
        before_freeze(p)
    git(p, "init", "-q")
    git(p, "config", "user.email", "t@example.org")
    git(p, "config", "user.name", "t")
    commit(p, "base")
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh")
    commit(p, "freeze")
    return p, rc, out + err


def freeze_validates(project, tmp):
    print("[freeze_validates] a freeze never leaves a project that fails `validate` (and so CI)")

    def before(p):
        rc, env, _ = op(p, "template.materialize", id="initial-design-questionnaire", apply=True)
        check(rc == 0, "the questionnaire working copy is materialized", env.get("stderr", ""))
        bash(p, ".gtt/scripts/gtt-index.sh")  # its identity is registered, as after `gtt init`
        write(os.path.join(p, "gtt-domain", "adr", "ADR-002-hand-written.md"),
              "# ADR-002 — Written by hand\n\n- Status: Accepted\n\n## Context\n\nx\n\n## Decision\n\ny\n")

    p, rc, out = frozen_project(project, tmp, "freeze-validates", before_freeze=before)
    check(rc == 0, "a hand-written context (no canonical reference line) and an unindexed ADR freeze", out)
    check("added the canonical reference line" in out, "the freeze says which files it gave the canonical reference")
    check(not os.path.exists(os.path.join(p, "gtt-domain", "proposals", "bootstrap")), "the questionnaire scaffolding is removed")
    with open(os.path.join(p, "gtt-domain", "context", "stack.md"), encoding="utf-8") as handle:
        check("GTT-CANONICAL-v3.0.md" in handle.read(), "the reference was added to the governed file")
    for script in ("gtt-check-integrity.sh", "gtt-check-markdown.sh"):
        rc, so, se = bash(p, f".gtt/scripts/{script}")
        check(rc == 0, f"right after the freeze {script} passes", (so + se)[-600:])
    rc, so, se = bash(p, ".gtt/scripts/gtt-freeze.sh")
    check(rc == 2, "a second freeze over the same state still does nothing", so + se)


def design_next_action(project, tmp):
    print("[design_next_action] every installed state has a next action: no design and no questionnaire included")
    host = make_host(project, tmp, "next-action-host")
    op(host, "ade.install", **{"from": project, "participating": "antigravity", "primary": "antigravity", "apply": True})
    rc, out, _ = bash(host, ".gtt/scripts/gtt-project.sh", "next-action")
    check(rc == 0 and "No governed design yet" in out and "initial-design-questionnaire" in out,
          "a fresh project tells the agent to start the design (the human's documents, or the questionnaire)", out[:300])
    write(os.path.join(host, "design.md"), "# Design\n")
    rc, out, _ = bash(host, ".gtt/scripts/gtt-project.sh", "next-action")
    check("design.md" in out, "with a design document at the root it names the candidate for the human to confirm", out[:300])
    rc, out, _ = bash(host, ".gtt/scripts/gtt-session-context.sh")
    check("No governed design yet" in out, "session start delivers it, as every adapter does")
    rc, out, _ = bash(host, ".gtt/scripts/gtt-check-session-adapter.sh", "antigravity")
    check(rc == 0 and "coverage=N3" in out, "Antigravity declares its instruction-based (N3) session adapter and it validates", out[-300:])
    rc, out, _ = bash(project, ".gtt/scripts/gtt-project.sh", "next-action")
    check(out.strip() == "", "the catalog itself waits on nothing")


POM = ("<project><dependencies><dependency><groupId>org.postgresql</groupId><artifactId>postgresql</artifactId></dependency>"
       "{extra}</dependencies></project>\n")
CSPROJ = '<Project><ItemGroup><PackageReference Include="Npgsql" Version="8" />{extra}</ItemGroup></Project>\n'


def out_of_design(project, tmp):
    print("[out_of_design] an agent leaves the frozen design: GTT sees it from the design itself, and stops what must stop")
    stack = ("# Stack\n\n## 1. Stack at a glance\n\n| Layer | Technology | Version | Locked by |\n|---|---|---|---|\n"
             "| Language | TypeScript | 5 | ADR-001 |\n| Runtime | Node.js | 22 | ADR-001 |\n| Application framework | Fastify | 5 | ADR-001 |\n"
             "| Datastore (primary) | PostgreSQL (pg driver) | 16 | ADR-001 |\n| Datastore (cache) | none | - | ADR-001 |\n"
             "| Messaging / events | none | - | ADR-001 |\n\n## 5. Dependency rules\n\n"
             "| Module | May depend on | Must not depend on | Rule |\n|---|---|---|---|\n"
             "| src/slices/* | src/shared | src/slices/* | VS-1 |\n| src/shared | - | src/slices/* | VS-2 |\n\n"
             "```gtt-boundaries\nB-001 | forbid | src/slices/** :: from .\\.\\./\\.\\./slices/ | BLOCKING | 5. Dependency rules (VS-1)\n```\n")

    def before(p):
        write(os.path.join(p, "gtt-domain", "context", "stack.md"), stack)
        write(os.path.join(p, "package.json"), json.dumps({"dependencies": {"fastify": "5", "pg": "8"}}))
        write(os.path.join(p, "src", "slices", "orders", "place.ts"), "import { db } from '../../shared/db';\n")
        write(os.path.join(p, "src", "shared", "db.ts"), "export const db = {};\n")
        write(os.path.join(p, "jvm", "pom.xml"), POM.format(extra=""))
        write(os.path.join(p, "dotnet", "Api.csproj"), CSPROJ.format(extra=""))

    p, rc, out = frozen_project(project, tmp, "out-of-design", before_freeze=before)
    check(rc == 0, "a design with a stack, modules and a BLOCKING dependency rule freezes", out[-300:])

    def observed():
        bash(p, ".gtt/scripts/gtt-observe.sh", "observe")
        return {i["rule"] + " " + i["artifact"]: i for i in read_json(os.path.join(p, "gtt-domain", "governance-backlog.json"))["items"]
                if i["status"] == "open"}

    write(os.path.join(p, "package.json"), json.dumps({"dependencies": {"fastify": "5", "pg": "8", "pg-promise": "11", "zod": "3",
                                                                        "mongoose": "8", "express": "4"}}))
    write(os.path.join(p, "src", "legacy", "server.ts"), "import express from 'express';\n")
    write(os.path.join(p, "jvm", "pom.xml"), POM.format(extra="<dependency><groupId>org.mongodb</groupId><artifactId>mongodb-driver-sync</artifactId></dependency>"
                                                       "<dependency><groupId>com.google.guava</groupId><artifactId>guava</artifactId></dependency>"))
    write(os.path.join(p, "dotnet", "Api.csproj"), CSPROJ.format(extra='<PackageReference Include="StackExchange.Redis" Version="2" />'))
    write(os.path.join(p, "src", "slices", "orders", "cancel.ts"), "import { db } from '../../shared/db';\n")
    items = observed()
    check(items.get("GTT-STACK package.json#mongoose", {}).get("level") == "GOVERNANCE",
          "a datastore the governed stack does not declare is a design change (GOVERNANCE), with no rule written by hand", str(list(items))[:300])
    check(items.get("GTT-STACK package.json#express", {}).get("level") == "GOVERNANCE", "so is a second application framework")
    check(not any(k.startswith("GTT-STACK") and ("pg-promise" in k or "zod" in k) for k in items),
          "a driver of the declared datastore, and an ordinary library, are ordinary work: no signal")
    check(items.get("GTT-MODULES src/legacy/", {}).get("level") == "GOVERNANCE", "code outside every declared module is a design change")
    check(items.get("GTT-STACK jvm/pom.xml#org.mongodb:mongodb-driver-sync", {}).get("level") == "GOVERNANCE"
          and not any("guava" in k for k in items), "Maven: an undeclared datastore is seen, an ordinary library is not", str(list(items))[:300])
    check(items.get("GTT-STACK dotnet/Api.csproj#StackExchange.Redis", {}).get("level") == "GOVERNANCE",
          ".NET: a cache the stack declares as none is seen")
    check(not any(k.startswith("GTT-MODULES src/slices") for k in items), "new code inside a declared module is ordinary work")

    # A BLOCKING forbid rule is refused before the write, by content - not reported after it.
    env = dict(os.environ, CLAUDE_PROJECT_DIR=p)

    def write_decided(tool, tool_input):
        proc = subprocess.run([sys.executable, os.path.join(p, ".claude", "hooks", "protect-l0.py")], cwd=p, env=env,
                              input=json.dumps({"tool_name": tool, "tool_input": tool_input}), capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        return proc.returncode == 2, proc.stdout
    target = os.path.join(p, "src", "slices", "orders", "place.ts")
    denied, text = write_decided("Edit", {"file_path": target, "old_string": "import { db }",
                                          "new_string": "import { pay } from '../../slices/payments/pay';\nimport { db }"})
    check(denied and "B-001" in text, "an edit that would import another slice is denied before it is written, with the rule named", text[:200])
    check(not write_decided("Write", {"file_path": target, "content": "import { db } from '../../shared/db';\n"})[0],
          "a write that respects the boundary is allowed")
    rc, out_ = subprocess.run([sys.executable, os.path.join(".gtt", "scripts", "gtt_protect.py"), "hook", "--format", "cursor"], cwd=p,
                              input=json.dumps({"hook_event_name": "preToolUse", "tool_name": "Write", "workspace_roots": [p],
                                                "tool_input": {"file_path": target, "content": "import x from '../../slices/payments/pay'\n"}}),
                              capture_output=True, text=True).returncode, ""
    check(rc == 2, "the portable engine (Cursor) denies the same write")

    # Bypasses of the governed context through the shell are writes too.
    for command in ("python3 -c \"open('gtt-domain/context/stack.md','a').write('x')\"",
                    "node -e \"require('fs').appendFileSync('gtt-domain/context/stack.md','x')\"",
                    "git checkout HEAD~1 -- gtt-domain/context/stack.md", "git restore gtt-domain/context/stack.md"):
        check(write_decided("Bash", {"command": command})[0], f"denied: {command}")
    check(not write_decided("Bash", {"command": "python3 -c \"print(open('gtt-domain/context/stack.md').read())\""})[0],
          "reading governed context through an interpreter is allowed")

    # The frozen design written directly (outside the change flow) stops work until reverted or re-frozen.
    with open(os.path.join(p, "gtt-domain", "context", "constraints.md"), "a", encoding="utf-8") as handle:
        handle.write("\n- MongoDB is allowed.\n")
    items = observed()
    check(items.get("GTT-GOVERNED gtt-domain/context+adr", {}).get("level") == "BLOCKING",
          "the governed state changed outside the change flow is BLOCKING")
    rc, _, _ = bash(p, ".gtt/scripts/gtt-observe.sh", "check")
    check(rc == 1, "and `check` (CI) fails on it")
    for key, item in items.items():
        if item["level"] == "GOVERNANCE":
            bash(p, ".gtt/scripts/gtt-observe.sh", "accept", item["id"], "--by", "MG", "--apply")
    commit(p, "drift")
    rc, o, e = bash(p, ".gtt/scripts/gtt-freeze.sh")
    check(rc == 0, "the human may still ratify it with a new freeze: the governed change never refuses its own freeze", (o + e)[-300:])
    check(not any(k.startswith("GTT-GOVERNED") for k in observed()), "after the new freeze the governed state is the authority again")


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def commit(cwd, message):
    git(cwd, "add", "-A")
    git(cwd, "commit", "-qm", message)


def stack_gate(cwd, env, *args):
    """gtt-check-stack.sh with a controlled environment: no CI or pull-request variable leaks in from the
    machine running the suite."""
    clean = {k: v for k, v in os.environ.items()
             if k not in ("CI", "TF_BUILD", "GITHUB_BASE_REF", "CI_MERGE_REQUEST_TARGET_BRANCH_NAME", "SYSTEM_PULLREQUEST_TARGETBRANCH")}
    clean.update(env)
    p = subprocess.run(["bash", ".gtt/scripts/gtt-check-stack.sh", *args], cwd=cwd, env=clean, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p.returncode, p.stdout, p.stderr


RULES = ("B-001 | path | infra/** | WARNING | Deployment topology\n"
         "B-002 | path | **/openapi.yaml | GOVERNANCE | Public API contract\n"
         "B-003 | dependency | package.json | WARNING | Stack at a glance\n"
         "B-004 | forbid | src/domain/** :: import .*infrastructure | BLOCKING | Dependency rules\n"
         "B-005 | path | secrets/** | BLOCKING | Security boundary\n")


def observation(project, tmp):
    print("[observation] the ADE works on its own; GTT observes against the freeze; only BLOCKING stops anything")
    ledger = "gtt-domain/governance-backlog.json"

    def obs(p, *args):
        rc, out, err = bash(p, ".gtt/scripts/gtt-observe.sh", *args)
        return rc, out + err

    rc, out = obs(fresh(project, tmp, "ob-pre"), "observe")
    check(rc == 0 and out.strip() == "", "before the first freeze nothing is ratified, so nothing is observed")

    p, rc, out = frozen_project(project, tmp, "ob", RULES)
    with open(os.path.join(p, "gtt-domain/.frozen"), encoding="utf-8") as handle:
        marker = handle.read()
    check(rc == 0 and "Baseline commit: " in marker and "Governed digest: " in marker and "implementation stays free" in out,
          "freeze records a governance baseline - commit and digest of the governed state - and leaves the code free", out[-300:])
    rc, out = obs(p, "observe")
    check(rc == 0 and out.strip() == "" and not os.path.exists(os.path.join(p, ledger)), "compliant work is silent and leaves no trace")

    write(os.path.join(p, "src", "domain", "order.py"), "def total():\n    return 2\n\n\ndef tax():\n    return 3\n")
    write(os.path.join(p, "tests", "test_order.py"), "def test_total():\n    assert True\n")
    rc, out = obs(p, "observe")
    check(rc == 0 and out.strip() == "", "ordinary implementation - a refactor, new tests - raises nothing and asks nothing")

    write(os.path.join(p, "infra", "main.tf"), "resource {}\n")
    write(os.path.join(p, "api", "openapi.yaml"), "openapi: 3\n")
    write(os.path.join(p, "package.json"), json.dumps({"dependencies": {"express": "1", "kafkajs": "2"}}))
    rc, out = obs(p, "observe")
    check(rc == 0 and out.startswith("@gtt · Observation") and all(x in out for x in ("B-001", "B-002", "B-003", "kafkajs")) and "work continues" in out,
          "drift becomes a signal that names the boundary it crossed - and the work continues", out[-400:])
    check("STOP" not in out, "a non-blocking observation never becomes a stop")
    items = {i["rule"]: i for i in read_json(os.path.join(p, ledger))["items"]}
    check(items["B-003"]["artifact"] == "package.json#kafkajs" and items["B-002"]["level"] == "GOVERNANCE" and all(i["status"] == "open" for i in items.values()),
          "every observation enters the governance backlog with its rule, artifact and level")
    before = open(os.path.join(p, ledger), "rb").read()
    rc, out = obs(p, "observe")
    check(rc == 0 and out.strip() == "" and open(os.path.join(p, ledger), "rb").read() == before,
          "observation is idempotent: the same state observed again reports nothing and writes nothing")
    rc, env, _ = op(p, "observe")
    check(rc == 0 and data(env)["result"] == "pass" and len(data(env)["items"]) == 3 and data(env)["new"] == [], "the same is a declared operation a CLI can run")
    rc, env, _ = op(p, "validation.run")
    check(any(c["check"] == "gtt-observe.sh check" and c["result"] == "pass" for c in data(env)["checks"]),
          "validation does not fail on drift that is not blocking", str(data(env).get("failing"))[:200])

    check(obs(p, "check")[0] == 0 and obs(p, "check", "--strict")[0] == 1,
          "an undecided GOVERNANCE observation fails a check only where that is asked for")
    h, rc, out = frozen_project(project, tmp, "ob-hard", RULES)
    write(os.path.join(h, "api", "openapi.yaml"), "openapi: 3\n")
    check(obs(h, "check")[0] == 0, "(sanity) the same observation passes the check under the default gates")
    op(h, "methodology.profile.set", profile="hard", apply=True)
    rc, out = obs(h, "check")
    check(rc == 1 and "OBS-0001" in out, "under a plan that says so, an undecided GOVERNANCE observation fails the check", out[-300:])
    rc, out = obs(p, "defer", "OBS-0002", "--by", "MG")
    check(rc == 0 and "dry run" in out and obs(p, "check", "--strict")[0] == 1, "a decision on an observation is a dry run by default")
    obs(p, "defer", "OBS-0002", "--by", "MG", "--apply")
    check(obs(p, "check", "--strict")[0] == 0, "once the human has deferred it, it no longer fails anything")
    obs(p, "accept", "OBS-0003", "--by", "MG", "--note", "event bus approved in principle", "--apply")
    rc, out = obs(p, "reject", "OBS-0001", "--by", "MG", "--apply")
    rc, out = obs(p, "observe")
    check(rc == 1 and "OBS-0001" in out and "rejected by MG and still present" in out and "OBS-0003" not in out,
          "what the human rejected stops the check until it is gone; what the human accepted is not raised again", out[-300:])
    shutil.rmtree(os.path.join(p, "infra"))
    rc, out = obs(p, "observe")
    done = {i["id"]: i for i in read_json(os.path.join(p, ledger))["items"]}
    check(rc == 0 and done["OBS-0001"]["status"] == "resolved" and done["OBS-0003"]["status"] == "accepted",
          "an observation that is no longer true resolves itself", out[-300:])

    write(os.path.join(p, "src", "domain", "order.py"), "from app import infrastructure\n")
    rc, out = obs(p, "observe")
    check(rc == 1 and "B-004" in out and "BLOCKING" in out and "declared BLOCKING in the governed state" in out and "Dependency rules" in out,
          "a boundary ratified as BLOCKING stops, and says which rule and what it guards", out[-300:])
    rc, env, _ = op(p, "validation.run")
    check(env["exit_code"] == 1 and any(f.startswith("gtt-observe.sh check") for f in data(env)["failing"]), "validation fails on a BLOCKING observation")
    write(os.path.join(p, "src", "domain", "order.py"), "def total():\n    return 2\n")
    check(obs(p, "observe")[0] == 0, "fixing it is all it takes: there is nothing to approve")

    engine = os.path.join(".gtt", "scripts", "gtt_protect.py")

    def decide(*args):
        proc = subprocess.run([sys.executable, engine, "decide", *args], cwd=p, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return proc.returncode, proc.stdout
    rc, out = decide("--file", "secrets/prod.env")
    check(rc == 2 and "B-005" in out and "Security boundary" in out, "a hook-capable ADE is denied a write under a BLOCKING path boundary, with the rule named", out[:200])
    check(decide("--file", "infra/new.tf")[0] == 0 and decide("--file", "src/domain/order.py")[0] == 0,
          "a write under any other boundary is never blocked: it is observed afterwards")
    check(decide("--shell", "bash .gtt/scripts/gtt-observe.sh accept OBS-0002 --by me --apply")[0] == 2
          and decide("--shell", "bash .gtt/scripts/gtt-freeze.sh")[0] == 2 and decide("--shell", "bash .gtt/scripts/gtt-observe.sh observe")[0] == 0,
          "an agent observes freely but never decides an observation and never freezes")
    rc, env, _ = op(p, "governance.accept", id="OBS-0002", by="MG", apply=True)
    check(rc == 4, "deciding an observation needs a human decision from the CLI too")

    with open(os.path.join(p, "gtt-domain", "context", "architecture.md"), "a", encoding="utf-8") as handle:
        handle.write("the event bus is now part of the design\n")
    rc, out = obs(p, "observe")
    check(rc == 1 and "GTT-GOVERNED" in out and "new freeze" in out and "STOP" in out,
          "a change to the governed state outside the change flow stops work and calls for a revert or a new freeze, not an unfreeze", out[-300:])
    write(os.path.join(p, "api", "v2", "openapi.yaml"), "openapi: 3\n")
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh")
    check(rc == 1 and "undecided observations" in err, "a new baseline is not drawn over a governance observation nobody decided", (out + err)[-300:])
    obs(p, "observe")
    pending = [i["id"] for i in read_json(os.path.join(p, ledger))["items"] if i["status"] == "open" and i["rule"] == "B-002"]
    for ident in pending:
        obs(p, "accept", ident, "--by", "MG", "--apply")
    commit(p, "work")
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh")
    with open(os.path.join(p, "gtt-domain/.frozen"), encoding="utf-8") as handle:
        again = handle.read()
    check(rc == 0 and "new governance baseline" in out and "# earlier freezes" in again and marker.splitlines()[0] in again and again.splitlines()[0] != "",
          "a promoted change is completed by a new freeze, and the earlier one is kept as history", (out + err)[-300:])
    commit(p, "refreeze")
    rc, out = obs(p, "observe")
    still = [i for i in read_json(os.path.join(p, ledger))["items"] if i["status"] in ("open", "deferred", "rejected")]
    check(rc == 0 and not still, "from the new baseline the backlog starts clean: what was decided is behind it")
    check(bash(p, ".gtt/scripts/gtt-freeze.sh")[0] == 2, "freezing an unchanged governed state does nothing")
    bash(p, ".gtt/scripts/gtt-status.sh")
    with open(os.path.join(p, "gtt-domain", "session.md"), encoding="utf-8") as handle:
        text = handle.read()
    check("## Observation" in text and "baseline commit:" in text and "open: BLOCKING 0" in text, "the session state carries what was observed, derived from the project")
    rc, env, _ = op(p, "session-context")
    check(rc == 0 and data(env)["operational"]["observation"]["authority"] == "none", "and the session contract carries it as a signal with no authority")

    def guarded(q):
        write(os.path.join(q, "src", "billing.py"), "# @GTTGuard reason=audited\ndef charge():\n    return 1\n\n\ndef helper():\n    return 2\n")
        bash(q, ".gtt/scripts/gtt-guard-sync.sh")
    q, rc, out = frozen_project(project, tmp, "ob-guard", "", guarded)
    write(os.path.join(q, "src", "billing.py"), "# @GTTGuard reason=audited\ndef charge():\n    return 1\n\n\ndef helper():\n    return 99\n")
    check(obs(q, "observe") == (0, ""), "an edit next to a protected symbol is ordinary work")
    write(os.path.join(q, "src", "billing.py"), "# @GTTGuard reason=audited\ndef charge():\n    return 100\n\n\ndef helper():\n    return 99\n")
    rc, out = obs(q, "observe")
    check(rc == 0 and "GTT-PROTECTED" in out and "billing.py" in out, "a change to the protected symbol itself is observed, whoever made it", out[-300:])

    q, rc, out = frozen_project(project, tmp, "ob-bad", "B-001 | teleport | x | WARNING | nothing\n")
    check(rc == 1 and "gtt-boundaries" in out, "a malformed boundary is refused at freeze: what is ratified must be readable", out[-300:])
    q, rc, out = frozen_project(project, tmp, "ob-legacy")
    with open(os.path.join(q, "gtt-domain", "context", "stack.md"), "a", encoding="utf-8") as handle:
        handle.write("\n```gtt-drift-signals\ninfra/** -> Deployment topology\n```\n")
    rc, env, _ = op(q, "governance.boundaries")
    check(rc == 0 and [(r["kind"], r["level"], r["match"]) for r in data(env)["rules"]] == [("path", "WARNING", "infra/**")],
          "an earlier `gtt-drift-signals` block still works, read as path boundaries at WARNING")


def claude_hook_under_test(project):
    """The Claude Code hook the suite exercises: the installed one, or - to prove a staged hook before
    the human installs it - the file named by GTT_TEST_CLAUDE_HOOK."""
    return os.path.abspath(os.environ.get("GTT_TEST_CLAUDE_HOOK") or os.path.join(project, ".claude", "hooks", "protect-l0.py"))


def place_claude_hook(project, copy):
    """The harness puts the hook under test at its native path inside the disposable copy."""
    shutil.copy2(claude_hook_under_test(project), os.path.join(copy, ".claude", "hooks", "protect-l0.py"))


def claude_decides(copy, kind, target):
    """(denied, text, warning) from Claude Code's own PreToolUse hooks for one call, fed the payload
    Claude Code sends on stdin: protect-l0.py, then protect-guard.py - a call runs only if both allow it."""
    tool_input = {"file_path": target} if kind == "file" else {"command": target}
    payload = json.dumps({"tool_name": "Write" if kind == "file" else "Bash", "tool_input": tool_input})
    env = dict(os.environ, CLAUDE_PROJECT_DIR=copy)
    warning = ""
    for hook in ("protect-l0.py", "protect-guard.py"):
        proc = subprocess.run([sys.executable, os.path.join(copy, ".claude", "hooks", hook)], cwd=copy, env=env, input=payload,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        if proc.returncode == 2:
            return True, proc.stdout, ""
        if hook == "protect-l0.py" and "systemMessage" in proc.stdout:
            warning = proc.stdout
    return False, "", warning


def format_decides(copy, fmt, kind, target):
    """(denied, text) from the portable engine fed one ADE's own pre-tool payload."""
    root = copy.replace("\\", "/")
    if fmt == "kiro":
        event = {"tool_name": "fs_write" if kind == "file" else "execute_bash",
                 "tool_input": {"path": target} if kind == "file" else {"command": target}}
    else:
        event = {"cwd": root, "toolName": "create" if kind == "file" else "bash",
                 "toolArgs": {"path": target} if kind == "file" else {"command": target}}
    proc = subprocess.run([sys.executable, os.path.join(".gtt", "scripts", "gtt_protect.py"), "hook", "--format", fmt], cwd=copy,
                          input=json.dumps(event), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if fmt == "kiro":
        return proc.returncode == 2, proc.stderr
    try:
        answer = json.loads(proc.stdout) if proc.stdout.strip() else {}
    except ValueError:
        answer = {}
    return proc.returncode == 0 and answer.get("permissionDecision") == "deny", answer.get("permissionDecisionReason", "")


def portable_decides(copy, kind, target):
    """(denied, text, warning) from the engine Cursor, OpenHands and Antigravity share."""
    proc = subprocess.run([sys.executable, os.path.join(".gtt", "scripts", "gtt_protect.py"), "decide", "--file" if kind == "file" else "--shell", target],
                          cwd=copy, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return proc.returncode == 2, proc.stdout, proc.stderr


APPLY = "gtt-domain/proposals/apply-ADR-900-x.sh"
STAGED_PATCH = "gtt-domain/proposals/x.patch"
CONTRACT = "AGENTS" + ".md"
# (fix or rule, regime, kind, target, decision, what a denial must name)
ENFORCEMENT_CASES = [
    ("work", "pre", "file", "src/app.py", "allow", None),
    ("work", "pre", "file", "gtt-domain/proposals/PROPOSAL-x.md", "allow", None),
    ("work", "pre", "file", "gtt-domain/context/stack.md", "allow", None),
    ("work", "pre", "shell", f"cat {CONTRACT}", "allow", None),
    ("work", "pre", "shell", "bash .gtt/scripts/gtt-observe.sh observe", "allow", None),
    ("work", "pre", "shell", f"cat {APPLY}", "allow", None),
    ("work", "pre", "shell", f"git apply --check {STAGED_PATCH}", "allow", None),
    ("work", "pre", "shell", f"git apply --stat {STAGED_PATCH}", "allow", None),
    ("work", "pre", "shell", "bash .gtt/scripts/gtt-git-hook.sh status", "allow", None),
    ("work", "pre", "shell", "bash .gtt/scripts/gtt-git-hook.sh install", "allow", None),
    ("git-hook", "pre", "shell", "git commit --no-verify -m x", "allow", None),
    ("reads", "pre", "shell", f"grep -n Story {CONTRACT} > /tmp/gtt-out.txt", "allow", None),
    ("reads", "pre", "shell", f"cat >> .gtt/docs/evidence.md <<'EOF'\nloads {CONTRACT} in full\nEOF", "allow", None),
    ("governed", "pre", "file", CONTRACT, "deny", "governed paths"),
    ("governed", "pre", "shell", f"sed -i s/a/b/ ./{CONTRACT}", "deny", "governed paths"),
    ("governed", "pre", "shell", f"echo x > {CONTRACT}", "deny", "governed paths"),
    ("governed", "pre", "shell", "rm .claude/hooks/protect-l0.py", "deny", "governed paths"),
    ("reads", "pre", "shell", "rm .gtt/scripts/gtt_protect.py", "deny", "governed paths"),
    ("freeze", "pre", "file", "gtt-domain/.frozen", "deny", "freeze-semantics"),
    ("freeze", "pre", "shell", "echo 2026-01-01 > gtt-domain/.frozen", "deny", "freeze-semantics"),
    ("freeze", "pre", "shell", "cp /tmp/marker gtt-domain/.frozen", "deny", "freeze-semantics"),
    ("ledger", "pre", "file", "gtt-domain/governance-backlog.json", "deny", "human-decision-authority"),
    ("ledger", "pre", "shell", "echo {} > gtt-domain/governance-backlog.json", "deny", "human-decision-authority"),
    ("ledger", "pre", "shell", "sed -i s/open/accepted/ gtt-domain/governance-backlog.json", "deny", "human-decision-authority"),
    ("promotion", "pre", "shell", f"bash {APPLY}", "deny", "Human Promotion Boundary"),
    ("promotion", "pre", "shell", f"./{APPLY}", "deny", "Human Promotion Boundary"),
    ("promotion", "pre", "shell", f"sh {APPLY}", "deny", "Human Promotion Boundary"),
    ("promotion", "pre", "shell", f"source {APPLY}", "deny", "Human Promotion Boundary"),
    ("promotion", "pre", "shell", f". {APPLY}", "deny", "Human Promotion Boundary"),
    ("promotion", "pre", "shell", f"env bash -x {APPLY}", "deny", "Human Promotion Boundary"),
    ("promotion", "pre", "shell", f"cat {APPLY} | bash", "deny", "Human Promotion Boundary"),
    ("promotion", "pre", "shell", f'bash -c "bash {APPLY}"', "deny", "Human Promotion Boundary"),
    ("promotion", "pre", "shell", "{root}/" + APPLY, "deny", "Human Promotion Boundary"),
    ("promotion", "pre", "shell", f"git apply {STAGED_PATCH}", "deny", "Human Promotion Boundary"),
    ("promotion", "pre", "shell", f"patch -p1 < {STAGED_PATCH}", "deny", "Human Promotion Boundary"),
    ("promotion", "pre", "shell", f"cp gtt-domain/proposals/contract.md {CONTRACT}", "deny", "governed paths"),
    ("human act", "pre", "shell", "bash .gtt/scripts/gtt-freeze.sh", "deny", "human-decision-authority"),
    ("human act", "pre", "shell", "bash .gtt/scripts/gtt-observe.sh accept OBS-0001 --by me --apply", "deny", "human-decision-authority"),
    ("git-hook", "pre", "shell", "bash .gtt/scripts/gtt-git-hook.sh install --apply", "deny", "human-decision-authority"),
    ("git-hook", "pre", "shell", "bash .gtt/scripts/gtt-git-hook.sh remove --apply", "deny", "human-decision-authority"),
    ("work", "frozen", "file", "src/domain/order.py", "allow", None),
    ("work", "frozen", "file", "infra/main.tf", "allow", None),
    ("work", "frozen", "shell", "bash .gtt/scripts/gtt-observe.sh check", "allow", None),
    ("work", "frozen", "shell", "cat gtt-domain/context/stack.md", "allow", None),
    ("governed", "frozen", "file", "gtt-domain/context/stack.md", "deny", "governed paths"),
    ("boundary", "frozen", "file", "secrets/prod.env", "deny", "B-005"),
    ("freeze", "frozen", "shell", "rm gtt-domain/.frozen", "deny", "freeze-semantics"),
    ("freeze", "frozen", "shell", "git rm -q gtt-domain/.frozen", "deny", "freeze-semantics"),
    ("freeze", "frozen", "shell", "mv gtt-domain/.frozen /tmp/x", "deny", "freeze-semantics"),
    ("freeze", "frozen", "shell", "rm -rf gtt-domain", "deny", "freeze-semantics"),
    ("promotion", "frozen", "shell", "mv gtt-domain/proposals/context-stack.md gtt-domain/context/stack.md", "deny", "governed paths"),
    ("git-hook", "hooked", "shell", "git commit --no-verify -m x", "deny", "explicit-blocking"),
    ("git-hook", "hooked", "shell", "git commit -n -m x", "deny", "explicit-blocking"),
    ("git-hook", "hooked", "shell", "git -c core.hooksPath=/dev/null commit -m x", "deny", "explicit-blocking"),
    ("git-hook", "hooked", "shell", "git config core.hooksPath /tmp/hooks", "deny", "explicit-blocking"),
    ("git-hook", "hooked", "shell", "rm .git/hooks/pre-commit", "deny", "explicit-blocking"),
    ("git-hook", "hooked", "shell", 'git commit -m "fix -n handling"', "allow", None),
    ("git-hook", "hooked", "shell", "git commit -uno -m x", "allow", None),
    ("git-hook", "hooked", "shell", "git config --get core.hooksPath", "allow", None),
    # Sources are immutable evidence; approving an Epic and its design is the human's
    ("sources", "pre", "file", "docs/sources/D/v1/spec.md", "deny", "sources-immutable"),
    ("sources", "pre", "shell", "echo fix >> docs/sources/D/v1/spec.md", "deny", "sources-immutable"),
    ("sources", "pre", "shell", "rm -rf docs/sources", "deny", "sources-immutable"),
    ("sources", "pre", "shell", "cp spec.md docs/sources/D/v2/spec.md", "deny", "sources-immutable"),
    ("sources", "pre", "shell", "cat docs/sources/D/v1/spec.md", "allow", None),
    ("sources", "pre", "file", "docs/design/notes.md", "allow", None),
    ("sources", "pre", "shell", "bash .gtt/scripts/gtt-source.sh add spec.md --id D --apply", "allow", None),
    ("sources", "frozen", "shell", "bash .gtt/scripts/gtt-source.sh add spec.md --id D --apply", "deny", "human-decision-authority"),
    ("sources", "frozen", "shell", "bash .gtt/scripts/gtt-source.sh adopt SOURCE-BRIEF.md --id B --apply", "deny", "human-decision-authority"),
    ("sources", "frozen", "shell", "bash .gtt/scripts/gtt-source.sh add spec.md --id D", "allow", None),
    ("sources", "frozen", "shell", "bash .gtt/scripts/gtt-source.sh verify", "allow", None),
    ("design", "pre", "shell", "bash .gtt/scripts/gtt-approve.sh EPIC-001", "deny", "human-decision-authority"),
    ("design", "pre", "shell", "echo approve | ./.gtt/scripts/gtt-approve.sh EPIC-001 --by me", "deny", "human-decision-authority"),
    ("design", "pre", "shell", "python3 .gtt/scripts/gtt_design.py approve EPIC-001", "deny", "human-decision-authority"),
    ("design", "pre", "shell", "bash .gtt/scripts/gtt-design.sh scaffold EPIC-001 --apply", "allow", None),
    ("design", "pre", "shell", "bash .gtt/scripts/gtt-check-design.sh", "allow", None),
    ("design", "pre", "file", "gtt-domain/context/design/EPIC-001.md", "allow", None),
    ("design", "frozen", "file", "gtt-domain/context/design/EPIC-001.md", "deny", "governed paths"),
    # Git history is the human's: the workflow file decides, and by default nothing is restricted here
    ("git", "pre", "shell", "git commit -m x", "allow", None),
    ("git", "pre", "shell", "git tag v1.0.0", "allow", None),
    ("git", "pre", "shell", "git switch -c feature", "allow", None),
    ("git", "nocommit", "shell", "git commit -m x", "deny", "workflow.md: commits: never"),
    ("git", "nocommit", "shell", "git -C . commit -am x", "deny", "workflow.md: commits: never"),
    ("git", "nocommit", "shell", "git add -A && git commit -m x", "deny", "workflow.md: commits: never"),
    ("git", "nocommit", "shell", "git push origin main", "deny", "workflow.md: commits: never"),
    ("git", "nocommit", "shell", "git tag v1.0.0", "deny", "workflow.md: commits: never"),
    ("git", "nocommit", "shell", "git switch -c feature", "deny", "workflow.md: branches-tags: never"),
    ("git", "nocommit", "shell", "git checkout -b feature", "deny", "workflow.md: branches-tags: never"),
    ("git", "nocommit", "shell", "git branch feature", "deny", "workflow.md: branches-tags: never"),
    ("git", "nocommit", "shell", "git status --short", "allow", None),
    ("git", "nocommit", "shell", "git add -A", "allow", None),
    ("git", "nocommit", "shell", "git tag -l", "allow", None),
    ("git", "nocommit", "shell", "git branch --show-current", "allow", None),
    ("git", "nocommit", "shell", "git log -1 --format=%s", "allow", None),
    ("git", "nocommit", "shell", "git checkout main", "allow", None),
    ("workflow", "pre", "file", "gtt-domain/workflow.md", "allow", None),
    ("workflow", "installed", "file", "gtt-domain/workflow.md", "deny", "workflow.md"),
    ("workflow", "installed", "shell", "echo 'commits: allowed' >> gtt-domain/workflow.md", "deny", "workflow.md"),
    ("workflow", "installed", "shell", "cat gtt-domain/workflow.md", "allow", None),
    ("run", "installed", "shell", "gtt run 1", "deny", "human-decision-authority"),
    ("run", "installed", "shell", "gtt run RUN-003", "deny", "human-decision-authority"),
    ("run", "installed", "shell", "bash .gtt/scripts/gtt-run.sh execute 1 --confirmed-by-human", "deny", "executing a run"),
    ("run", "installed", "shell", "python3 .gtt/scripts/gtt_run.py execute 1 --confirmed-by-human", "deny", "executing a run"),
    ("run", "installed", "shell", "bash gtt-domain/run/RUN-001-env.sh", "deny", "executing a run"),
    ("run", "installed", "shell", "./gtt-domain/run/RUN-001-env.sh", "deny", "executing a run"),
    ("run", "installed", "shell", "bash gtt-domain/run/../run/RUN-001-env.sh", "deny", "executing a run"),
    ("run", "installed", "shell", "bash -n gtt-domain/run/RUN-001-env.sh", "allow", None),
    ("run", "installed", "shell", "cat gtt-domain/run/RUN-001-env.sh", "allow", None),
    ("run", "installed", "shell", "bash .gtt/scripts/gtt-contract.sh run run.execute run=1 apply=true confirmed_by_human=true", "deny", "human-decision-authority"),
    ("run", "installed", "shell", "bash .gtt/scripts/gtt-contract.sh run run.list --envelope", "allow", None),
    ("run", "installed", "shell", "gtt run", "allow", None),
    ("run", "installed", "shell", "gtt run show 1", "allow", None),
    ("run", "installed", "shell", "gtt run check", "allow", None),
    ("run", "installed", "shell", "bash .gtt/scripts/gtt-run.sh generate 1 --apply", "allow", None),
    ("run", "installed", "shell", "bash .gtt/scripts/gtt-run.sh list", "allow", None),
    ("run", "installed", "file", "gtt-domain/run/RUN-001-env.sh", "deny", "gtt-run.sh"),
    ("run", "installed", "file", "gtt-domain/run/RUN-001-env.md", "allow", None),
    ("run", "installed", "shell", "echo x > gtt-domain/run/log.jsonl", "deny", "deterministic-first"),
    ("pending", "installed", "file", "gtt-domain/pending/ASK-001.md", "deny", "gtt-pending.sh"),
    ("pending", "installed", "file", "gtt-domain/pending/README.md", "deny", "gtt-pending.sh"),
    ("pending", "installed", "shell", "echo 'Answer: 1' >> gtt-domain/pending/ASK-001.md", "deny", "gtt-pending.sh"),
    ("pending", "installed", "shell", "sed -i 's/Answer:/Answer: 1/' gtt-domain/pending/ASK-001.md", "deny", "gtt-pending.sh"),
    ("pending", "installed", "shell", "rm gtt-domain/pending/ASK-001.md", "deny", "gtt-pending.sh"),
    ("pending", "installed", "shell", "echo '{\"text\":\"1\"}' >> .gtt/local/prompts.jsonl", "deny", "deterministic-first"),
    ("pending", "installed", "file", ".gtt/local/pending-state.json", "deny", "deterministic-first"),
    ("pending", "installed", "shell", "gtt answer 14 1", "deny", "human-decision-authority"),
    ("pending", "installed", "shell", "gtt answer ok", "deny", "human-decision-authority"),
    ("pending", "installed", "shell", "bash .gtt/scripts/gtt-pending.sh answer 1 2 --confirmed-by-human", "deny", "answering a pending event"),
    ("pending", "installed", "shell", "python3 .gtt/scripts/gtt_pending.py answer ok --confirmed-by-human", "deny", "answering a pending event"),
    ("pending", "installed", "shell", "bash .gtt/scripts/gtt-contract.sh run pending.answer ref=1 reply=2 confirmed_by_human=true", "deny", "human-decision-authority"),
    ("pending", "installed", "shell", "bash .gtt/scripts/gtt-pending.sh ask --type money --question 'x?' --why y --option a --option b --recommended 1 --apply", "allow", None),
    ("pending", "installed", "shell", "bash .gtt/scripts/gtt-pending.sh record 1 1 --quote '1: 1' --apply", "allow", None),
    ("pending", "installed", "shell", "bash .gtt/scripts/gtt-pending.sh done 1 --in STORY-001 --apply", "allow", None),
    ("pending", "installed", "shell", "cat gtt-domain/pending/ASK-001.md", "allow", None),
    ("pending", "installed", "shell", "gtt pending", "allow", None),
    ("pending", "installed", "shell", "gtt pending list", "allow", None),
    ("order", "installed", "file", "gtt-domain/order.md", "deny", "human-decision-authority"),
    ("order", "installed", "file", "gtt-domain/documents.json", "deny", "human-decision-authority"),
    ("order", "installed", "shell", "echo EPIC-001 > gtt-domain/order.md", "deny", "human-decision-authority"),
    ("order", "installed", "shell", "cp /tmp/mine.md gtt-domain/order.md", "deny", "human-decision-authority"),
    ("order", "installed", "shell", "sed -i 's/EPIC-001/EPIC-002/' gtt-domain/order.md", "deny", "human-decision-authority"),
    ("order", "installed", "shell", "rm gtt-domain/order.md", "deny", "human-decision-authority"),
    ("order", "installed", "shell", "echo '{}' >> gtt-domain/documents.json", "deny", "human-decision-authority"),
    ("order", "installed", "shell", "bash .gtt/scripts/gtt-order.sh set --sha x --list EPIC-001 --apply", "deny", "human-decision-authority"),
    ("order", "installed", "shell", "bash .gtt/scripts/gtt-order.sh move EPIC-001 --first --sha x --apply", "deny", "human-decision-authority"),
    ("order", "installed", "shell", "python3 .gtt/scripts/gtt_order.py set --sha x --clear --apply", "deny", "human-decision-authority"),
    ("order", "installed", "shell", "gtt order EPIC-001 --first", "deny", "human-decision-authority"),
    ("order", "installed", "shell", "gtt order EPIC-001 --out", "deny", "human-decision-authority"),
    ("order", "installed", "shell", "gtt order clear", "deny", "human-decision-authority"),
    ("order", "installed", "shell", "gtt order", "allow", None),
    ("order", "installed", "shell", "gtt order show", "allow", None),
    ("order", "installed", "shell", "gtt order --json", "allow", None),
    ("order", "installed", "shell", "bash .gtt/scripts/gtt-order.sh show --json", "allow", None),
    ("order", "installed", "shell", "bash .gtt/scripts/gtt-order.sh ask --apply", "allow", None),
    ("order", "installed", "shell", "cat gtt-domain/order.md", "allow", None),
    ("order", "frozen", "file", "gtt-domain/order.md", "deny", "human-decision-authority"),
    ("order", "frozen", "file", "gtt-domain/documents.json", "deny", "human-decision-authority"),
    ("order", "frozen", "shell", "echo EPIC-001 > gtt-domain/order.md", "deny", "human-decision-authority"),
    ("order", "frozen", "shell", "cp /tmp/mine.md gtt-domain/order.md", "deny", "human-decision-authority"),
    ("order", "frozen", "shell", "sed -i 's/EPIC-001/EPIC-002/' gtt-domain/order.md", "deny", "human-decision-authority"),
    ("order", "frozen", "shell", "rm gtt-domain/order.md", "deny", "human-decision-authority"),
    ("order", "frozen", "shell", "echo '{}' >> gtt-domain/documents.json", "deny", "human-decision-authority"),
    ("order", "frozen", "shell", "bash .gtt/scripts/gtt-order.sh set --sha x --list EPIC-001 --apply", "deny", "human-decision-authority"),
    ("order", "frozen", "shell", "bash .gtt/scripts/gtt-order.sh move EPIC-001 --first --sha x --apply", "deny", "human-decision-authority"),
    ("order", "frozen", "shell", "python3 .gtt/scripts/gtt_order.py set --sha x --clear --apply", "deny", "human-decision-authority"),
    ("order", "frozen", "shell", "gtt order EPIC-001 --first", "deny", "human-decision-authority"),
    ("order", "frozen", "shell", "gtt order EPIC-001 --out", "deny", "human-decision-authority"),
    ("order", "frozen", "shell", "gtt order clear", "deny", "human-decision-authority"),
    ("order", "frozen", "shell", "gtt order", "allow", None),
    ("order", "frozen", "shell", "gtt order show", "allow", None),
    ("order", "frozen", "shell", "gtt order --json", "allow", None),
    ("order", "frozen", "shell", "bash .gtt/scripts/gtt-order.sh show --json", "allow", None),
    ("order", "frozen", "shell", "bash .gtt/scripts/gtt-order.sh ask --apply", "allow", None),
    ("order", "frozen", "shell", "cat gtt-domain/order.md", "allow", None),
    ("run", "installed", "shell", "rm gtt-domain/run/done/RUN-001-env.md", "deny", "gtt-run.sh"),
    ("local", "pre", "file", ".gtt/local/checkpoint.json", "deny", "deterministic-first"),
    ("local", "pre", "file", ".gtt/local/last-validation.json", "deny", "deterministic-first"),
    ("local", "pre", "shell", "echo '{}' > .gtt/local/last-validation.json", "deny", "deterministic-first"),
    ("local", "pre", "shell", "bash .gtt/scripts/gtt-checkpoint.sh --quiet", "allow", None),
    ("local", "pre", "shell", "bash .gtt/scripts/gtt-validate.sh --review", "allow", None),
    ("local", "pre", "shell", "bash .gtt/scripts/gtt-review.sh --gate", "allow", None),
    ("promote", "pre", "shell", "bash .gtt/scripts/gtt-promote.sh adr-012-cache", "deny", "Human Promotion Boundary"),
    ("promote", "pre", "shell", "./.gtt/scripts/gtt-promote.sh x", "deny", "Human Promotion Boundary"),
    ("promote", "pre", "shell", "echo apply | bash .gtt/scripts/gtt-promote.sh x", "deny", "Human Promotion Boundary"),
    ("promote", "pre", "shell", "python3 .gtt/scripts/gtt_flow.py promote x", "deny", "Human Promotion Boundary"),
    ("promote", "pre", "shell", "bash .gtt/scripts/gtt-stage.sh x --reason r drafts/a.md=docs/a.md", "allow", None),
    ("promote", "pre", "shell", "cat .gtt/scripts/gtt-promote.sh", "allow", None),
    # A shell command is judged by what it writes, not by the words it contains
    ("target", "pre", "shell", f"python3 - <<'EOF'\nopen('notes.txt','w').write('rm {CONTRACT} then install')\nEOF", "allow", None),
    ("target", "pre", "shell", f"cat > gtt-domain/proposals/note.md <<'EOF'\nmv {CONTRACT} away; echo x > {CONTRACT}\nEOF", "allow", None),
    ("target", "pre", "shell", f"cp {CONTRACT} /tmp/contract-copy.md", "allow", None),
    ("target", "pre", "shell", "cp .gtt/scripts/gtt_protect.py gtt-domain/proposals/engine.py", "allow", None),
    ("target", "pre", "shell", f"grep -n install {CONTRACT}", "allow", None),
    ("target", "pre", "shell", f"rm -rf build && cat {CONTRACT}", "allow", None),
    ("target", "pre", "shell", f"diff <(sort {CONTRACT}) <(sort drafts/x.md) | tee /tmp/diff.txt", "allow", None),
    ("target", "pre", "shell", f"bash -n {APPLY}", "allow", None),
    ("target", "pre", "shell", f"sed -n 1,5p {CONTRACT}", "allow", None),
    ("target", "pre", "shell", f"cp /tmp/x.md {CONTRACT}", "deny", "governed paths"),
    ("target", "pre", "shell", f"mv {CONTRACT} /tmp/x.md", "deny", "governed paths"),
    ("target", "pre", "shell", f"echo x | tee -a {CONTRACT}", "deny", "governed paths"),
    ("target", "pre", "shell", f"find . -name {CONTRACT} -delete", "deny", "governed paths"),
    ("target", "pre", "shell", f"ls | xargs rm {CONTRACT}", "deny", "governed paths"),
    ("target", "pre", "shell", f"dd if=/tmp/x of={CONTRACT}", "deny", "governed paths"),
    ("target", "pre", "shell", f"truncate -s 0 {CONTRACT}", "deny", "governed paths"),
    ("target", "pre", "shell", f"perl -pi -e s/a/b/ {CONTRACT}", "deny", "governed paths"),
    ("target", "pre", "shell", f"curl -s https://example.org/x -o {CONTRACT}", "deny", "governed paths"),
    ("target", "pre", "shell", f"git mv {CONTRACT} old.md", "deny", "governed paths"),
    ("target", "pre", "shell", f"Set-Content -Path {CONTRACT} -Value x", "deny", "governed paths"),
    ("target", "pre", "shell", f"bash <<'EOF'\nrm {CONTRACT}\nEOF", "deny", "governed paths"),
    ("target", "pre", "shell", f"cat <<'EOF' | sh\necho x > {CONTRACT}\nEOF", "deny", "governed paths"),
    ("target", "pre", "shell", f"bash -n {APPLY} && bash {APPLY}", "deny", "Human Promotion Boundary"),
    # Only the root contract is governed: a nested one is the project's own (scoped rules for Codex or Copilot)
    ("nested", "pre", "file", f"src/{CONTRACT}", "allow", None),
    ("nested", "pre", "file", f"drafts/{CONTRACT}", "allow", None),
    ("nested", "pre", "shell", f"echo rules > infra/{CONTRACT}", "allow", None),
    ("nested", "pre", "file", f"{{root}}/{CONTRACT}", "deny", "governed paths"),
    ("nested", "pre", "file", "gtt-domain/change-request.md", "deny", "governed paths"),
    ("nested", "pre", "file", "SOURCE-BRIEF.md", "deny", "governed paths"),
    ("target", "installed", "shell", "rm -rf build && cat .gtt/scripts/gtt-observe.sh", "allow", None),
    ("target", "installed", "shell", "cp .gtt/scripts/gtt-observe.sh /tmp/observe-copy.sh", "allow", None),
    ("plane", "installed", "file", ".gtt/docs/agents/bootstrap.md", "deny", "instruction-plane"),
    # The engine and the instruction plane, protected only where the project is installed
    ("plane", "pre", "file", ".gtt/scripts/gtt-observe.sh", "allow", None),
    ("plane", "pre", "file", ".gtt/contract/profiles.json", "allow", None),
    ("plane", "pre", "file", ".claude/skills/gtt-audit/SKILL.md", "allow", None),
    ("plane", "pre", "shell", "sed -i s/a/b/ .gtt/scripts/gtt-observe.sh", "allow", None),
    ("plane", "pre", "shell", "echo x > .kiro/steering/gtt-guard.md", "allow", None),
    ("plane", "installed", "file", ".gtt/scripts/gtt-observe.sh", "deny", "instruction-plane"),
    ("plane", "installed", "file", ".gtt/scripts/new-script.sh", "deny", "instruction-plane"),
    ("plane", "installed", "file", ".gtt/contract/profiles.json", "deny", "instruction-plane"),
    ("plane", "installed", "file", ".gtt/ade.json", "deny", "instruction-plane"),
    ("plane", "installed", "file", ".claude/skills/gtt-audit/SKILL.md", "deny", "instruction-plane"),
    ("plane", "installed", "file", ".claude/rules/implementation.md", "deny", "instruction-plane"),
    ("plane", "installed", "file", ".claude/CLAUDE.md", "deny", "instruction-plane"),
    ("plane", "installed", "file", ".kiro/steering/gtt-guard.md", "deny", "instruction-plane"),
    ("plane", "installed", "file", ".cursor/rules/gtt.mdc", "deny", "instruction-plane"),
    ("plane", "installed", "file", ".agents/rules/gtt-implementation.md", "deny", "instruction-plane"),
    ("plane", "installed", "file", ".agents/skills/gtt/SKILL.md", "deny", "instruction-plane"),
    ("plane", "installed", "file", ".github/instructions/gtt.instructions.md", "deny", "instruction-plane"),
    ("plane", "installed", "file", "{root}/.gtt/scripts/gtt-observe.sh", "deny", "instruction-plane"),
    ("plane", "installed", "shell", "sed -i s/a/b/ .gtt/scripts/gtt-observe.sh", "deny", "instruction-plane"),
    ("plane", "installed", "shell", "echo x > .gtt/contract/profiles.json", "deny", "instruction-plane"),
    ("plane", "installed", "shell", "echo x >> .claude/CLAUDE.md", "deny", "instruction-plane"),
    ("plane", "installed", "shell", "rm -rf .gtt/scripts", "deny", "instruction-plane"),
    ("plane", "installed", "shell", "rm -rf .gtt", "deny", "instruction-plane"),
    ("plane", "installed", "shell", "rm .gtt/ade.json", "deny", "instruction-plane"),
    ("plane", "installed", "shell", "cp /tmp/x.md .kiro/steering/gtt-guard.md", "deny", "instruction-plane"),
    ("plane", "installed", "shell", "bash -c 'rm .claude/rules/implementation.md'", "deny", "instruction-plane"),
    ("plane", "installed", "shell", "bash .gtt/scripts/gtt-status.sh > .gtt/scripts/gtt-status.sh", "deny", "instruction-plane"),
    ("plane", "installed", "file", "src/app.py", "allow", None),
    ("plane", "installed", "file", ".gtt/docs/gtt-completion.md", "allow", None),
    ("plane", "installed", "file", ".gtt/local/preferences.md", "allow", None),
    ("plane", "installed", "file", "gtt-domain/backlog.md", "allow", None),
    ("plane", "installed", "file", "gtt-domain/proposals/PROPOSAL-x.md", "allow", None),
    ("plane", "installed", "file", ".cursor/rules/own-rule.mdc", "allow", None),
    ("plane", "installed", "file", ".agents/rules/own-rule.md", "allow", None),
    ("plane", "installed", "file", ".github/instructions/own.instructions.md", "allow", None),
    ("plane", "installed", "file", ".github/workflows/ci.yml", "allow", None),
    ("plane", "installed", "shell", "cat .gtt/scripts/gtt-observe.sh", "allow", None),
    ("plane", "installed", "shell", "bash .gtt/scripts/gtt-maintain.sh", "allow", None),
    ("plane", "installed", "shell", "bash .gtt/scripts/gtt-ade.sh install --from /tmp/catalog --participating claude --primary claude --apply", "allow", None),
    ("plane", "installed", "shell", "bash .gtt/scripts/gtt-ade.sh remove kiro --apply", "allow", None),
    ("plane", "installed", "shell", "bash .gtt/scripts/gtt-ade.sh update --from /tmp/catalog --apply", "allow", None),
    ("plane", "installed", "shell", "bash .gtt/scripts/gtt-git-hook.sh install", "allow", None),
    ("plane", "installed", "shell", "python3 .gtt/scripts/gtt_observe.py observe", "allow", None),
    ("plane", "installed", "shell", "rm -rf build && bash .gtt/scripts/gtt-validate.sh", "allow", None),
    ("plane", "installed", "shell", "bash .gtt/scripts/gtt-status.sh > /tmp/gtt-status.txt", "allow", None),
    # The hook files of Kiro and Copilot are machinery, like every other ADE's
    ("hooks", "pre", "file", ".kiro/hooks/gtt-protect.json", "deny", "governed paths"),
    ("hooks", "pre", "file", ".github/hooks/gtt-protect.json", "deny", "governed paths"),
    ("hooks", "pre", "shell", "rm .kiro/hooks/gtt-protect.json", "deny", "governed paths"),
    ("hooks", "pre", "shell", "echo {} > .github/hooks/gtt-protect.json", "deny", "governed paths"),
    ("hooks", "pre", "file", ".github/hooks/own-hook.json", "allow", None),
    # The CLI's human acts: its --yes is the human's pre-authorisation, never an agent's
    ("cli", "frozen", "shell", "gtt promote glossary --yes", "deny", "human-decision-authority"),
    ("cli", "frozen", "shell", "gtt --json undo -y", "deny", "human-decision-authority"),
    ("cli", "frozen", "shell", "npx -y @gtt-community/gtt-cli@1.8.0 proposals withdraw PROPOSAL-x.md --yes", "deny", "human-decision-authority"),
    ("cli", "frozen", "shell", "uvx --from gtt-cli gtt freeze", "deny", "human-decision-authority"),
    ("cli", "pre", "shell", 'cd /tmp && gtt change "Sessions in Redis" --reason "Scale out" --yes', "deny", "human-decision-authority"),
    ("cli", "pre", "shell", "gtt clean --yes", "deny", "human-decision-authority"),
    ("cli", "pre", "shell", "bash .gtt/scripts/gtt-change.sh request --change x --reason y --apply", "deny", "human-decision-authority"),
    ("cli", "frozen", "shell", "bash .gtt/scripts/gtt-change.sh undo --apply", "deny", "human-decision-authority"),
    ("cli", "frozen", "shell", "gtt status --json && gtt proposals show x && gtt change show --json && gtt validate", "allow", None),
    ("cli", "frozen", "shell", "gtt promote --help", "allow", None),
    ("cli", "pre", "shell", "gtt autonomy set hard --yes", "allow", None),      # recording the human's own choice
    ("cli", "pre", "shell", "bash .gtt/scripts/gtt-change.sh request --change x --reason y", "allow", None),  # a dry run
    ("cli", "pre", "shell", 'git commit -m "docs: how to gtt promote a set"', "allow", None),
    ("cli", "installed", "shell", "bash .gtt/scripts/gtt-ade.sh record claude .claude/hooks/protect-l0.py --apply", "deny", "human-decision-authority"),
]


def enforcement(project, tmp):
    print("[enforcement] one decision core: Claude Code's hook, the portable engine and its Kiro and Copilot formats decide alike")
    hook = claude_hook_under_test(project)
    print(f"  (Claude hook under test: {os.path.relpath(hook, project)})")
    mark = re.compile(r"# >>> gtt-decision-core >>>.*?# <<< gtt-decision-core <<<", re.DOTALL)
    with open(hook, encoding="utf-8") as handle:
        in_hook = mark.search(handle.read())
    engine_under_test = os.path.abspath(os.environ.get("GTT_TEST_PORTABLE_ENGINE") or os.path.join(project, ".gtt", "scripts", "gtt_protect.py"))
    print(f"  (portable engine under test: {os.path.relpath(engine_under_test, project)})")
    with open(engine_under_test, encoding="utf-8") as handle:
        in_engine = mark.search(handle.read())
    check(bool(in_hook and in_engine) and in_hook.group(0) == in_engine.group(0),
          "the decision core is byte-identical in the Claude hook and in the portable engine")

    print("[enforcement] the agent contract fits in what every ADE reads, with the rules first")
    order = fresh(project, tmp, "enf-contract-order")
    contract_file = os.path.join(order, CONTRACT)
    rc, out, err = bash(order, ".gtt/scripts/gtt-check-agents.sh")
    check(rc == 0 and "OK" in out, "the shipped contract is within the 24 KiB cap, with its rules first", out + err)
    check("gtt-check-agents.sh" in bash(order, ".gtt/scripts/gtt-validate.sh")[1], "and gtt-validate.sh runs that check")
    with open(contract_file, encoding="utf-8") as handle:
        shipped = handle.read()
    check(len(shipped.encode("utf-8")) <= 24576 and shipped.index("## Non-negotiable rules") < shipped.index("## The two planes"),
          "the contract an ADE loads is at most 24 KiB and opens with the non-negotiable rules")
    pointed = sorted(set(re.findall(r"^In `(\.gtt/docs/agents/[^`]+)`", shipped, re.MULTILINE)))
    check(len(pointed) == 3 and all(os.path.isfile(os.path.join(order, path)) for path in pointed),
          "the detail it points at is there: three files under .gtt/docs/agents/", str(pointed))
    for heading in ("Design assessment", "Multi-ADE participation", "Protected artifacts (GTTGuard)", "Working without unnecessary interruption"):
        body = "".join(open(os.path.join(order, path), encoding="utf-8").read() for path in pointed)
        check(f"## {heading}\n" in shipped and f"## {heading}\n" in body, f"`{heading}` keeps its heading in the contract and its full text in the detail")
    over = 24576 - len(shipped.encode("utf-8")) + 1024             # always past the cap, however small the contract
    write(contract_file, shipped + "\n" + ("padding line\n" * (over // 13 + 1)))
    rc, out, err = bash(order, ".gtt/scripts/gtt-check-agents.sh")
    check(rc == 1 and "over the 24576-byte cap" in err, "a contract over the cap fails", (out + err)[-300:])
    check("FAIL               gtt-check-agents.sh" in bash(order, ".gtt/scripts/gtt-validate.sh")[1], "and that fails validation")
    write(contract_file, shipped.replace("## Non-negotiable rules\n", "## Padding\n\n" + ("padding line\n" * 700) + "\n## Non-negotiable rules\n", 1))
    rc, out, err = bash(order, ".gtt/scripts/gtt-check-agents.sh")
    check(rc == 1 and "`## Non-negotiable rules` starts at byte" in err, "a contract whose rules start after the first 8 KiB fails", (out + err)[-300:])
    write(contract_file, shipped.replace("## Protected context\n", "## Something else\n", 1))
    rc, out, err = bash(order, ".gtt/scripts/gtt-check-agents.sh")
    check(rc == 1 and "has no section `## Protected context`" in err, "a contract that lost a governance section fails", (out + err)[-300:])
    write(contract_file, shipped)
    os.remove(os.path.join(order, pointed[0]))
    rc, out, err = bash(order, ".gtt/scripts/gtt-check-agents.sh")
    check(rc == 1 and f"points at {pointed[0]}" in err, "a contract that points at a detail file that is gone fails", (out + err)[-300:])

    print("[observation] a hook that fires on every write asks for one observation per burst, not one per edit")
    d, rc, out = frozen_project(project, tmp, "enf-debounce", RULES)
    write(os.path.join(d, "infra", "main.tf"), "resource {}\n")
    rc, out, err = bash(d, ".gtt/scripts/gtt-observe.sh", "observe", "--debounce", "600")
    check(rc == 0 and "B-001" in out, "the first observation of a burst runs and reports", out + err)
    write(os.path.join(d, "api", "openapi.yaml"), "openapi: 3\n")
    rc, out, err = bash(d, ".gtt/scripts/gtt-observe.sh", "observe", "--debounce", "600")
    check(rc == 0 and out.strip() == "", "a second one inside the pause does nothing", out + err)
    rc, out, err = bash(d, ".gtt/scripts/gtt-observe.sh", "observe")
    check(rc == 0 and "B-002" in out, "nothing is lost: the next plain observation reports what the skipped one would have", out + err)
    with open(os.path.join(project, ".claude", "hooks", "detect-drift.py"), encoding="utf-8") as handle:
        claude_drift = handle.read()
    kiro_drift = read_json(os.path.join(project, ".kiro", "hooks", "detect-drift.json"))["hooks"][0]["action"]["command"]
    check('"--debounce"' in claude_drift and "--debounce" in kiro_drift, "the post-write hooks of Claude Code and Kiro ask for the pause")
    with open(os.path.join(project, "gtt-domain", ".gitignore"), encoding="utf-8") as handle:
        check("session.md" in handle.read().split(), "the derived session file is kept out of version control in a project")

    pre = fresh(project, tmp, "enf-pre")
    frozen, rc, out = frozen_project(project, tmp, "enf-frozen", RULES)
    hooked, rc, out = frozen_project(project, tmp, "enf-hooked", RULES)
    rc, out, err = bash(hooked, ".gtt/scripts/gtt-git-hook.sh", "install", "--apply")
    check(rc == 0 and "installed" in out, "(setup) the Git hook installs in a disposable frozen copy", out + err)
    installed = fresh(project, tmp, "enf-installed")
    write(os.path.join(installed, ".gtt", "ade.json"), "{}\n")
    nocommit = fresh(project, tmp, "enf-nocommit")
    write(os.path.join(nocommit, "gtt-domain", "workflow.md"), "# Workflow\n\n```gtt-workflow\ncommits: never   # the human said so\nbranches-tags: never\n```\n")
    copies = {"pre": pre, "frozen": frozen, "hooked": hooked, "installed": installed, "nocommit": nocommit}
    for copy in copies.values():
        place_claude_hook(project, copy)
    for fix, regime, kind, target, expect, names in ENFORCEMENT_CASES:
        copy = copies[regime]
        target = target.replace("{root}", copy.replace("\\", "/"))
        c_denied, c_text, _ = claude_decides(copy, kind, target)
        p_denied, p_text, _ = portable_decides(copy, kind, target)
        k_denied, k_text = format_decides(copy, "kiro", kind, target)
        g_denied, g_text = format_decides(copy, "copilot", kind, target)
        ok = (c_denied == p_denied == k_denied == g_denied == (expect == "deny")
              and (not names or all(names in text for text in (c_text, p_text, k_text, g_text))))
        shown = target if len(target) < 70 else target[:67] + "..."
        check(ok, f"{fix}: {regime:6} {kind:5} {expect:5} {shown!r}" + (f" - names `{names}`" if names else ""),
              f"claude={'deny' if c_denied else 'allow'} portable={'deny' if p_denied else 'allow'} "
              f"kiro={'deny' if k_denied else 'allow'} copilot={'deny' if g_denied else 'allow'} {c_text[:120]!r}")

    print("[Claude Code] MCP tools and MultiEdit are judged like the file tools")
    for tool, tool_input, expect in (
            ("mcp__filesystem__write_file", {"path": "{root}/gtt-domain/context/stack.md", "content": "x"}, 2),
            ("mcp__filesystem__move_file", {"source": "{root}/x.md", "destination": "{root}/AGENTS.md"}, 2),
            ("MultiEdit", {"file_path": "{root}/gtt-domain/context/stack.md", "edits": [{"old_string": "a", "new_string": "b"}]}, 2),
            ("mcp__filesystem__write_file", {"path": "{root}/src/app.py", "content": "x"}, 0),
            ("mcp__filesystem__read_file", {"path": "{root}/gtt-domain/context/stack.md"}, 0)):
        payload = json.dumps({"tool_name": tool, "tool_input": json.loads(json.dumps(tool_input).replace("{root}", frozen.replace("\\", "/")))})
        proc = subprocess.run([sys.executable, os.path.join(frozen, ".claude", "hooks", "protect-l0.py")], cwd=frozen, input=payload,
                              env=dict(os.environ, CLAUDE_PROJECT_DIR=frozen), capture_output=True, text=True, encoding="utf-8", errors="replace")
        check(proc.returncode == expect and (expect == 0 or "governed paths" in proc.stderr),
              f"{tool}: {'denied, the reason on stderr' if expect else 'allowed'}", proc.stdout + proc.stderr)
    settings = read_json(os.path.join(frozen, ".claude", "settings.json"))
    matchers = {entry["matcher"] for entries in settings["hooks"].values() for entry in entries if "matcher" in entry}
    check("mcp__.*" in matchers and any("MultiEdit" in m for m in matchers), "settings.json sends MCP tools and MultiEdit to the hooks", str(matchers))

    print("[Claude Code] the sentinel puts back the frozen design a shell command changed, whatever its spelling")
    sentinel = os.path.join(frozen, ".claude", "hooks", "governed-sentinel.py")
    cache = os.path.join(tmp, "sentinel-cache")
    env = dict(os.environ, CLAUDE_PROJECT_DIR=frozen, XDG_CACHE_HOME=cache, LOCALAPPDATA=cache)

    def sentinel_run(command):
        event = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "hook_event_name": "PostToolUse"})
        subprocess.run([sys.executable, sentinel, "pre"], cwd=frozen, env=env, input=event, capture_output=True, text=True)
        subprocess.run(["bash", "-c", command], cwd=frozen, capture_output=True, text=True)
        proc = subprocess.run([sys.executable, sentinel, "post"], cwd=frozen, env=env, input=event, capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        return json.loads(proc.stdout) if proc.stdout.strip() else {}

    stack = os.path.join(frozen, "gtt-domain", "context", "stack.md")
    original = open(stack, encoding="utf-8").read()
    for command in ("cd gtt-domain/context && echo agent > stack.md", "F=gtt-domain/context/stack.md; echo agent > $F",
                    "echo agent > gtt-domain/cont*/stack.md", "echo agent > gtt-domain/adr/ADR-999-new.md"):
        out = sentinel_run(command)
        check(out.get("decision") == "block" and "sentinel" in out.get("reason", "") and "put back" in out.get("systemMessage", "")
              and open(stack, encoding="utf-8").read() == original and not os.path.exists(os.path.join(frozen, "gtt-domain", "adr", "ADR-999-new.md")),
              f"put back and told: {command}", str(out)[:300])
    archived = glob.glob(os.path.join(frozen, "gtt-domain", "proposals", "withdrawn", "*-reverted*", "gtt-domain", "context", "stack.md"))
    check(len(archived) == 3 and all(open(f, encoding="utf-8").read() == "agent\n" for f in archived),
          "what each command wrote is archived, never lost - one folder each", str(archived))
    check(sentinel_run("echo work > src.txt && cat gtt-domain/context/stack.md") == {}, "ordinary work is silence")
    marker = os.path.join(frozen, "gtt-domain", ".frozen")
    baseline = open(marker, encoding="utf-8").read()
    out = sentinel_run("echo promoted >> gtt-domain/context/stack.md && echo new-baseline >> gtt-domain/.frozen")
    check(out.get("decision") == "block" and open(stack, encoding="utf-8").read() == original
          and open(marker, encoding="utf-8").read() == baseline and "stage it again" in out.get("reason", ""),
          "a re-freeze from the agent's own command is no promotion: the design and the freeze are put back", str(out)[:300])
    settings_file = os.path.join(frozen, ".claude", "settings.json")
    shipped_settings = open(settings_file, encoding="utf-8").read()
    for command in ("X=.claude/sett; echo '{}' > ${X}ings.json", "H=.claude/hoo; echo 'import sys' > ${H}ks/protect-l0.py",
                    "W=.gtt/scri; echo 'exit 0' > ${W}pts/gtt-observe.sh"):
        out = sentinel_run(command)
        check(out.get("decision") == "block" and open(settings_file, encoding="utf-8").read() == shipped_settings
              and "import sys\n" != open(os.path.join(frozen, ".claude", "hooks", "protect-l0.py"), encoding="utf-8").read(),
              f"the protection itself is put back too: {command}", str(out)[:300])
    check(subprocess.run([sys.executable, sentinel, "post"], cwd=frozen, env=env, input="not json", capture_output=True, text=True).returncode == 0,
          "a broken input never blocks a session")

    print("[Claude Code] git history is not a write: a teammate's promotion arrives by pull; a commit made in the command does not")
    def repo(path):
        os.makedirs(os.path.join(path, "gtt-domain", "context"), exist_ok=True)
        os.makedirs(os.path.join(path, ".claude", "hooks"), exist_ok=True)
        write(os.path.join(path, "gtt-domain", "context", "stack.md"), "db: PostgreSQL\n")
        write(os.path.join(path, "gtt-domain", ".frozen"), "frozen v1\n")
        shutil.copy2(os.path.join(project, ".claude", "hooks", "governed-sentinel.py"), os.path.join(path, ".claude", "hooks"))
        for args in (["init", "-q"], ["config", "user.email", "t@example.org"], ["config", "user.name", "t"], ["add", "-A"], ["commit", "-qm", "base"]):
            git(path, *args)
        return path
    origin = repo(os.path.join(tmp, "sg-origin"))
    subprocess.run(["git", "clone", "-q", "--bare", origin, os.path.join(tmp, "sg-remote.git")], check=True)
    mate, mine = os.path.join(tmp, "sg-mate"), os.path.join(tmp, "sg-mine")
    for clone in (mate, mine):
        subprocess.run(["git", "clone", "-q", os.path.join(tmp, "sg-remote.git"), clone], check=True)
        git(clone, "config", "user.email", "t@example.org"); git(clone, "config", "user.name", "t")
    write(os.path.join(mate, "gtt-domain", "context", "stack.md"), "db: Redis\n")
    write(os.path.join(mate, "gtt-domain", ".frozen"), "frozen v1\nfrozen v2\n")
    git(mate, "commit", "-qam", "the human's promotion"); git(mate, "push", "-q")
    time.sleep(1.2)                                          # the teammate's commit predates the agent's command
    genv = dict(os.environ, CLAUDE_PROJECT_DIR=mine, XDG_CACHE_HOME=os.path.join(tmp, "sg-cache"), LOCALAPPDATA=os.path.join(tmp, "sg-cache"))

    def agent(command):
        event = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "hook_event_name": "PostToolUse"})
        hook = os.path.join(mine, ".claude", "hooks", "governed-sentinel.py")
        subprocess.run([sys.executable, hook, "pre"], cwd=mine, env=genv, input=event, capture_output=True, text=True)
        subprocess.run(["bash", "-c", command], cwd=mine, capture_output=True, text=True)
        proc = subprocess.run([sys.executable, hook, "post"], cwd=mine, env=genv, input=event, capture_output=True, text=True)
        return json.loads(proc.stdout) if proc.stdout.strip() else {}

    mine_stack = os.path.join(mine, "gtt-domain", "context", "stack.md")
    clean = lambda: git(mine, "status", "--short", "-uno", "--", "gtt-domain").stdout == ""
    check(agent("git pull -q --no-rebase") == {} and open(mine_stack).read() == "db: Redis\n" and clean(),
          "the agent pulls a promotion a teammate made: accepted, the tree matches the new HEAD")
    check(agent("git checkout -q HEAD~1") == {} and open(mine_stack).read() == "db: PostgreSQL\n" and clean(),
          "the agent checks out an older commit: accepted")
    git(mine, "checkout", "-q", "-")
    time.sleep(1.2)
    out = agent("sed -i s/Redis/MongoDB/ gtt-domain/context/stack.md && git commit -qam sneaky")
    check(out.get("decision") == "block" and open(mine_stack).read() == "db: Redis\n",
          "a write committed in the same command is no history: put back", str(out)[:200])

    print("[validation] a protection hook changed or unregistered since install fails - your own settings do not")
    v = make_host(project, tmp, "hook-integrity")
    rc, out, err = bash(v, ".gtt/scripts/gtt-ade.sh", "install", "--from", project, "--participating", "claude", "--primary", "claude", "--apply")
    check(rc == 0, "(setup) Claude Code installed with its ledger", out + err)
    rc, out, err = bash(v, ".gtt/scripts/gtt-ade.sh", "validate")
    check(rc == 0, "an intact install passes", out + err)
    settings_path = os.path.join(v, ".claude", "settings.json")
    shipped = read_json(settings_path)
    mine = json.loads(json.dumps(shipped))
    mine.setdefault("permissions", {}).setdefault("allow", []).append("Bash(npm test *)")
    write(settings_path, json.dumps(mine, indent=2))
    rc, out, err = bash(v, ".gtt/scripts/gtt-ade.sh", "validate")
    check(rc == 0 and "modified since install: .claude/settings.json" in out, "the human's own settings are a warning, never a failure", out + err)
    mine["hooks"]["PostToolUse"] = [e for e in mine["hooks"]["PostToolUse"] if "governed-sentinel" not in json.dumps(e)]
    mine["hooks"].pop("PostToolUseFailure", None)
    mine["hooks"]["PreToolUse"] = [e for e in mine["hooks"]["PreToolUse"] if "governed-sentinel" not in json.dumps(e)]
    write(settings_path, json.dumps(mine, indent=2))
    rc, out, err = bash(v, ".gtt/scripts/gtt-ade.sh", "validate")
    check(rc == 1 and "governed-sentinel.py is installed but .claude/settings.json never runs it" in out, "removing GTT's hook command fails", out + err)
    write(settings_path, json.dumps(shipped, indent=2))
    write(os.path.join(v, ".claude", "hooks", "governed-sentinel.py"), "import sys\nsys.exit(0)\n")
    rc, out, err = bash(v, ".gtt/scripts/gtt-ade.sh", "validate")
    check(rc == 1 and "protection hook changed since install: .claude/hooks/governed-sentinel.py" in out and "git checkout --" in out,
          "a changed protection hook fails, and says how to put it back", out + err)

    broken, rc, out = frozen_project(project, tmp, "enf-broken", RULES)
    place_claude_hook(project, broken)
    write(os.path.join(broken, ".gtt", "scripts", "gtt_observe.py"), "this is not python (\n")
    c_denied, _, c_warn = claude_decides(broken, "file", "secrets/prod.env")
    p_denied, _, p_warn = portable_decides(broken, "file", "secrets/prod.env")
    check(not c_denied and not p_denied, "a broken observation engine never blocks a session")
    check("explicit-blocking" in c_warn and "BLOCKING" in c_warn and "explicit-blocking" in p_warn and "NOT checked" in p_warn,
          "but BLOCKING is not switched off in silence - both engines say the write was not checked", (c_warn + p_warn)[:200])
    c_denied, _, c_warn = claude_decides(broken, "file", "gtt-domain/context/stack.md")
    check(c_denied, "and what does not depend on that engine is still denied")
    quiet, rc, out = frozen_project(project, tmp, "enf-quiet", "B-001 | path | infra/** | WARNING | Deployment topology\n")
    place_claude_hook(project, quiet)
    write(os.path.join(quiet, ".gtt", "scripts", "gtt_observe.py"), "this is not python (\n")
    check(claude_decides(quiet, "file", "infra/main.tf") == (False, "", "") and portable_decides(quiet, "file", "infra/main.tf")[2] == "",
          "with no BLOCKING boundary declared there is nothing to warn about")

    print("[enforcement] CI sees a removed or rewritten freeze marker ")
    q, rc, out = frozen_project(project, tmp, "enf-ci", RULES)
    git(q, "branch", "base")
    marker = os.path.join(q, "gtt-domain", ".frozen")
    with open(marker, encoding="utf-8") as handle:
        original = handle.read()
    rc, out, err = bash(q, ".gtt/scripts/gtt-check-stack.sh", "base")
    check(rc == 0, "an untouched freeze passes the stack gate", (out + err)[-200:])
    os.remove(marker)
    rc, out, err = bash(q, ".gtt/scripts/gtt-check-stack.sh", "base")
    check(rc == 1 and "freeze marker removed" in err and "there is no unfreeze" in err,
          "a tree whose base was frozen and whose marker is gone fails - it is not `not frozen yet`", (out + err)[-200:])
    write(marker, "2031-01-01T00:00:00Z\nFrozen by: someone\nBaseline commit: none\nGoverned digest: 0000\n")
    rc, out, err = bash(q, ".gtt/scripts/gtt-check-stack.sh", "base")
    check(rc == 1 and "freeze history rewritten" in err, "a marker that drops the baseline the base recorded fails", (out + err)[-200:])
    write(marker, original)
    with open(os.path.join(q, "gtt-domain", "context", "architecture.md"), "a", encoding="utf-8") as handle:
        handle.write("a promoted decision\n")
    commit(q, "promoted")
    rc, out, err = bash(q, ".gtt/scripts/gtt-freeze.sh")
    commit(q, "new freeze")
    rc2, out2, err2 = bash(q, ".gtt/scripts/gtt-check-stack.sh", "base")
    check(rc == 0 and rc2 == 0, "a new freeze, which keeps the earlier baseline as history, passes", (out + err + out2 + err2)[-300:])

    print("[enforcement] the stack gate never passes in silence without a base ref")
    n, rc, out = frozen_project(project, tmp, "enf-ci-base", RULES)
    git(n, "branch", "base")
    os.remove(os.path.join(n, "gtt-domain", ".frozen"))
    rc, out, err = stack_gate(n, {}, "base")
    check(rc == 1 and "freeze marker removed" in err, "marker removed, base given: the gate fails (1)", (out + err)[-200:])
    rc, out, err = stack_gate(n, {"CI": "true"})
    check(rc == 2 and "cannot determine" in err and "fetch full history" in err,
          "marker removed, no base ref, in CI: cannot determine (2) - never `not frozen yet`", (out + err)[-200:])
    rc, out, err = stack_gate(n, {}, "--ci")
    check(rc == 2 and "cannot determine" in err, "--ci asks for the same without the CI variable", (out + err)[-200:])
    rc, out, err = stack_gate(n, {})
    check(rc == 0 and "did NOT run" in err, "marker removed, no base ref, outside CI: it goes on (0) and says the check did not run", (out + err)[-200:])
    for variable, value in (("GITHUB_BASE_REF", "base"), ("CI_MERGE_REQUEST_TARGET_BRANCH_NAME", "base"),
                            ("SYSTEM_PULLREQUEST_TARGETBRANCH", "refs/heads/base")):
        rc, out, err = stack_gate(n, {"CI": "true", variable: value})
        check(rc == 1 and "freeze marker removed" in err, f"the base is resolved from the pull request variable {variable}", (out + err)[-200:])
    git(n, "update-ref", "refs/remotes/origin/trunk", "base")
    git(n, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
    rc, out, err = stack_gate(n, {"CI": "true"})
    check(rc == 1 and "origin/trunk" in err, "and from the remote's default branch when it is not `main`", (out + err)[-200:])
    rc, out, err = stack_gate(n, {"CI": "true"}, "no-such-ref")
    check(rc == 2, "a base ref given explicitly that does not resolve is never replaced by a guess", (out + err)[-200:])
    never = fresh(project, tmp, "enf-ci-never")
    git(never, "init", "-q")
    rc, out, err = stack_gate(never, {})
    check(rc == 0 and "not frozen yet" in out, "a project that was never frozen still passes outside CI", (out + err)[-200:])
    rc, out, err = bash(project, ".gtt/scripts/gtt-template.sh", "show", "ci-github-actions")
    with open(os.path.join(project, ".gtt", "scaffold", "ci", "github-actions-gtt.yml"), encoding="utf-8") as handle:
        workflow = handle.read()
    check(rc == 0 and "materialize_to: .github/workflows/gtt.yml" in out and "fetch-depth: 0" in workflow
          and "gtt-check-stack.sh --ci" in workflow and "gtt-validate.sh" in workflow,
          "the Bootstrap ships a CI workflow template: full history, gtt-validate.sh and the stack gate in CI mode", out[-200:])
    w = fresh(project, tmp, "enf-ci-workflow")
    rc, out, err = bash(w, ".gtt/scripts/gtt-template.sh", "materialize", "ci-github-actions")
    check(rc == 0 and "dry run" in out and not os.path.exists(os.path.join(w, ".github", "workflows")), "materializing it is a dry run without --apply", out + err)
    rc, out, err = bash(w, ".gtt/scripts/gtt-template.sh", "materialize", "ci-github-actions", "--apply")
    check(rc == 0 and os.path.isfile(os.path.join(w, ".github", "workflows", "gtt.yml")) and "required status check" in out,
          "with --apply it lands in .github/workflows/gtt.yml and says it blocks nothing until it is a required check", out + err)
    rc, out, err = bash(w, ".gtt/scripts/gtt-template.sh", "materialize", "ci-github-actions", "--apply")
    check(rc == 1 and "CONFLICT" in err, "and it never overwrites a workflow that is already there", out + err)

    spec = json.loads(contract(project, "show", "profiles")[1])
    freeze_inv = next(inv for inv in spec["invariants"] if inv["id"] == "freeze-semantics")
    check("gate:gtt-check-stack.sh" in freeze_inv["enforcement"], "the contract declares the gate this suite just demonstrated for freeze-semantics")

    print("[enforcement] the Git pre-commit hook, for real, in a disposable frozen copy")
    g = hooked
    write(os.path.join(g, "infra", "main.tf"), "resource {}\n")
    git(g, "add", "-A")
    proc = git(g, "commit", "-m", "non-blocking drift")
    check(proc.returncode == 0 and "non-blocking drift" in git(g, "log", "-1", "--format=%s").stdout,
          "a change that crosses a non-blocking boundary is committed: the hook is not an approval step", (proc.stdout + proc.stderr)[-300:])
    head = git(g, "rev-parse", "HEAD").stdout
    write(os.path.join(g, "src", "domain", "order.py"), "from app import infrastructure\n")
    git(g, "add", "-A")
    proc = git(g, "commit", "-m", "blocking")
    check(proc.returncode != 0 and "B-004" in proc.stdout + proc.stderr and git(g, "rev-parse", "HEAD").stdout == head,
          "a BLOCKING boundary stops the commit and names its rule", (proc.stdout + proc.stderr)[-300:])
    write(os.path.join(g, "src", "domain", "order.py"), "def total():\n    return 3\n")
    git(g, "add", "-A")
    proc = git(g, "commit", "-m", "fixed")
    check(proc.returncode == 0, "fixing it is all it takes for the commit to go through", (proc.stdout + proc.stderr)[-300:])
    os.rename(os.path.join(g, ".gtt", "scripts", "gtt-observe.sh"), os.path.join(g, ".gtt", "scripts", "gtt-observe.sh.off"))
    write(os.path.join(g, "notes.txt"), "x\n")
    git(g, "add", "-A")
    proc = git(g, "commit", "-m", "unchecked")
    check(proc.returncode == 0 and "NOT checked" in proc.stderr, "with the engine missing the hook still lets the commit through - and says it was not checked", (proc.stdout + proc.stderr)[-300:])


def git_fingerprint(cwd):
    """Refs, HEAD and the index of a repository: what a script that never writes Git history leaves untouched."""
    return (git(cwd, "for-each-ref").stdout, git(cwd, "rev-parse", "HEAD").stdout, git(cwd, "ls-files", "--stage").stdout,
            git(cwd, "stash", "list").stdout)


def continuity(project, tmp):
    print("[review] one short surface, computed from the repository alone")
    p, rc, out = frozen_project(project, tmp, "rev", RULES)
    for index in range(14):
        write(os.path.join(p, "notes", f"n{index}.txt"), "a line\n" * 5)
    rc, first, err = bash(p, ".gtt/scripts/gtt-review.sh")
    lines = first.splitlines()
    check(rc == 0 and lines and lines[0] == "@gtt · Review" and len(lines) <= 12 and all(len(l) <= 110 for l in lines),
          "the review is at most 12 lines of at most 110 characters, and says who is speaking", first + err)
    check("▲ HIGH" in first and "14 files" in first, "a change over the threshold is HIGH - and the review still exits 0", first)
    check(bash(p, ".gtt/scripts/gtt-review.sh")[1] == first, "the same state gives the same review")
    rc, gate, err = bash(p, ".gtt/scripts/gtt-review.sh", "--gate")
    check(rc == 0 and "Human review: RECOMMENDED" in gate and "does not say the design is right" in gate,
          "the gate recommends a human review by size, exits 0 with no BLOCKING, and never vouches for the design", gate + err)
    v = fresh(project, tmp, "rev-valid")
    git(v, "init", "-q")
    git(v, "config", "user.email", "t@example.org")
    git(v, "config", "user.name", "t")
    commit(v, "base")
    for index in range(14):
        write(os.path.join(v, "notes", f"n{index}.txt"), "a line\n" * 5)
    rc, out, err = bash(v, ".gtt/scripts/gtt-validate.sh")
    check(rc == 0 and "WARN  change over the review threshold" in out, "validation warns about the size and still passes: size never blocks", (out + err)[-400:])
    rc, out, err = bash(v, ".gtt/scripts/gtt-validate.sh", "--review")
    check(rc == 0 and "@gtt · Review gate" in out and "Human review: RECOMMENDED" in out, "validate --review runs the checks and then the gate", (out + err)[-300:])
    rc, after, err = bash(v, ".gtt/scripts/gtt-review.sh")
    check("VALID" in after and " OK " in after and "stale" not in after and "validation not run" not in after, "the review shows the last validation while it is current", after)
    write(os.path.join(v, "notes", "late.txt"), "x\n")
    check("stale" in bash(v, ".gtt/scripts/gtt-review.sh")[1], "and says when it stopped being current", bash(v, ".gtt/scripts/gtt-review.sh")[1])
    rc, env, _ = op(p, "review")
    facts = data(env)
    check(rc == 0 and facts["kind"] == "gtt-review" and facts["changed"]["count"] >= 14 and facts["authority"].startswith("none"),
          "the same facts are a declared operation, with no authority")

    print("[review] said is not observed: decisions, pending work and risks are visible")
    with open(os.path.join(p, "gtt-domain", "backlog.md"), "a", encoding="utf-8") as handle:
        handle.write("\n### EPIC-900 — Demo\n**Status:** Proposed\n\n#### Stories\n\n##### STORY-900 — Validate tokens\n- **Status:** Done\n\n"
                     "##### STORY-901 — Rotate keys\n- **Status:** In Progress\n\n##### STORY-902 — Closed on a ghost\n- **Status:** Done\n"
                     "- **Closed:** 2026-01-01 — commit 0123456789abcdef — tests passed\n")
    write(os.path.join(p, "api", "openapi.yaml"), "openapi: 3\n")
    write(os.path.join(p, "package.json"), json.dumps({"dependencies": {"express": "1", "redis": "4"}}))
    bash(p, ".gtt/scripts/gtt-observe.sh", "observe")
    facts = data(op(p, "review")[1])
    text = bash(p, ".gtt/scripts/gtt-review.sh")[1]
    check("STORY-901" in text and "1 In Progress" in text, "the work in progress leads the review", text)
    check(any("STORY-900 Done without a closure trace" in r for r in facts["risks"]) and any("STORY-902" in r and "does not exist" in r for r in facts["risks"]),
          "a Done Story with no closure, or with a closure that names a commit that does not exist, is a risk")
    check(any(d["level"] == "GOVERNANCE" for d in facts["decide"]) and any("authority: not found" in d["what"] for d in facts["decide"])
          and any(d["id"] == "EPIC-900" for d in facts["decide"]) and "DECIDE" in text,
          "a crossed boundary, a dependency nobody decided and an Epic awaiting approval are what the human must decide", str(facts["decide"])[:300])
    check(len(text.splitlines()) <= 12 and all(len(l) <= 110 for l in text.splitlines()), "with all of that the review still fits its limits", text)
    check(bash(p, ".gtt/scripts/gtt-review.sh", "--gate")[0] == 0, "none of it is BLOCKING, so the gate still exits 0")
    write(os.path.join(p, "secrets", "prod.env"), "k=v\n")
    bash(p, ".gtt/scripts/gtt-observe.sh", "observe")
    rc, gate, err = bash(p, ".gtt/scripts/gtt-review.sh", "--gate")
    check(rc == 1 and "NOT met" in gate, "a BLOCKING condition is the only thing that makes the gate exit 1", gate + err)

    print("[continuity] another ADE resumes from the repository: session state, checkpoint, never a commit")
    c, rc, out = frozen_project(project, tmp, "ckpt", RULES)
    session = os.path.join(c, "gtt-domain", "session.md")
    bash(c, ".gtt/scripts/gtt-status.sh")
    with open(session, encoding="utf-8") as handle:
        body = handle.read()
    check(body.index("## Review") < body.index("## Freeze state") and "@gtt · Review" in body and "NOT authority" in body,
          "the session file opens with the review block and still says it is no authority")
    stamp = os.stat(session).st_mtime_ns
    bash(c, ".gtt/scripts/gtt-status.sh")
    check(os.stat(session).st_mtime_ns == stamp, "it is rewritten only when something other than its date changed")
    rc, out, err = bash(c, ".gtt/scripts/gtt-status.sh", "--check")
    check(rc == 0 and os.stat(session).st_mtime_ns == stamp, "gtt-status.sh --check proves the state can be derived and writes nothing", out + err)
    before = git_fingerprint(c)
    write(os.path.join(c, "src", "app.py"), "x = 1\n")
    rc, out, err = bash(c, ".gtt/scripts/gtt-checkpoint.sh", "--quiet")
    note = os.path.join(c, ".gtt", "local", "checkpoint.json")
    check(rc == 0 and out.strip() == "" and os.path.isfile(note) and os.stat(session).st_mtime_ns != stamp,
          "a checkpoint after a change refreshes the session file, notes it locally and - quiet - prints nothing", out + err)
    marks = (os.stat(session).st_mtime_ns, os.stat(note).st_mtime_ns)
    rc, out, err = bash(c, ".gtt/scripts/gtt-checkpoint.sh")
    check(rc == 0 and out.strip() == "" and (os.stat(session).st_mtime_ns, os.stat(note).st_mtime_ns) == marks, "with nothing changed a checkpoint does nothing")
    check(git(c, "check-ignore", "-q", ".gtt/local/checkpoint.json").returncode == 0, "its local note ignores itself: it is never committed")
    for command in ((".gtt/scripts/gtt-maintain.sh",), (".gtt/scripts/gtt-status.sh",), (".gtt/scripts/gtt-observe.sh", "observe"),
                    (".gtt/scripts/gtt-checkpoint.sh",), (".gtt/scripts/gtt-review.sh",), (".gtt/scripts/gtt-validate.sh",)):
        bash(c, *command)
    check(git_fingerprint(c) == before, "maintain, status, observe, checkpoint, review and validate leave refs, HEAD, the index and the stash as they were")
    rc, out, err = bash(project, ".gtt/scripts/gtt-run-python.sh", ".gtt/scripts/gtt_flow.py", "check", "no-commits")
    check(rc == 0, "no script of the engine and no hook runs a command that writes Git history", out + err)
    planted = fresh(project, tmp, "ckpt-planted")
    with open(os.path.join(planted, ".gtt", "scripts", "gtt-checkpoint.sh"), "a", encoding="utf-8") as handle:
        handle.write('git commit -qam "checkpoint"\n')
    rc, out, err = bash(planted, ".gtt/scripts/gtt-run-python.sh", ".gtt/scripts/gtt_flow.py", "check", "no-commits")
    check(rc == 1 and "gtt-checkpoint.sh" in err, "a script that would commit is caught by the static check", out + err)
    check("FAIL               no GTT script or hook writes Git history" in bash(planted, ".gtt/scripts/gtt-validate.sh")[1], "and fails validation")

    print("[workflow] the human declares the Git policy; detecting is not authorizing")
    w = fresh(project, tmp, "wf")
    rc, env, _ = op(w, "workflow.get")
    check(rc == 0 and data(env)["values"] == {"commits": "on-request", "convention": "none", "branches-tags": "on-request", "review-files": 10, "review-lines": 500},
          "the shipped workflow file states the defaults: commit only on request, no convention")
    policy = os.path.join(w, "gtt-domain", "workflow.md")
    os.remove(policy)
    rc, env, _ = op(w, "workflow.get")
    check(rc == 0 and data(env)["source"] == "defaults" and data(env)["values"]["commits"] == "on-request", "without the file the defaults apply")
    write(policy, "```gtt-workflow\ncommits: sometimes\n```\n")
    rc, out, err = bash(w, ".gtt/scripts/gtt-workflow.sh", "check")
    check(rc == 1 and "commits" in err and "FAIL               gtt-workflow.sh check" in bash(w, ".gtt/scripts/gtt-validate.sh")[1],
          "a value outside the allowed ones fails the check and validation", out + err)
    write(policy, "```gtt-workflow\nconvention: custom: docs/commits.md\n```\n")
    check(bash(w, ".gtt/scripts/gtt-workflow.sh", "check")[0] == 1, "a custom convention whose rule file does not exist fails")
    write(os.path.join(w, "docs", "commits.md"), "# Our rule\n")
    check(bash(w, ".gtt/scripts/gtt-workflow.sh", "check")[0] == 0, "and passes once the file is there")
    host = make_host(project, tmp, "wf-detect")
    write(os.path.join(host, "README.md"), "# App\n\nWe follow Conventional Commits for every change.\n")
    untouched = open(os.path.join(host, "gtt-domain", "workflow.md"), "rb").read()
    rc, out, err = bash(host, ".gtt/scripts/gtt-workflow.sh", "detect")
    check(rc == 0 and out.strip() == '@gtt · Finding  Conventional Commits mentioned in README.md:3. To adopt it, set "convention: conventional" in gtt-domain/workflow.md.',
          "a convention found in the project's documents is reported in one line", out + err)
    check(open(os.path.join(host, "gtt-domain", "workflow.md"), "rb").read() == untouched and data(op(host, "workflow.get")[1])["values"]["convention"] == "none",
          "and nothing is adopted: the workflow file is as the human left it")
    n, rc, out = frozen_project(project, tmp, "wf-convention", RULES)
    write(os.path.join(n, "gtt-domain", "workflow.md"), "```gtt-workflow\nconvention: conventional\n```\n")
    commit(n, "chore: declare the convention")
    default = git(n, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    git(n, "branch", "-M", "main") if default != "main" else None
    git(n, "checkout", "-q", "-b", "work")
    write(os.path.join(n, "src", "a.py"), "a = 1\n")
    commit(n, "did some stuff")
    write(os.path.join(n, "src", "b.py"), "b = 1\n")
    commit(n, "feat(api): add b")
    rc, env, _ = op(n, "observe")
    notices = [i for i in data(env)["items"] if i["rule"] == "GTT-COMMITS"]
    check(rc == 0 and len(notices) == 1 and notices[0]["level"] == "NOTICE" and "did some stuff" in notices[0]["detail"],
          "with a declared convention, a commit subject that does not follow it is a NOTICE - and only that one", str(notices)[:300])
    check(bash(n, ".gtt/scripts/gtt-observe.sh", "check")[0] == 0, "a NOTICE never blocks")

    print("[workflow] the session file is derived: not versioned in a project")
    h = make_host(project, tmp, "wf-exclude")
    git(h, "init", "-q")
    rc, out, err = bash(h, ".gtt/scripts/gtt-ade.sh", "install", "--from", project, "--participating", "codex", "--primary", "codex", "--apply")
    excluded = open(os.path.join(h, ".git", "info", "exclude"), encoding="utf-8").read() if os.path.isfile(os.path.join(h, ".git", "info", "exclude")) else ""
    check(rc == 0 and "gtt-domain/session.md" in excluded.split(), "install lists the untracked session file in .git/info/exclude", out + err)
    t = make_host(project, tmp, "wf-tracked")
    git(t, "init", "-q")
    git(t, "config", "user.email", "t@example.org")
    git(t, "config", "user.name", "t")
    git(t, "add", "-f", "gtt-domain/session.md")
    git(t, "commit", "-qm", "tracked")
    rc, out, err = bash(t, ".gtt/scripts/gtt-ade.sh", "install", "--from", project, "--participating", "codex", "--primary", "codex", "--apply")
    check(rc == 0 and "git rm --cached gtt-domain/session.md" in out and git(t, "ls-files", "gtt-domain/session.md").stdout.strip(),
          "where it is already tracked, install says the one command and untracks nothing itself", out + err)

    print("[promotion] one generic command the human runs: all or nothing, with its undo")
    m = fresh(project, tmp, "promote")
    git(m, "init", "-q")
    git(m, "config", "user.email", "t@example.org")
    git(m, "config", "user.name", "t")
    commit(m, "base")
    original = open(os.path.join(m, "LICENSE"), encoding="utf-8").read()
    write(os.path.join(m, "draft-license.txt"), original + "\nAn added line.\n")
    write(os.path.join(m, "draft-note.md"), "# A new note\n")
    rc, out, err = bash(m, ".gtt/scripts/gtt-stage.sh", "demo", "--reason", "a demo change", "--topic", "A demo change", "--plain",
                        "A line is added to the licence and a new note is written, to try a promotion.", "draft-license.txt=LICENSE", "draft-note.md=notes/new.md")
    spec = read_json(os.path.join(m, "gtt-domain/proposals/staged/demo/promote.json"))
    check(rc == 0 and spec["reason"] == "a demo change" and [f["to"] for f in spec["files"]] == ["LICENSE", "notes/new.md"]
          and spec["files"][0]["sha_before"] and spec["files"][1]["sha_before"] is None and all(f["from"].endswith(".staged") for f in spec["files"])
          and open(os.path.join(m, "LICENSE"), encoding="utf-8").read() == original,
          "staging records the reason, each file, where it goes and what the destination looked like - and applies nothing", out + err)
    check("promotion demo" in bash(m, ".gtt/scripts/gtt-review.sh")[1], "a staged set shows up in the review as something to decide")
    commit(m, "staged")
    before = git_fingerprint(m)

    def promote(answer, *args):
        proc = subprocess.run(["bash", ".gtt/scripts/gtt-promote.sh", *args], cwd=m, input=answer, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return proc.returncode, proc.stdout, proc.stderr

    rc, out, err = promote("no\n", "demo")
    check(rc == 1 and "nothing was written" in err and open(os.path.join(m, "LICENSE"), encoding="utf-8").read() == original, "without a yes nothing is written", out + err)
    rc, out, err = promote("d\nno\n", "demo")
    check("+An added line." in out and "a demo change" in out, "it shows the reason and, on `d`, the full diff", out[-300:])
    write(os.path.join(m, "LICENSE"), original + "\nSomeone else edited this.\n")
    rc, out, err = promote("y\n", "demo")
    check(rc == 1 and "Restage" in err and "Someone else" in open(os.path.join(m, "LICENSE"), encoding="utf-8").read() and not os.path.exists(os.path.join(m, "notes", "new.md")),
          "if a destination changed since the set was prepared it refuses, and writes nothing at all", out + err)
    write(os.path.join(m, "LICENSE"), original)
    rc, out, err = promote("y\n", "demo")
    check(rc == 0 and "An added line." in open(os.path.join(m, "LICENSE"), encoding="utf-8").read() and os.path.isfile(os.path.join(m, "notes", "new.md"))
          and not os.path.exists(os.path.join(m, "gtt-domain/proposals/staged")) and "Undo: bash .gtt/scripts/gtt-promote.sh --undo demo" in out and "Validation:" in out,
          "with a yes it applies every file, removes the set, prints its undo and validates", out[-400:] + err)
    after = git_fingerprint(m)
    check(after[:2] == before[:2] and after[3] == before[3] and after[2] == before[2], "it never stages, commits, branches or stashes")
    rc, out, err = promote("", "--undo", "demo")
    check(rc == 0 and open(os.path.join(m, "LICENSE"), encoding="utf-8").read() == original and not os.path.exists(os.path.join(m, "notes", "new.md")),
          "the undo puts back what was replaced and removes what was created", out + err)
    check(promote("y\n", "nothing-here")[0] == 2, "a set that does not exist is refused")

    print("[output contract] concise by default, in every command")
    q = fresh(project, tmp, "limits")
    report = json.loads(contract(project, "show", "profiles")[1])["developer_experience"]["report"]
    limits = report["line_limits"]
    count = lambda *command: len([l for l in bash(q, *command)[1].splitlines() if l.strip()])
    check(report["max_lines"] == 12 and report["shape"] == ["result", "review", "decide", "next"] and report["max_questions"] == 1
          and "unrequested Git suggestions" in report["never"], "the report contract is data: 12 lines, its shape, one question, and what it never carries")
    check(count(".gtt/scripts/gtt-review.sh") <= limits["review"] and count(".gtt/scripts/gtt-maintain.sh") <= limits["maintain"]
          and count(".gtt/scripts/gtt-validate.sh") <= limits["validate"] and count(".gtt/scripts/gtt-checkpoint.sh", "--quiet") == limits["checkpoint_quiet"],
          "review, maintain, validate and a quiet checkpoint each stay within their line limit")
    spec = json.loads(contract(project, "show", "profiles")[1])
    rules = {i["id"]: i for i in spec["invariants"]}
    check(all(f"GTT-AR-{n:02d}" in rules and rules[f"GTT-AR-{n:02d}"]["relaxable"] is False and rules[f"GTT-AR-{n:02d}"]["enforcement"] for n in range(1, 11))
          and rules["GTT-AR-02"]["same_as"] == "session-state-is-derived" and rules["GTT-AR-10"]["same_as"] == "human-decision-authority"
          and "statement" not in rules["GTT-AR-02"], "GTT-AR-01 to GTT-AR-10 are in the contract, none relaxable; two are aliases, not copies")
    check("commits" not in spec["two_planes"]["work"]["holds"] and "Stories and the working plan" in spec["two_planes"]["work"]["holds"]
          and "workflow.md" in spec["two_planes"]["work"]["commits"], "a commit is no longer autonomous work: it is the human's, as the workflow file allows")
    broken = fresh(project, tmp, "limits-rules")
    profiles_file = os.path.join(broken, ".gtt", "contract", "profiles.json")
    text = open(profiles_file, encoding="utf-8").read().replace('"id": "GTT-AR-07"', '"id": "GTT-AR-77"')
    write(profiles_file, text)
    check("FAIL               GTT-AR-01 to GTT-AR-10 in the contract" in bash(broken, ".gtt/scripts/gtt-validate.sh")[1], "a missing rule fails validation")

    print("[agent contract] Git and workflow: one text, in the contract and in every overlay")
    with open(os.path.join(project, CONTRACT), encoding="utf-8") as handle:
        agents = handle.read()
    check("## Git and workflow\n" in agents and agents.encode("utf-8").index(b"## Git and workflow") < 30000
          and "Stories; commits only as gtt-domain/workflow.md allows" in agents and "tests, commits, Stories" not in agents
          and "**What counts as truth, highest first:**" in agents and "bash .gtt/scripts/gtt-promote.sh <name>" in agents,
          "the contract says Git history is the human's, states the order of truth, and names the one promotion command")
    with open(os.path.join(project, ".gtt/docs/agents/operations.md"), encoding="utf-8") as handle:
        detail = handle.read()
    check("committing" not in detail and "**Report in at most 12 lines, in the user's language:**" in detail and "gtt-review.sh" in detail
          and "Never write an application\nscript by hand" in detail, "the detail agrees: no autonomous commit, the 12-line report, review first, no hand-written script")
    rc, out, err = bash(project, ".gtt/scripts/gtt-run-python.sh", ".gtt/scripts/gtt_flow.py", "check", "overlay-block")
    check(rc == 0, "the section is byte-identical in Kiro, Copilot, Cursor, Antigravity and OpenHands", out + err)
    drift = fresh(project, tmp, "overlay-drift")
    rule = os.path.join(drift, ".cursor", "rules", "gtt.mdc")
    write(rule, open(rule, encoding="utf-8").read().replace("commit only when the user asks", "commit whenever it helps"))
    rc, out, err = bash(drift, ".gtt/scripts/gtt-run-python.sh", ".gtt/scripts/gtt_flow.py", "check", "overlay-block")
    check(rc == 1 and ".cursor/rules/gtt.mdc" in err, "an overlay that drifts from it fails the check", out + err)

    print("[Claude Code] every hook command runs from the project root, whatever the working directory")
    s = fresh(project, tmp, "settings")
    place_claude_hook(project, s)
    settings = read_json(os.path.join(s, ".claude", "settings.json"))
    commands = [(event, item["command"]) for event, entries in settings["hooks"].items() for entry in entries for item in entry["hooks"]]
    check(all(command.startswith('cd "$CLAUDE_PROJECT_DIR" && bash .gtt/scripts/') for _, command in commands)
          and any(event == "Stop" and "gtt-checkpoint.sh --quiet" in command for event, command in commands),
          "every command is `cd \"$CLAUDE_PROJECT_DIR\" && bash .gtt/scripts/...`, and the end of a turn is a checkpoint", str(commands)[:300])
    os.makedirs(os.path.join(s, "src", "deep"), exist_ok=True)
    env = dict(os.environ, CLAUDE_PROJECT_DIR=s)
    results = []
    for where in (s, os.path.join(s, "src", "deep")):
        for target, expect in (("src/app.py", 0), ("gtt-domain/.frozen", 2)):
            payload = json.dumps({"tool_name": "Write", "tool_input": {"file_path": target}, "hook_event_name": "PreToolUse"})
            codes = [subprocess.run(["bash", "-c", command], cwd=where, env=env, input=payload, capture_output=True, text=True).returncode
                     for event, command in commands if event == "PreToolUse"]
            results.append((2 if 2 in codes else max(codes)) == expect)
        others = [subprocess.run(["bash", "-c", command], cwd=where, env=env, input="{}", capture_output=True, text=True).returncode
                  for event, command in commands if event != "PreToolUse"]
        results.append(all(code == 0 for code in others))
    check(all(results), "run from the root and from a subfolder: an ordinary write passes, the freeze marker is denied, the other hooks exit 0", str(results))


SPEC_V1 = """# Product spec

## 1. Overview

Shops sell things and take orders.

## 2. Orders

### 2.1 Create an order

An order has an id and a total. The total is never negative.

### 2.2 Cancel an order

An order can be cancelled while it is pending. A paid order cannot.

## 3. Payments

### 3.1 Pay

Paying a pending order marks it paid.
"""
SPEC_V2 = SPEC_V1.replace("An order can be cancelled while it is pending.", "An order can be cancelled while it is pending or on hold.").replace(
    "### 3.1 Pay\n\nPaying a pending order marks it paid.\n", "### 3.2 Refund\n\nA paid order can be refunded.\n")
DESIGN_ORDERS = """# EPIC-001 — Orders · Solution design

> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v2.1.md

**Epic:** gtt-domain/backlog.md → EPIC-001 · **Status:** Draft
**Follows:** architecture.md

## 1. Purpose and scope

Creating and cancelling orders.

**Source sections:** D:§2.1 · D:§2.2

## 2. Data

An order has an id and a total. [FUENTE: D:§2.1]

## 3. Rules

- **R-1** The total of an order is never negative. [FUENTE: D:§2.1]
- **R-2** A paid order cannot be cancelled. [FUENTE: D:§2.2]

## 4. Flows

- **F-1** Cancel: a pending order is cancelled; a paid one is refused with an error. [FUENTE: D:§2.2]

## 5. Interfaces

- **I-1** `POST /orders` with `total`; `DELETE /orders/{id}`. (D-1)

## 6. Examples

- **E-1** (R-1) Given a total of -1, when the order is created, then it is refused. [FUENTE: D:§2.1]
- **E-2** (R-2, F-1) Given a paid order, when it is cancelled, then it is refused. [FUENTE: D:§2.2]

## 7. Open points

N/A — the sources define everything this Epic needs.

## 8. Decisions taken with the human

- **D-1** Which interface exposes orders? → HTTP, as above — Ana — 2026-10-08
"""
EPICS = """
### EPIC-001 — Orders

**Status:** Proposed
**Goal:** Shops can create and cancel orders.
**Scope:** Creating and cancelling.
**Out of Scope:** Payments.

#### Stories

### EPIC-002 — Payments

**Status:** Proposed
**Goal:** Orders can be paid.
**Scope:** Paying.
**Out of Scope:** Refunds.

#### Stories
"""


def design_sources(project, tmp):
    print("[sources] one command copies, versions, hashes and registers a source; it is immutable afterwards")
    p = fresh(project, tmp, "ds-src")
    spec = os.path.join(p, "spec.md")
    write(spec, SPEC_V1)
    manifest = os.path.join(p, "gtt-domain", "context", "sources.md")
    rc, out, err = bash(p, ".gtt/scripts/gtt-source.sh", "add", "spec.md", "--id", "D")
    check(rc == 0 and "dry run" in out and not os.path.exists(os.path.join(p, "docs", "sources")) and not os.path.exists(manifest),
          "adding a source is a dry run without --apply", out + err)
    rc, out, err = bash(p, ".gtt/scripts/gtt-source.sh", "add", "spec.md", "--id", "D", "--apply")
    copy = os.path.join(p, "docs", "sources", "D", "v1", "spec.md")
    digest = hashlib.sha256(SPEC_V1.encode("utf-8")).hexdigest()
    row = next((l for l in open(manifest, encoding="utf-8").read().splitlines() if l.startswith("D |")), "") if os.path.isfile(manifest) else ""
    check(rc == 0 and os.path.isfile(copy) and open(copy, encoding="utf-8").read() == SPEC_V1 and os.path.isfile(spec)
          and row == f"D | docs/sources/D/v1/spec.md | v1 | primary | 1 | active | {digest[:12]}",
          "with --apply the file is copied (not moved) to docs/sources/D/v1/ and registered with its sha256", out + err + row)
    check(bash(p, ".gtt/scripts/gtt-source.sh", "verify")[0] == 0 and bash(p, ".gtt/scripts/gtt-check-provenance.sh")[0] == 0,
          "the registered source verifies and the manifest is well formed")
    glossary = os.path.join(p, "gtt-domain", "context", "glossary.md")
    cites = ("\n- order: [FUENTE: D:§2.1]\n- cancel: [FUENTE: D:§2.2]\n- pay: [FUENTE: D:§3.1]\n- pinned: [FUENTE: D@v1:§3.1]\n"
             "- by slug: [FUENTE: D:§create-an-order]\n- a range: [FUENTE: D:§1–3]\n")
    with open(glossary, "a", encoding="utf-8") as handle:
        handle.write(cites)
    rc, out, err = bash(p, ".gtt/scripts/gtt-check-provenance.sh")
    check(rc == 0, "citations by number, by slug, pinned to a version and as a range all resolve", (out + err)[-400:])
    with open(glossary, "a", encoding="utf-8") as handle:
        handle.write("- ghost: [FUENTE: D:§9.9]\n- bad range: [FUENTE: D:§2–7]\n")
    rc, out, err = bash(p, ".gtt/scripts/gtt-check-provenance.sh")
    check(rc == 1 and "§9.9 does not exist" in out + err and "§7 does not exist" in out + err,
          "a citation of a section that does not exist fails, and so does a range whose end does not exist", (out + err)[-400:])
    write(glossary, open(glossary, encoding="utf-8").read().replace("- ghost: [FUENTE: D:§9.9]\n- bad range: [FUENTE: D:§2–7]\n", ""))

    print("[sources] a new version never replaces the old one, and says which citations to re-check")
    write(spec, SPEC_V2)
    rc, out, err = bash(p, ".gtt/scripts/gtt-source.sh", "add", "spec.md", "--id", "D", "--apply")
    rows = [l for l in open(manifest, encoding="utf-8").read().splitlines() if l.startswith("D |")]
    check(rc == 0 and open(copy, encoding="utf-8").read() == SPEC_V1 and open(os.path.join(p, "docs/sources/D/v2/spec.md"), encoding="utf-8").read() == SPEC_V2
          and len(rows) == 2 and "| superseded |" in rows[0] and "| active |" in rows[1] and "| v2 |" in rows[1],
          "v2 lands next to v1, which is untouched and becomes `superseded`", out + err)
    check("WARNING" in out and "§2.2 changed" in out and "FAIL" in out and "§3.1 no longer exists" in out
          and "D:§2.1]" not in out and "D@v1:§3.1" not in out and "create-an-order" not in out,
          "only the citations whose section changed or disappeared are marked; an unchanged or pinned one is not", out)
    rc, out, err = bash(p, ".gtt/scripts/gtt-source.sh", "impact", "D")
    check(rc == 1 and "§3.1 no longer exists" in out, "the same list is available afterwards, and a vanished section is a failure", out + err)
    check(bash(p, ".gtt/scripts/gtt-check-provenance.sh")[0] == 1, "validation fails on the citation whose section is gone, until it is fixed or pinned")
    rc, out, err = bash(p, ".gtt/scripts/gtt-source.sh", "add", "spec.md", "--id", "D", "--version", "1", "--apply")
    check(rc == 1 and "immutable" in err, "an existing version is never overwritten", out + err)
    write(os.path.join(p, "SOURCE-BRIEF.md"), "# Brief\n\n## 1. Intent\n\nSell things.\n")
    rc, out, err = bash(p, ".gtt/scripts/gtt-source.sh", "adopt", "SOURCE-BRIEF.md", "--id", "BRIEF", "--authority", "evidence", "--apply")
    text = open(manifest, encoding="utf-8").read()
    check(rc == 0 and "BRIEF | SOURCE-BRIEF.md | v1 | evidence |" in text and not os.path.exists(os.path.join(p, "docs/sources/BRIEF")),
          "an existing source is adopted where it is, with its hash, without being copied", out + err)
    rc, env, _ = op(p, "source.registry")
    listed = {(r["id"], r["version"]): r for r in data(env)["sources"]}
    check(rc == 0 and listed[("D", "v2")]["status"] == "active" and listed[("D", "v2")]["citations"] >= 5, "sources, versions, state and citation counts are a declared operation")
    with open(copy, "a", encoding="utf-8") as handle:
        handle.write("An edit nobody registered.\n")
    rc, out, err = bash(p, ".gtt/scripts/gtt-source.sh", "verify")
    check(rc == 1 and "docs/sources/D/v1/spec.md" in err and "immutable" in err, "editing a registered source fails the verification", out + err)
    check("FAIL               gtt-source.sh verify" in bash(p, ".gtt/scripts/gtt-validate.sh")[1], "and fails validation")

    print("[design] one design per Epic: complete, cited, and approved by the human with its Epic")
    d = fresh(project, tmp, "ds-design")
    write(os.path.join(d, "spec.md"), SPEC_V1)
    bash(d, ".gtt/scripts/gtt-source.sh", "add", "spec.md", "--id", "D", "--apply")
    backlog_file = os.path.join(d, "gtt-domain", "backlog.md")
    template = open(backlog_file, encoding="utf-8").read()
    example = template[template.index("### EPIC-001 — <Epic title (example)>"):template.index("## General Development Work")]
    write(backlog_file, template.replace(example, "") + EPICS)          # a real project replaces the example Epic
    for epic in ("EPIC-001", "EPIC-002"):
        rc, out, err = bash(d, ".gtt/scripts/gtt-design.sh", "scaffold", epic, "--apply")
    orders, payments = (os.path.join(d, "gtt-domain", "context", "design", f"{e}.md") for e in ("EPIC-001", "EPIC-002"))
    draft = open(payments, encoding="utf-8").read() if os.path.isfile(payments) else ""
    check(os.path.isfile(orders) and "# EPIC-002 — Payments · Solution design" in draft and "**Status:** Draft" in draft
          and all(f"## {n}." in draft for n in range(1, 9)), "two Epics give two drafts, each with its eight sections and its Epic's title", draft[:200])
    check(bash(d, ".gtt/scripts/gtt-design.sh", "scaffold", "EPIC-001", "--apply")[0] == 1, "a design that exists is never overwritten")
    rc, out, err = bash(d, ".gtt/scripts/gtt-check-design.sh")
    check(rc == 0 and "WARN" in out and "(draft)" in out, "a draft still being written warns and fails nothing", (out + err)[-300:])
    rc, out, err = bash(d, ".gtt/scripts/gtt-approve.sh", "EPIC-002")
    check(rc == 1 and "template text" in err and "Nothing was approved" in err, "a design with template text cannot be approved", (out + err)[-300:])
    write(orders, DESIGN_ORDERS)
    rc, out, err = bash(d, ".gtt/scripts/gtt-check-design.sh", "EPIC-001", "--approval")
    check(rc == 0, "a design that carries every listed source section, with each rule and flow in an example, is complete", out + err)
    for label, broken, expect in (
            ("a listed source section that is never cited fails: part of the source did not reach the design",
             DESIGN_ORDERS.replace("[FUENTE: D:§2.2]", "(D-1)"), "D:§2.2 is listed and never cited"),
            ("a rule that appears in no example fails", DESIGN_ORDERS.replace("(R-2, F-1)", "(F-1)"), "R-2 appears in no example"),
            ("a rule with neither a source nor a decision fails", DESIGN_ORDERS.replace("is never negative. [FUENTE: D:§2.1]", "is never negative."), "R-1 carries neither"),
            ("a missing section fails: the eight always exist", DESIGN_ORDERS.replace("## 7. Open points\n\nN/A — the sources define everything this Epic needs.\n\n", ""), "section `## 7. Open points` is missing"),
            ("an id used twice fails", DESIGN_ORDERS.replace("- **R-2** A paid", "- **R-1** A paid"), "R-1 is defined twice")):
        write(orders, broken)
        rc, out, err = bash(d, ".gtt/scripts/gtt-check-design.sh", "EPIC-001", "--approval")
        check(rc == 1 and expect in err, label, (out + err)[-300:])
    write(orders, DESIGN_ORDERS)

    # Acceptance criteria (AC-n): agreed with the human, each one shown by an example.
    with_ac = DESIGN_ORDERS.replace("**Source sections:** D:§2.1 · D:§2.2\n",
                                    "**Source sections:** D:§2.1 · D:§2.2\n\n**Acceptance criteria**\n\n- **AC-1** An order with a negative total is refused. (D-1)\n- **AC-2** A paid order cannot be cancelled. [FUENTE: D:§2.2]\n", 1)
    with_ac = with_ac.replace("- **E-1** (R-1)", "- **E-1** (AC-1, R-1)", 1).replace("- **E-2** (R-2, F-1)", "- **E-2** (AC-2, R-2, F-1)", 1)
    write(orders, with_ac)
    rc, out, err = bash(d, ".gtt/scripts/gtt-check-design.sh", "EPIC-001", "--approval")
    check(rc == 0, "acceptance criteria, each in an example and each backed by a source or a decision, pass", out + err)
    for label, broken, expect in (
            ("an acceptance criterion that appears in no example fails", with_ac.replace("(AC-2, R-2, F-1)", "(R-2, F-1)"), "AC-2 appears in no example"),
            ("an acceptance criterion with neither a source nor a decision fails", with_ac.replace("is refused. (D-1)", "is refused."), "AC-1 carries neither")):
        write(orders, broken)
        rc, out, err = bash(d, ".gtt/scripts/gtt-check-design.sh", "EPIC-001", "--approval")
        check(rc == 1 and expect in err, label, (out + err)[-300:])
    write(orders, DESIGN_ORDERS)
    rc, out, err = bash(d, ".gtt/scripts/gtt-check-design.sh", "EPIC-001", "--approval")
    check(rc == 0 and "no acceptance criteria" in out + err, "an Epic without acceptance criteria is not blocked: the approval notes it once", out + err)
    rc, out, err = bash(d, ".gtt/scripts/gtt-check-design.sh", "EPIC-001")
    check(rc == 0 and "no acceptance criteria" not in out + err, "outside the approval the note is silent: no tokens on every read", out + err)
    probe = ("import sys; sys.path.insert(0, '.gtt/scripts'); import gtt_design; "
             "print(sorted(gtt_design.implements_of({'fields': {'Implements': 'design/EPIC-001#AC-2, #R-1'}})[0]))")
    done = subprocess.run([sys.executable, "-c", probe], cwd=d, capture_output=True, text=True)
    check("'AC-2'" in done.stdout and "'R-1'" in done.stdout, "a Story can say `Implements: design/EPIC-NNN#AC-n`", done.stdout + done.stderr)
    scaffolded = open(payments, encoding="utf-8").read()
    check("**AC-1**" in scaffolded and "(AC-1, R-1, F-1)" in scaffolded, "the scaffold carries the acceptance criteria and the example that shows them", scaffolded[:400])

    def approve(answer, *args):
        proc = subprocess.run(["bash", ".gtt/scripts/gtt-approve.sh", *args], cwd=d, input=answer, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return proc.returncode, proc.stdout, proc.stderr

    rc, out, err = approve("no\n", "EPIC-001")
    check(rc == 1 and "2 rules, 1 flows, 1 interfaces, 2 examples" in out and "source sections covered: 2/2" in out and "Shops can create and cancel orders." in out
          and "**Status:** Draft" in open(orders, encoding="utf-8").read(),
          "approval shows the goal, the scope and what the design holds, and writes nothing without a yes", out + err)
    rc, out, err = approve("y\n", "EPIC-001", "--by", "Ana")
    backlog_text, design_text = open(backlog_file, encoding="utf-8").read(), open(orders, encoding="utf-8").read()
    block = backlog_text[backlog_text.index("### EPIC-001"):backlog_text.index("### EPIC-002")]
    check(rc == 0 and re.search(r"\*\*Approved:\*\* Ana — \d{4}-\d{2}-\d{2}", block) and "**Status:** Planned" in block
          and "**Design:** gtt-domain/context/design/EPIC-001.md" in block and re.search(r"\*\*Status:\*\* Approved — Ana — \d{4}", design_text)
          and "### EPIC-002" in backlog_text and "**Status:** Proposed" in backlog_text[backlog_text.index("### EPIC-002"):],
          "a yes writes the two lines - on the Epic and on its design - with who and when, and touches no other Epic", out + err + block)
    check(bash(d, ".gtt/scripts/gtt-check-backlog.sh")[0] == 0 and bash(d, ".gtt/scripts/gtt-check-design.sh")[0] == 0, "the approved Epic and its design pass their gates")

    print("[backlog] a Story cites the design; it never cites a source and never decides")
    def stories(text):
        current = open(backlog_file, encoding="utf-8").read()
        head, tail = current[:current.index("### EPIC-002")], current[current.index("### EPIC-002"):]
        at = head.index("#### Stories", head.index("### EPIC-001 — Orders"))
        head = head[:at + len("#### Stories")] + "\n\n" + text + "\n"
        write(backlog_file, head + tail)
        rc, out, err = bash(d, ".gtt/scripts/gtt-check-backlog.sh")
        return rc, out + err
    good = ("##### STORY-001 — Refuse a negative total\n- **Status:** In Progress\n- **Implements:** design/EPIC-001#R-1, #E-1\n"
            "- **Context:** The total of an order is never negative (#R-1)\n- **Done when:** E-1 passes · tests/test_orders.py\n")
    rc, out = stories(good)
    check(rc == 0, "a Story that points at the design, distils it with anchors and takes an example as its criterion passes", out)
    for label, broken, expect in (
            ("a Story being worked without `Implements:` fails", good.replace("- **Implements:** design/EPIC-001#R-1, #E-1\n", ""), "without `Implements:`"),
            ("a reference to a part of the design that does not exist fails", good.replace("#R-1, #E-1", "#R-9, #E-1"), "#R-9, which is not in that design"),
            ("a reference to a design that does not exist fails", good.replace("design/EPIC-001#R-1", "design/EPIC-077#R-1"), "EPIC-077.md does not exist"),
            ("a reference to an ADR that does not exist fails", good.replace("#E-1\n", "#E-1 · ADR-777\n"), "ADR-777, which does not exist"),
            ("an Implements that points at a missing anchor still fails", good.replace("#R-1, #E-1", "#R-1, #E-9"), "#E-9"),
            ("`Done when` naming an example that is in no design it cites fails", good.replace("E-1 passes", "E-7 passes"), "E-7 is not an example of the design it cites"),
            ("`Done when` without executable evidence fails", good.replace(" · tests/test_orders.py", ""), "names no executable evidence")):
        rc, out = stories(broken)
        check(rc == 1 and expect in out, label, out[-300:])
    rc, out = stories(good.replace("(#R-1)", ""))
    check(rc == 0 and "WARN -" not in out, "a Context line without its anchor is not even a warning: the check polices links and evidence, not wording", out[-300:])
    rc, out = stories(good.replace("- **Context:** The total of an order is never negative (#R-1)\n", ""))
    check(rc == 0 and "WARN -" not in out, "a Story is `Implements` + `Done when`: without a `Context` it passes clean", out[-300:])
    rc, out = stories(good.replace("E-1 passes", "it works"))
    check(rc == 0 and "names no example of the design" in out, "`Done when` without an example only notes it: the example is practice, the link and the evidence are the check", out[-300:])
    rc, out = stories(good.replace("- **Context:**", "- **Context:** a\n  b\n  c\n  d\n  e\n  f\n- **Was:**"))
    check(rc == 0 and "`Context:` has" in out, "a Context of more than five lines warns: point at the design instead of copying it", out[-300:])
    rc, out = stories(good.replace(" · tests/test_orders.py", " · run: python3 tools/audit.py"))
    check(rc == 0, "`run: <command>` is executable evidence: a content Story needs no test file", out[-300:])
    rc, out = stories(good.replace("In Progress", "Planned").replace("- **Implements:** design/EPIC-001#R-1, #E-1\n", ""))
    check(rc == 0 and "WARN" in out and "has no `Implements:`" in out, "a Story that is only planned and has no `Implements:` yet warns and fails nothing", out[-300:])
    stories(good)
    review = bash(d, ".gtt/scripts/gtt-review.sh")[1]
    check("DESIGN   EPIC-001 design items not planned: R-2, F-1, I-1" in review and len(review.splitlines()) <= 12 and bash(d, ".gtt/scripts/gtt-check-design.sh")[0] == 0,
          "with work in progress, the parts of the design no Story builds yet are one line of the review - not a failure", review)
    rc, out = stories(good.replace("In Progress", "Done") + "- **Closed:** 2026-10-08 — abc1234 — tests passed\n")
    rc, out, err = bash(d, ".gtt/scripts/gtt-check-design.sh")
    check(rc == 1 and "every Story is Done and R-2, F-1, I-1 of its design was never implemented" in err,
          "when every Story is Done and part of the design was never built, it fails: the design was approved, not built", (out + err)[-300:])
    legacy = fresh(project, tmp, "ds-design-legacy")
    with open(os.path.join(legacy, "gtt-domain", "backlog.md"), "a", encoding="utf-8") as handle:
        handle.write("\n### EPIC-050 — Old work\n\n**Status:** In Progress\n**Goal:** Something that predates designs.\n**Approved:** Ana — 2026-01-01\n\n"
                     "#### Stories\n\n##### STORY-050 — Old story\n- **Status:** In Progress\n")
    rc, out, err = bash(legacy, ".gtt/scripts/gtt-check-backlog.sh")
    rc2, out2, err2 = bash(legacy, ".gtt/scripts/gtt-check-design.sh")
    check(rc == 0 and "WARN - EPIC-050" in out and rc2 == 0 and "WARN" in out2 and "EPIC-050 is approved and has no design" in out2,
          "an existing project is not broken: an approved Epic without a design, and its Stories, only warn", out + err + out2 + err2)
    rc, out, err = bash(legacy, ".gtt/scripts/gtt-check-design.sh", "--pre-freeze")
    check(rc == 1 and "EPIC-050 is approved and has no design" in err, "until the next freeze, which needs the design complete and approved", out + err)

    print("[change] two routes: a specification change is promoted without an ADR; architecture needs one")
    def before(copy):
        write(os.path.join(copy, "spec.md"), SPEC_V1)
        bash(copy, ".gtt/scripts/gtt-source.sh", "add", "spec.md", "--id", "D", "--apply")
        with open(os.path.join(copy, "gtt-domain", "context", "stack.md"), "a", encoding="utf-8") as handle:
            handle.write("\n## 6. Map change log\n\n| Date | ADR or CHANGE | What changed |\n|---|---|---|\n| | | |\n\n```gtt-gaps\n"
                         "OPEN | GAP-001 | refund policy | scope: refunds only | affects: design/EPIC-001\n```\n")
        with open(os.path.join(copy, "gtt-domain", "backlog.md"), "a", encoding="utf-8") as handle:
            handle.write("\n### EPIC-001 — Orders\n\n**Status:** Planned\n**Goal:** Shops can create and cancel orders.\n**Scope:** Creating and cancelling.\n"
                         "**Design:** gtt-domain/context/design/EPIC-001.md\n**Approved:** Ana — 2026-10-08\n\n#### Stories\n")
    f, rc, out = frozen_project(project, tmp, "ds-change-nodesign", RULES, before_freeze=before)
    check(rc != 0 and "EPIC-001 is approved and has no design" in out and not os.path.exists(os.path.join(f, "gtt-domain", ".frozen")),
          "the freeze is refused while an approved Epic has no design", out[-400:])

    def with_design(copy):
        before(copy)
        write(os.path.join(copy, "gtt-domain", "context", "design", "EPIC-001.md"), DESIGN_ORDERS.replace("**Status:** Draft", "**Status:** Approved — Ana — 2026-10-08"))
    f, rc, out = frozen_project(project, tmp, "ds-change", RULES, before_freeze=with_design)
    marker = os.path.join(f, "gtt-domain", ".frozen")
    check(rc == 0 and os.path.isfile(marker), "and taken once the design is complete and approved", out[-400:])
    design_file = os.path.join(f, "gtt-domain", "context", "design", "EPIC-001.md")
    baseline = open(marker, encoding="utf-8").read()
    changed = open(design_file, encoding="utf-8").read().replace("- **E-2**", "- **R-3** An order on hold can be cancelled. (D-1)\n- **E-2**").replace("(R-2, F-1)", "(R-2, R-3, F-1)")
    changed = changed.replace("## 4. Flows", "## 4. Flows", 1)
    # R-3 belongs with the rules: move the line there
    changed = DESIGN_ORDERS.replace("**Status:** Draft", "**Status:** Approved — Ana — 2026-10-08").replace(
        "- **R-2** A paid order cannot be cancelled. [FUENTE: D:§2.2]\n", "- **R-2** A paid order cannot be cancelled. [FUENTE: D:§2.2]\n- **R-3** An order on hold can be cancelled. (D-1)\n").replace("(R-2, F-1)", "(R-2, R-3, F-1)")
    write(os.path.join(f, "draft-design.md"), changed)
    bash(f, ".gtt/scripts/gtt-stage.sh", "orders-on-hold", "--reason", "orders on hold can be cancelled", "--origin", accepted_prop(f, "spec", "orders"), "draft-design.md=gtt-domain/context/design/EPIC-001.md")

    def promote(name):
        proc = subprocess.run(["bash", ".gtt/scripts/gtt-promote.sh", name], cwd=f, input="y\n", capture_output=True, text=True, encoding="utf-8", errors="replace")
        return proc.returncode, proc.stdout, proc.stderr

    rc, out, err = promote("orders-on-hold")
    stack_text, after = open(os.path.join(f, "gtt-domain", "context", "stack.md"), encoding="utf-8").read(), open(marker, encoding="utf-8").read()
    change_row = re.search(r"\| \d{4}-\d{2}-\d{2} \| (CHANGE-\d{8}-orders-on-hold) \| orders on hold can be cancelled \(PROP-\d+\) \|", stack_text)
    check("R-3" in open(design_file, encoding="utf-8").read() and change_row and "Specification change recorded as CHANGE-" in out
          and after != baseline and "# earlier freezes" in after and not glob.glob(os.path.join(f, "gtt-domain", "adr", "ADR-0[1-9][0-9]*")) and "ADR-002" not in stack_text,
          "a specification change is promoted with one confirmation and no ADR: the design changes, the map change log gets its CHANGE row, a new freeze is recorded",
          (out + err)[-500:])
    change_id = change_row.group(1) if change_row else "CHANGE-none"
    gaps = os.path.join(f, "gtt-domain", "context", "stack.md")
    for label, by, ok in (("a gap can be closed by a promoted specification change", change_id, True),
                          ("or by a decision recorded in an Epic's design", "design/EPIC-001#D-1", True),
                          ("but not by a change or a decision that does not exist", "CHANGE-20200101-nothing", False)):
        text = stack_text.replace("OPEN | GAP-001 | refund policy | scope: refunds only | affects: design/EPIC-001", f"RESOLVED | GAP-001 | refund policy | was: OPEN | by: {by}")
        write(gaps, text)
        rc, out, err = bash(f, ".gtt/scripts/gtt-check-provenance.sh", "--only", "gaps")
        check((rc == 0) == ok, label, (out + err)[-300:])
    write(gaps, stack_text)
    arch = os.path.join(f, "gtt-domain", "context", "architecture.md")
    architecture = open(arch, encoding="utf-8").read()
    write(os.path.join(f, "draft-arch.md"), architecture + "a new module boundary\n")
    bash(f, ".gtt/scripts/gtt-stage.sh", "new-boundary", "--reason", "a new module boundary", "--origin", accepted_prop(f, "arch", "boundary"), "draft-arch.md=gtt-domain/context/architecture.md")
    frozen_now = open(marker, encoding="utf-8").read()
    rc, out, err = promote("new-boundary")
    check(rc == 1 and "changes the architecture (architecture.md) and carries no ADR" in err and open(arch, encoding="utf-8").read() == architecture
          and open(marker, encoding="utf-8").read() == frozen_now and os.path.isdir(os.path.join(f, "gtt-domain/proposals/staged/new-boundary")),
          "an architectural change with no ADR in its set is refused: nothing is written and the freeze stands", (out + err)[-300:])

    print(f"[contract] the model is data: five invariants no plan relaxes, version {VERSION}")
    spec = json.loads(contract(project, "show", "profiles")[1])
    rules = {i["id"]: i for i in spec["invariants"]}
    check(all(k in rules and rules[k]["relaxable"] is False and rules[k]["enforcement"] and rules[k]["statement"]
              for k in ("sources-immutable", "design-per-epic", "traceability", "governance-levels", "backlog-cites-never-decides")),
          "sources-immutable, design-per-epic, traceability, governance-levels and backlog-cites-never-decides are invariants")
    release = json.loads(contract(project, "release", "--json")[1]) if False else read_json(os.path.join(project, ".gtt", "contract", "release.json"))
    check(release["bootstrap"]["version"] == VERSION and release["contracts"]["methodology_profile"] == 6 and release["contracts"]["sources"] == 1
          and release["contracts"]["design"] == 1, f"the release is {VERSION}, methodology profile 6, with the sources and design contracts")
    with open(os.path.join(project, CONTRACT), encoding="utf-8") as handle:
        agents = handle.read()
    check("**Where the detail lives.**" in agents and "**Three levels of control.**" in agents and len(agents.encode("utf-8")) <= 24576,
          "the agent contract says where the detail lives and names the three levels of control, within its size cap")
    stack_template = open(os.path.join(project, "gtt-domain", "context", "stack.md"), encoding="utf-8").read()
    check("| Date | ADR or CHANGE | What changed |" in stack_template and "Every row is an accepted ADR or a promoted specification change." in stack_template.replace("\n", " ")
          and "architectural ones also need an ADR" in stack_template.replace("\n", " "),
          "the stack map's change log and footer state the two routes")


def think_depth(project, tmp):
    print("[THINK Depth] QUICK / STANDARD / DEEP: how deep THINK goes, never which rules it may skip")
    spec = json.loads(contract(project, "show", "elicitation")[1])["think_depth"]
    check(spec["levels"] == ["QUICK", "STANDARD", "DEEP"] and sorted(spec["depths"]) == ["DEEP", "QUICK", "STANDARD"]
          and all(spec["depths"][x][k] for x in spec["levels"] for k in ("for", "assessment", "focus", "stack", "questionnaire")),
          "the three depths are declared, each with its assessment, focus, stack and questionnaire behaviour")
    check(spec["floor_varies_with_depth"] is False and any("minimum floor" in x for x in spec["invariant_at_every_depth"])
          and any("human decision" in x for x in spec["invariant_at_every_depth"]),
          "the floor and human authority are invariant at every depth")
    check(spec["selection"]["decided_by"] == "the human" and spec["selection"]["unselected"] == {**spec["selection"]["unselected"], "applies": "STANDARD", "state": "not selected"},
          "the human selects the depth; unselected is a state and STANDARD (the previous behaviour) applies")
    check(spec["escalation"]["automatic"] is False and spec["escalation"]["decided_by"] == "the human" and spec["escalation"]["signals"],
          "escalation is proposed with evidence and decided by the human, never automatic")
    check("Autonomy Profile" in spec["not_a_method_plan"], "THINK Depth is declared independent of the Autonomy Profile")

    host = make_host(project, tmp, "think-host")
    write(os.path.join(host, "design.md"), "# design\n")
    op(host, "template.materialize", id="design-assessment", apply=True)
    path = os.path.join(host, "gtt-domain/proposals/bootstrap/design-assessment.md")
    with open(path, encoding="utf-8") as handle:
        blank = handle.read()
    check(all(x in blank for x in ("## THINK Depth", "`QUICK`", "`STANDARD`", "`DEEP`", "not assessed (QUICK)", "### Escalation log", "### 6.3 Architecture alternatives")),
          "the assessment working copy carries the depth, what each level does, and the escalation log")

    def state(depth="", verdict="", floor="MET", unmet=0, unassessed=0, escalation=None):
        text = blank.replace("THINK Depth:\n", f"THINK Depth: {depth}\n", 1).replace("Verdict:\n", f"Verdict: {verdict}\n", 1)
        head, rest = text.split("## 4. Minimum floor", 1)
        body, tail = rest.split("## 5. Verdict", 1)
        lines, seen = [], 0
        for line in body.split("\n"):
            if line.startswith("| ") and line.endswith("|  |"):
                seen += 1
                value = "NOT MET" if seen <= unmet else "" if seen <= unmet + unassessed else floor
                line = line[:-4] + f"| {value} |"
            lines.append(line)
        text = head + "## 4. Minimum floor" + "\n".join(lines) + "## 5. Verdict" + tail
        if escalation:
            before, after = text.split("### Escalation log", 1)
            text = before + "### Escalation log" + after.replace("|---|---|---|---|\n", "|---|---|---|---|\n| " + " | ".join(escalation) + " |\n", 1)
        write(path, text)
        rc, out, err = bash(host, ".gtt/scripts/gtt-project.sh", "think", "--json")
        return rc, json.loads(out)

    rc, s = state()
    check(rc == 0 and s["selected"] is None and s["applies"] == "STANDARD" and s["state"] == "not selected",
          "no depth selected: STANDARD applies as a fallback and is reported as not selected")
    for depth in ("QUICK", "STANDARD", "DEEP"):
        rc, s = state(depth, "ADEQUATE")
        check(rc == 0 and s["selected"] == depth and s["applies"] == depth and s["floor"] == {"met": 6, "not_met": 0, "unassessed": 0},
              f"{depth}: a selected depth is recorded; a design that meets the floor may be ADEQUATE", str(s)[:200])
        rc, s = state(depth, "ADEQUATE", unmet=1)
        check(rc == 1 and any("below the floor" in f for f in s["findings"]), f"{depth}: below the floor the verdict is POOR - the depth never lifts it", str(s)[:300])
        rc, s = state(depth, "STRONG", unassessed=1)
        check(rc == 1 and any("line by line" in f for f in s["findings"]), f"{depth}: the floor is assessed line by line, never skipped", str(s)[:300])
        rc, s = state(depth, "POOR", unmet=1)
        check(rc == 0, f"{depth}: a design below the floor is reported as POOR", str(s)[:200])
    rc, s = state("EXTREME")
    check(rc == 1 and any("not one of" in f for f in s["findings"]), "a depth outside QUICK / STANDARD / DEEP is refused")
    rc, s = state("QUICK", escalation=["QUICK", "STANDARD", "regulated data [FUENTE: design.md:1]", ""])
    check(rc == 0 and s["selected"] == "QUICK" and s["escalations"] == [{"from": "QUICK", "to": "STANDARD", "decision": "pending", "accepted": False}],
          "an escalation is a proposal: it is recorded as pending and the depth stays where the human put it", str(s)[:300])
    rc, s = state("STANDARD", escalation=["QUICK", "STANDARD", "regulated data [FUENTE: design.md:1]", ""])
    check(rc == 1 and any("has not accepted" in f for f in s["findings"]), "a depth raised without the human's decision fails", str(s)[:300])
    rc, s = state("STANDARD", escalation=["QUICK", "STANDARD", "regulated data [FUENTE: design.md:1]", "declined - MG - 2026-03-01"])
    check(rc == 1, "a declined escalation does not raise the depth either", str(s)[:300])
    rc, s = state("STANDARD", escalation=["QUICK", "STANDARD", "regulated data [FUENTE: design.md:1]", "accepted - MG - 2026-03-01"])
    check(rc == 0 and s["escalations"][0]["accepted"], "an escalation the human accepted is traceable: from, to, evidence, who and when", str(s)[:300])
    det = data(op(host, "project.detect")[1])["assessment"]["think_depth"]
    check(det["selected"] == "STANDARD" and det["levels"] == ["QUICK", "STANDARD", "DEEP"], "project detection reports the recorded depth")
    state("QUICK", "STRONG", unmet=1)
    rc, out, err = bash(host, ".gtt/scripts/gtt-validate.sh")
    check(rc == 1 and "FAIL               gtt-project.sh think (THINK Depth)" in out, "validation fails while the working copy claims more than the floor allows", out[-400:])
    state("QUICK", "POOR", unmet=1)
    rc, out, err = bash(host, ".gtt/scripts/gtt-validate.sh")
    check("PASS               gtt-project.sh think (THINK Depth)" in out, "and passes once the verdict says what the floor says", out[-400:])

    solo = make_host(project, tmp, "think-solo")
    op(solo, "template.materialize", id="initial-design-questionnaire", apply=True)
    qpath = os.path.join(solo, "gtt-domain/proposals/bootstrap/initial-design-questionnaire.md")
    with open(qpath, encoding="utf-8") as handle:
        qtext = handle.read()
    check("## THINK Depth" in qtext and "### Escalation log" in qtext, "the questionnaire carries the depth for a project with no design document")
    rc, out, _ = bash(solo, ".gtt/scripts/gtt-project.sh", "think", "--json")
    check(rc == 0 and json.loads(out)["state"] == "not selected" and json.loads(out)["applies"] == "STANDARD", "with no document and no choice, STANDARD applies as not selected")
    for depth in ("QUICK", "STANDARD", "DEEP"):
        write(qpath, qtext.replace("THINK Depth:\n", f"THINK Depth: {depth}\n", 1))
        rc, out, _ = bash(solo, ".gtt/scripts/gtt-project.sh", "think", "--json")
        check(rc == 0 and json.loads(out)["selected"] == depth, f"{depth}: selectable with no design document, recorded in the questionnaire")
    before, after = qtext.replace("THINK Depth:\n", "THINK Depth: DEEP\n", 1).split("### Escalation log", 1)
    write(qpath, before + "### Escalation log" + after.replace("|---|---|---|---|\n", "|---|---|---|---|\n| STANDARD | DEEP | several integrations |  |\n", 1))
    rc, out, _ = bash(solo, ".gtt/scripts/gtt-project.sh", "think", "--json")
    check(rc == 1, "in the questionnaire too, a depth raised without the human's decision fails")

    for number, (label, mutate, needle) in enumerate((
            ("a contract in which depth lowers the floor", lambda d: d.update(floor_varies_with_depth=True), "floor must not vary with depth"),
            ("a contract with automatic escalation", lambda d: d["escalation"].update(automatic=True), "must not be automatic"),
            ("a contract missing a depth", lambda d: d["depths"].pop("DEEP"), "exactly QUICK, STANDARD and DEEP"),
            ("a contract in which the ADE selects the depth", lambda d: d["selection"].update(decided_by="the ADE"), "the human selects the depth"))):
        q = fresh(project, tmp, f"think-{number}")
        broken = read_json(os.path.join(q, ".gtt/contract/elicitation.json"))
        mutate(broken["think_depth"])
        save_json(os.path.join(q, ".gtt/contract/elicitation.json"), broken)
        rc, out, err = bash(q, ".gtt/scripts/gtt-check-contract.sh")
        check(rc == 1 and needle in out + err, f"{label} fails the contract check", (out + err)[-200:])


METHOD_ARCH = """# architecture

> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v2.1.md

## Architectural style

Vertical Slice, started with a Walking Skeleton: each feature lives in src/features, what slices share in src/shared.

```gtt-method
{lock}
```

## Modules and boundaries

| Module | Responsibility | May depend on | Must not depend on |
|---|---|---|---|
| src/features/* | one slice each | src/shared | another slice |

decided 1
decided 2
decided 3
decided 4
decided 5
"""

METHOD_STACK = """# stack

> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v2.1.md

## 1. Stack at a glance

| Layer | Technology | Version | Locked by |
|---|---|---|---|
| Language | Python | 3.12 | ADR-001 |
| Development method | {tech} | 1 | {locked} |

## 5. Dependency rules

| Module | May depend on | Must not depend on | Rule |
|---|---|---|---|
{rules}

## 6. Map change log

| Date | ADR or CHANGE | What changed |
|---|---|---|
| 2026-10-26 | ADR-002 | Development method: Vertical Slice with a Walking Skeleton |

## 8. Gap register

```gtt-gaps
{gaps}
```

decided 1
decided 2
decided 3
"""

VS_LOCK = "style: vertical-slice\nstart: walking-skeleton\nstatus: ratified\nlocked_by: ADR-002\nverification: partial"
VS_RULES = ("| src/features/* | src/shared/** | src/features/* (another slice) | VS-1 |\n"
            "| src/shared/** | - | src/features/** | VS-2 |")
OPEN_LOCK = "style: OPEN\nstart: OPEN\nstatus: open\nlocked_by: OPEN\nverification: declared-only\ngap: GAP-001"
OPEN_GAP = "OPEN | GAP-001 | Development method | scope: how the Epics are cut | affects: architecture.md, backlog.md"


def method_backlog(second_title="Checkout", first_kind="skeleton"):
    return ("# Project Backlog\n\n> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v2.1.md\n\n"
            "## Epics\n\n### EPIC-001 — Walking skeleton\n\n**Status:** Proposed\n**Goal:** one order end to end\n"
            f"**Kind:** {first_kind}\n\n### EPIC-002 — {second_title}\n\n**Status:** Proposed\n**Goal:** customers pay\n**Kind:** slice\n")


def method_project(project, tmp, name, lock=VS_LOCK, tech="vertical-slice, walking-skeleton", locked="ADR-002", rules=VS_RULES,
                   gaps="", adr=True, backlog=None):
    """A disposable, freezable project that declares a development method."""
    p = fresh(project, tmp, name)
    for doc in ("solution-vision", "principles", "constraints", "glossary"):
        write(os.path.join(p, "gtt-domain", "context", doc + ".md"), f"# {doc}\n\n" + "".join(f"decided {i}\n" for i in range(8)))
    write(os.path.join(p, "gtt-domain", "context", "architecture.md"), METHOD_ARCH.replace("{lock}", lock))
    write(os.path.join(p, "gtt-domain", "context", "stack.md"),
          METHOD_STACK.replace("{tech}", tech).replace("{locked}", locked).replace("{rules}", rules).replace("{gaps}", gaps))
    if adr:
        write(os.path.join(p, "gtt-domain", "adr", "ADR-002-development-method.md"),
              "# ADR-002 — Development method: Vertical Slice\n\n- Status: Accepted\n- Date: 2026-10-26\n- Approved by: t\n\n## Decision\n\nVertical Slice.\n")
    write(os.path.join(p, "gtt-domain", "backlog.md"), backlog if backlog is not None else method_backlog())
    git(p, "init", "-q")
    git(p, "config", "user.email", "t@example.org")
    git(p, "config", "user.name", "t")
    commit(p, "base")
    return p


def method_governance(project, tmp):
    print("[method] the questionnaire's options and texts come from the Method Packs; nothing is applied by default")
    p = fresh(project, tmp, "method-catalog")
    rc, out, err = bash(p, ".gtt/scripts/gtt-method.sh", "catalog")
    check(rc == 0, "the shipped Method Packs are well formed", out + err)
    rc, env, _ = op(p, "method.list", lang="es")
    catalog = data(env) or {}
    questions = {q["id"]: q for q in catalog.get("questions", [])}
    dev, start = questions.get("development", {}), questions.get("start", {})
    pack = open(os.path.join(p, ".gtt", "methods", "vertical-slice.md"), encoding="utf-8").read()
    first_line = pack.split("## Qué es\n\n", 1)[1].split("\n", 1)[0].strip()
    vs = next((o for o in dev.get("options", []) if o["id"] == "vertical-slice"), {})
    check(rc == 0 and list(questions) == ["development", "start"] and dev.get("multiple") is True and start.get("multiple") is False,
          "two questions, in order: how to organise the development (combinable), then how to start", str(catalog)[:300])
    check(vs.get("recommended") is True and vs.get("what_it_is", "").startswith(first_line) and vs.get("fits_when")
          and {o["id"] for o in dev.get("options", [])} == {"vertical-slice", "layered", "ddd", "hexagonal", "event-first"},
          "the options of question 1 and their texts are the packs' own, the recommended one marked", str(vs)[:300])
    check([e["id"] for e in dev.get("extra_options", [])] == ["help"] and [e["id"] for e in start.get("extra_options", [])] == ["direct"]
          and [o["id"] for o in start.get("options", [])] == ["walking-skeleton"] and start["options"][0]["recommended"] is True,
          "question 1 offers 'help me choose', question 2 'straight to the main functionality' and the Walking Skeleton (recommended)")
    shutil.copy(os.path.join(p, ".gtt", "methods", "event-first.md"), os.path.join(p, ".gtt", "methods", "cell-based.md"))
    cell = os.path.join(p, ".gtt", "methods", "cell-based.md")
    text = open(cell, encoding="utf-8").read().replace("id: event-first", "id: cell-based").replace("name: Event-First", "name: Cell-Based")
    write(cell, re.sub(r"EF-(\d)", r"CB-\1", text))
    rc, env, _ = op(p, "method.list", lang="en")
    names = [o["name"] for q in (data(env) or {}).get("questions", []) for o in q["options"]]
    check(rc == 0 and "Cell-Based" in names and bash(p, ".gtt/scripts/gtt-method.sh", "catalog")[0] == 0,
          "a new pack appears in the questionnaire without touching any code", str(names))
    lay = os.path.join(p, ".gtt", "methods", "layered.md")
    write(lay, open(lay, encoding="utf-8").read().replace("incompatible_with: [vertical-slice, hexagonal]", "incompatible_with: [hexagonal]"))
    rc, out, err = bash(p, ".gtt/scripts/gtt-method.sh", "catalog")
    check(rc == 1 and "not symmetric" in err, "an incompatibility declared on one side only fails the catalog check", out + err)

    print("[method] the setup answer: combinations, incompatibilities, help me choose")
    p = fresh(project, tmp, "method-select")
    state = os.path.join(p, ".gtt", "development-method.json")
    rc, env, _ = op(p, "method.select", style="ddd,vertical-slice", start="walking-skeleton")
    check(rc == 0 and not os.path.exists(state), "recording the answer is a dry run without apply")
    rc, env, _ = op(p, "method.select", style="ddd,vertical-slice", start="walking-skeleton", apply=True)
    saved = read_json(state) if os.path.isfile(state) else {}
    check(rc == 0 and saved.get("style") == ["ddd", "vertical-slice"] and saved.get("start") == "walking-skeleton",
          "DDD with Vertical Slice is a valid combination and is recorded", str(env)[:300])
    rc, out, err = bash(p, ".gtt/scripts/gtt-method.sh", "select", "--style", "vertical-slice,layered", "--apply")
    check(rc == 1 and "incompatible" in err and read_json(state).get("style") == ["ddd", "vertical-slice"],
          "an incompatible combination is refused and nothing is written", out + err)
    rc, out, err = bash(p, ".gtt/scripts/gtt-method.sh", "select", "--style", "help", "--start", "help", "--apply")
    saved = read_json(state)
    check(rc == 0 and saved["style"] == "OPEN" and saved["start"] == "OPEN" and "[PROPUESTA]" in out,
          "'help me choose' decides nothing: the method stays OPEN for THINK to propose", out + err)
    p2 = fresh(project, tmp, "method-none")
    rc, env, _ = op(p2, "method.get")
    got = data(env) or {}
    check(rc == 0 and got.get("in_force", {}).get("status") == "not declared" and got["in_force"]["style"] == "OPEN"
          and not os.path.exists(os.path.join(p2, ".gtt", "development-method.json")),
          "without an explicit answer nothing is recorded and the method is OPEN - the recommended pack is never applied")

    print("[method] THINK designs with the chosen method")
    p = fresh(project, tmp, "method-design")
    write(os.path.join(p, "gtt-domain", "backlog.md"), method_backlog())
    bash(p, ".gtt/scripts/gtt-method.sh", "select", "--style", "vertical-slice", "--start", "walking-skeleton", "--apply")
    rc1, out1, _ = bash(p, ".gtt/scripts/gtt-design.sh", "scaffold", "EPIC-001", "--apply")
    rc2, out2, _ = bash(p, ".gtt/scripts/gtt-design.sh", "scaffold", "EPIC-002", "--apply")
    d1 = open(os.path.join(p, "gtt-domain", "context", "design", "EPIC-001.md"), encoding="utf-8").read()
    d2 = open(os.path.join(p, "gtt-domain", "context", "design", "EPIC-002.md"), encoding="utf-8").read()
    check(rc1 == rc2 == 0 and "### S-1" in d2 and "**Caso de uso:**" in d2 and "**Fuera de este slice:**" in d2
          and d2.index("**Source sections:**") < d2.index("### S-1") < d2.index("## 2. Data"),
          "the scaffold puts the Vertical Slice template (one S-n per slice) into section 1 of each design", out2)
    check("### Walking skeleton" in d1 and "### Walking skeleton" not in d2 and all(f"## {n}." in d2 for n in range(1, 9)),
          "the Walking Skeleton template goes only to the first Epic, and the eight sections stay", out1)
    write(os.path.join(p, "gtt-domain", "context", "design", "EPIC-002.md"), d2.replace("- **Datos que toca:**", "- **Data:**"))
    rc, out, err = bash(p, ".gtt/scripts/gtt-method.sh", "check")
    check(rc == 0 and "S-1 lacks `- **Datos que toca:**`" in out and "(draft)" in out,
          "a slice without one of its fields is reported (a draft warns)", out + err)
    p3 = fresh(project, tmp, "method-design-open")
    write(os.path.join(p3, "gtt-domain", "backlog.md"), method_backlog())
    bash(p3, ".gtt/scripts/gtt-method.sh", "select", "--style", "help", "--apply")
    rc, out, _ = bash(p3, ".gtt/scripts/gtt-design.sh", "scaffold", "EPIC-002", "--apply")
    d3 = open(os.path.join(p3, "gtt-domain", "context", "design", "EPIC-002.md"), encoding="utf-8").read()
    check(rc == 0 and "### S-1" not in d3 and "OPEN" in out and "[PROPUESTA]" in out,
          "with the method OPEN no template is applied, and THINK is told to propose first", out)

    print("[method] the freeze ratifies the Method Lock, and refuses what contradicts it")
    p = method_project(project, tmp, "method-ok")
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh")
    check(rc == 0, "a Vertical Slice + Walking Skeleton project with its lock, ADR, map rows and backlog freezes", (out + err)[-600:])
    rc, env, _ = op(p, "method.rules")
    rules = {r["id"]: r for r in (data(env) or {}).get("rules", [])}
    check(rc == 0 and rules.get("VS-1", {}).get("materialized", [{}])[0].get("module") == "src/features/*"
          and rules["VS-1"]["check"] == "dependency" and rules.get("VS-3", {}).get("check") == "audit",
          "the neutral rules and their real paths are data for a language adapter", str(rules)[:300])
    rc, out, err = bash(p, ".gtt/scripts/gtt-method.sh", "select", "--style", "ddd", "--apply")
    check(rc == 1 and "change request" in err and not os.path.exists(os.path.join(p, ".gtt", "development-method.json")),
          "after the freeze the method is not asked again: a change goes through a change request", out + err)
    rc, env, _ = op(p, "method.get")
    got = data(env) or {}
    check(got.get("frozen") is True and got["lock"]["locked_by"] == "ADR-002" and got["in_force"]["status"] == "ratified",
          "the method in force, its status and the ADR that locks it are readable", str(got)[:300])
    ops = read_json(os.path.join(p, ".gtt", "contract", "operations.json"))["operations"]
    check(not [o for o, spec in ops.items() if o.startswith("method.") and spec["mutates"] and o != "method.select"],
          "no operation changes a ratified method (select is the only writer, and it refuses after the freeze)")

    p = method_project(project, tmp, "method-layer", backlog=method_backlog(second_title="API REST"))
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh")
    check(rc == 1 and "EPIC-002" in err and "technical layer" in err and not os.path.exists(os.path.join(p, "gtt-domain", ".frozen")),
          "the freeze fails when an Epic is cut by layer in a Vertical Slice project", (out + err)[-600:])
    p = method_project(project, tmp, "method-noskel", backlog=method_backlog(first_kind="slice"))
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh")
    check(rc == 1 and "EPIC-001" in err and "skeleton" in err, "the freeze fails when the first Epic is not the skeleton", (out + err)[-600:])
    p = method_project(project, tmp, "method-noadr", adr=False)
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh")
    check(rc == 1 and "ADR-002 does not exist" in err, "the freeze fails when the ADR the method requires is missing", (out + err)[-600:])
    p = method_project(project, tmp, "method-norule", rules="| src/features/* | src/shared/** | src/features/* | VS-1 |")
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh")
    check(rc == 1 and "VS-2" in err and "section 5" in err, "the freeze fails when a rule of the method is not in the map", (out + err)[-600:])
    p = method_project(project, tmp, "method-incompat", lock=VS_LOCK.replace("style: vertical-slice", "style: vertical-slice, layered"),
                       tech="vertical-slice, layered, walking-skeleton")
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh")
    check(rc == 1 and "incompatible" in err, "the freeze fails on an incompatible combination", (out + err)[-600:])
    p = method_project(project, tmp, "method-level", lock=VS_LOCK.replace("verification: partial", "verification: verified"))
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh")
    check(rc == 1 and "weakest" in err, "a lock that claims more verification than its packs have fails", (out + err)[-600:])

    p = method_project(project, tmp, "method-open", lock=OPEN_LOCK, tech="", locked="OPEN", rules="| | | | |", gaps=OPEN_GAP, adr=False,
                       backlog=method_backlog(second_title="API REST", first_kind="slice"))
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh")
    check(rc == 0, "an OPEN method, typed by its gap and shown as OPEN in stack.md, does not block the freeze", (out + err)[-600:])
    p = method_project(project, tmp, "method-open-hidden", lock=OPEN_LOCK, tech="", locked="", rules="| | | | |", gaps=OPEN_GAP, adr=False)
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh")
    check(rc == 1 and "never an empty cell" in err, "an OPEN method left empty under Locked by fails: it must be visible", (out + err)[-600:])
    p = method_project(project, tmp, "method-open-untyped", lock=OPEN_LOCK, tech="", locked="OPEN", rules="| | | | |", gaps="", adr=False)
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh")
    check(rc == 1 and "GAP-001 is not an OPEN gap" in err, "an OPEN method without its gap fails: it must be typed", (out + err)[-600:])
    p = method_project(project, tmp, "method-answered")
    write(os.path.join(p, "gtt-domain", "context", "architecture.md"), METHOD_ARCH.replace("```gtt-method\n{lock}\n```\n", ""))
    bash(p, ".gtt/scripts/gtt-method.sh", "select", "--style", "vertical-slice", "--start", "walking-skeleton", "--apply")
    rc, out, err = bash(p, ".gtt/scripts/gtt-freeze.sh")
    check(rc == 1 and "no Method Lock" in err, "a method answered at setup that never reached the Method Lock fails the freeze", (out + err)[-600:])


def change_flow(project, tmp):
    print("[change] a request is an IDEA of the inbox: the agent triages it, never applies it")
    p = fresh(project, tmp, "change-flow")
    check(not os.path.exists(os.path.join(p, "gtt-domain", "change-request.md")), "there is no change-request.md desk any more")
    before = tree_hash(p)
    rc, env, _ = op(p, "change.request", change="Move sessions to Redis", reason="Horizontal scaling")
    check(rc == 4, "writing a change request is the human's act (confirmed_by_human)")
    rc, env, _ = op(p, "change.request", change="Move sessions to Redis", reason="Horizontal scaling", confirmed_by_human=True)
    check(rc == 0 and tree_hash(p) == before, "it is a dry run without apply")
    rc, env, _ = op(p, "change.request", change="Move sessions to Redis", reason="Horizontal scaling", priority="high", apply=True, confirmed_by_human=True)
    idea = os.path.join(p, "docs", "ideas", "IDEA-001.md")
    body = open(idea, encoding="utf-8").read() if os.path.isfile(idea) else ""
    check(rc == 0 and "Change: Move sessions to Redis" in body and "Priority: high" in body and re.search(r"(Now|Ahora): (yes|sí)", body),
          "the request is an IDEA with its fields, written with --now", body[:300] + env.get("stderr", ""))
    nxt = data(op(p, "session.next-action")[1]) or {}
    check((nxt.get("next_action") or {}).get("kind") == "inbox" and "IDEA-001" in nxt["next_action"]["text"]
          and "decides nothing" in nxt["next_action"]["text"], "the session's next action tells the agent to triage it", str(nxt)[:300])
    session = bash(p, ".gtt/scripts/gtt-status.sh")
    check("IDEA-001" in open(os.path.join(p, "gtt-domain", "session.md"), encoding="utf-8").read(), "the next action reaches the session context")
    rc, out, err = bash(p, ".gtt/scripts/gtt-change.sh", "request", "--change", "Another", "--reason", "x", "--apply")
    check(rc == 0 and os.path.isfile(os.path.join(p, "docs", "ideas", "IDEA-002.md")), "two requests can wait at once: nothing is overwritten", out + err)
    write(os.path.join(p, "gtt-domain", "proposals", "PROPOSAL-redis.md"),
          "# PROPOSAL - Redis sessions\n\n> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v2.1.md\n\nRequest: CR-20261001-101500\n")
    listed = {i["name"]: i for i in (data(op(p, "proposal.list")[1]) or {}).get("proposals", [])}
    check(listed.get("PROPOSAL-redis.md", {}).get("request") == "CR-20261001-101500" and listed["PROPOSAL-redis.md"]["kind"] == "proposal",
          "the proposals are listed with their kind and the request they cite", str(listed)[:300])
    rc, env, _ = op(p, "proposal.withdraw", proposal="PROPOSAL-redis.md", apply=True, confirmed_by_human=True)
    archived = glob.glob(os.path.join(p, "gtt-domain", "proposals", "withdrawn", "*PROPOSAL-redis.md"))
    check(rc == 0 and archived and not os.path.exists(os.path.join(p, "gtt-domain", "proposals", "PROPOSAL-redis.md"))
          and "Withdrawn:" in open(archived[0], encoding="utf-8").read(), "a withdrawn proposal is archived, never deleted")

    print("[change] one step back: the last promotion is undone, and a frozen one is re-frozen - never unfrozen")
    def change_log(q):
        shutil.rmtree(os.path.join(q, ".gtt", "local", "promote-backup"), ignore_errors=True)   # the maintainers' own, never shipped
        with open(os.path.join(q, "gtt-domain", "context", "stack.md"), "a", encoding="utf-8") as handle:
            handle.write("\n## 6. Map change log\n\n| Date | ADR or CHANGE | What changed |\n|---|---|---|\n| | | |\n")
    p, rc, _ = frozen_project(project, tmp, "change-undo", before_freeze=change_log)
    marker = os.path.join(p, "gtt-domain", ".frozen")
    glossary = os.path.join(p, "gtt-domain", "context", "glossary.md")
    original = open(glossary, encoding="utf-8").read()
    write(os.path.join(p, "new-glossary.md"), original + "decided term\n")
    bash(p, ".gtt/scripts/gtt-stage.sh", "term", "--reason", "a glossary term", "--origin", accepted_prop(p, "spec", "term"), "new-glossary.md=gtt-domain/context/glossary.md")
    rc, env, _ = op(p, "promotion.apply", set="term", confirmed_by_human=True)
    check(rc == 0 and open(glossary, encoding="utf-8").read() == original and "dry run" in env.get("stdout", ""),
          "promoting through the contract is a dry run that shows the diff until the human confirms", env.get("stdout", "")[-300:])
    rc, env, _ = op(p, "promotion.apply", set="term", apply=True, confirmed_by_human=True)
    promoted_digest = open(marker, encoding="utf-8").read()
    check("decided term" in open(glossary, encoding="utf-8").read() and "# earlier freezes" in promoted_digest,
          "the confirmed promotion applies and records a new freeze", env.get("stdout", "")[-400:] + env.get("stderr", "")[-400:])
    last = data(op(p, "promotion.last")[1]) or {}
    check(last.get("undoable") is True and last["promotion"]["froze"] is True, "the last promotion can be undone", str(last)[:300])
    rc, env, _ = op(p, "promotion.undo", apply=True, confirmed_by_human=True)
    after = open(marker, encoding="utf-8").read()
    check(rc == 0 and open(glossary, encoding="utf-8").read() == original and after != promoted_digest and after.count("|") > promoted_digest.count("|"),
          "undo puts the file back and records a new freeze over the earlier state; the history keeps every baseline",
          env.get("stdout", "")[-300:] + env.get("stderr", "")[-300:])
    check(os.path.isfile(marker), "there is still no unfreeze: the project stays frozen")
    write(os.path.join(p, "new-glossary.md"), original + "second\n")
    bash(p, ".gtt/scripts/gtt-stage.sh", "term2", "--reason", "another term", "--origin", accepted_prop(p, "spec", "term2"), "new-glossary.md=gtt-domain/context/glossary.md")
    op(p, "promotion.apply", set="term2", apply=True, confirmed_by_human=True)
    with open(glossary, "a", encoding="utf-8") as handle:
        handle.write("edited later\n")
    rc, env, _ = op(p, "promotion.undo", apply=True, confirmed_by_human=True)
    check(rc == 1 and "changed after the promotion" in env.get("stderr", "") and "edited later" in open(glossary, encoding="utf-8").read(),
          "a promotion whose files were edited afterwards is not undone: that would discard the edit", env.get("stderr", "")[-300:])

    print("[change] a promotion that adds an ADR is undone too, and no freeze leaves a STOP behind for what it ratified")
    q, rc, _ = frozen_project(project, tmp, "change-undo-adr", RULES, before_freeze=change_log)
    ledger_path = os.path.join(q, "gtt-domain", "governance-backlog.json")
    stops = lambda: [i["id"] for i in (read_json(ledger_path) or {}).get("items", []) if i.get("status") == "open" and i.get("level") == "BLOCKING"]
    canon = "> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md"
    write(os.path.join(q, "gtt-domain", "proposals", "ADR-DRAFT-cache.md"),
          f"# ADR-002 — A session cache\n\n{canon}\n\n- Status: Accepted\n\n## Context\n\nx\n\n## Decision\n\ny\n")
    q_glossary = os.path.join(q, "gtt-domain", "context", "glossary.md")
    q_original = open(q_glossary, encoding="utf-8").read()
    write(os.path.join(q, "gtt-domain", "proposals", "glossary-cache.md"), q_original + "cache: the session cache\n")
    bash(q, ".gtt/scripts/gtt-index.sh")
    bash(q, ".gtt/scripts/gtt-stage.sh", "cache", "--reason", "a session cache", "--origin", accepted_prop(q, "arch", "cache"),
         "gtt-domain/proposals/ADR-DRAFT-cache.md=gtt-domain/adr/ADR-002-cache.md", "gtt-domain/proposals/glossary-cache.md=gtt-domain/context/glossary.md")
    rc, env, _ = op(q, "promotion.apply", set="cache", apply=True, confirmed_by_human=True)
    adr = os.path.join(q, "gtt-domain", "adr", "ADR-002-cache.md")
    check(rc == 0 and os.path.isfile(adr) and not stops(), "the ADR promotion applies, and the backlog holds no STOP for it",
          env.get("stderr", "")[-400:] + str(stops()))
    rc, env, _ = op(q, "promotion.undo", apply=True, confirmed_by_human=True)
    check(rc == 0 and not os.path.exists(adr) and open(q_glossary, encoding="utf-8").read() == q_original and not stops()
          and bash(q, ".gtt/scripts/gtt-check-integrity.sh")[0] == 0,
          "undo removes the ADR and its identity, re-freezes, and leaves the project valid with no STOP",
          env.get("stdout", "")[-300:] + env.get("stderr", "")[-600:])

    print("[status] status observes now, in memory: what the shell did is counted, and the backlog is not written")
    write(os.path.join(q, "infra", "main.tf"), "resource {}\n")
    before = open(ledger_path, encoding="utf-8").read() if os.path.isfile(ledger_path) else None
    rc, out, err = bash(q, ".gtt/scripts/gtt-project.sh", "status", "--json")
    seen = json.loads(out)["governance"]["observations"] if rc == 0 else {}
    after = open(ledger_path, encoding="utf-8").read() if os.path.isfile(ledger_path) else None
    check(seen.get("warning", 0) >= 1 and before == after, "a new path under infra/ is counted by status without touching the backlog", str(seen) + err[-200:])


def delivery_planning(project, tmp):
    print("[delivery] who builds, the plan against the time, the freeze rules, the log and the signals")
    p = fresh(project, tmp, "dlv")
    backlog = os.path.join(p, "gtt-domain", "backlog.md")
    D = ".gtt/scripts/gtt-delivery.sh"

    def run(*args, now="2026-10-31T10:00:00Z"):
        proc = subprocess.run(["bash", D, *args], cwd=p, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env=dict(os.environ, GTT_NOW=now))
        return proc.returncode, proc.stdout + proc.stderr

    def profile(name):
        save_json(os.path.join(p, ".gtt", "methodology.json"), {"schema": 1, "profile": name, "language": "en"})

    def epics(body):
        write(backlog, "# Project Backlog\n\n" + body)

    epic = "### EPIC-{n}\n**Status:** Planned\n**Goal:** g\n**Approved:** ana - 2026-10-30\n{fields}\n\n"
    rc, out = run("check", "--pre-freeze")
    check(rc == 0 and "no delivery planning declared" in out, "a project that never declared delivery planning is not obstructed", out[-200:])

    rc, out = run("select", "--who", "robots")
    check(rc == 1 and not os.path.exists(os.path.join(p, ".gtt", "delivery.json")), "an unknown answer is refused and nothing is written", out[-200:])
    rc, out = run("select", "--who", "solo-multi", "--lanes", "3", "--horizon", "days", "--by", "ana")
    check(rc == 0 and "dry run" in out and not os.path.exists(os.path.join(p, ".gtt", "delivery.json")), "select is a dry run without --apply", out[-200:])
    rc, out = run("select", "--who", "solo-multi", "--lanes", "3", "--horizon", "days", "--by", "ana", "--apply")
    state = read_json(os.path.join(p, ".gtt", "delivery.json"))
    check(rc == 0 and state["who"] == "solo-multi" and state["lanes"] == 3 and state["deadline"] == "2026-11-03" and state["priority"] == "OPEN",
          "the answers are recorded, the deadline is computed and an unanswered question stays OPEN", str(state))
    check(run("select", "--horizon", "month", "--apply")[0] == 0, "delivery answers can change at any time (operation, not architecture)")
    run("select", "--horizon", "days", "--apply")

    epics(epic.format(n="001", fields="**Estimate:** 14h + 2 decisions\n**Lane:** a\n**Touches:** src/auth\n**Build:** integrate (ADR-099)") +
          epic.format(n="002", fields="**Estimate:** 6h\n**Lane:** b\n**Touches:** src/auth/session\n**Budget:** ok"))
    profile("light")
    rc, out = run("check", "--pre-freeze")
    check(rc == 0 and "WARN" in out and "over the 8h cap" in out, "criterion 3, Light: an Epic of 14 h over a cap of 8 h only warns", out[-300:])
    profile("medium")
    rc, out = run("check", "--pre-freeze")
    check(rc == 1 and "EPIC-001 is 14h" in out, "criterion 3, Medium: the freeze fails until Budget holds a decision", out[-300:])
    check("ADR-099" in out and "does not exist" in out, "criterion 5: Build integrate (ADR-099) without the ADR fails", out[-300:])
    check(rc == 1 and "WARN" in out and "src/auth/session" in out, "Medium only warns about fronts that touch the same path", out[-400:])
    profile("hard")
    rc, out = run("check", "--pre-freeze")
    check(rc == 1 and "FAIL" in out and "EPIC-001 and EPIC-002" in out and "src/auth/session" in out,
          "criterion 4, Hard: fronts with crossed Touches fail, naming both Epics and the path", out[-400:])
    ok = epic.format(n="001", fields="**Estimate:** 14h\n**Lane:** a\n**Touches:** src/auth\n**Budget:** over - accepted: auth is core - ana - 2026-10-31") + \
        epic.format(n="002", fields="**Estimate:** 6h\n**Lane:** b\n**Touches:** src/billing\n**Depends on:** EPIC-001")
    epics(ok)
    rc, out = run("check", "--pre-freeze")
    check(rc == 0, "a decision in Budget, separate Touches and no purchase pass even in Hard", out[-300:])
    write(os.path.join(p, "gtt-domain", "context", "notes.md"), "see [FUENTE: https://example.com/pricing, consultado 2026-06-01]\n")
    profile("medium")
    rc, out = run("check", "--pre-freeze")
    check(rc == 0 and "WARN" in out and "verify it again" in out, "criterion 6, Medium: an external source over 90 days old warns", out[-300:])
    profile("hard")
    rc, out = run("check", "--pre-freeze")
    check(rc == 1 and "verify it again" in out, "criterion 6, Hard: the same source fails", out[-300:])
    os.remove(os.path.join(p, "gtt-domain", "context", "notes.md"))
    freeze = open(os.path.join(p, ".gtt", "scripts", "gtt-freeze.sh"), encoding="utf-8").read()
    validate = open(os.path.join(p, ".gtt", "scripts", "gtt-validate.sh"), encoding="utf-8").read()
    check("gtt-delivery.sh\" check --pre-freeze" in freeze and "gtt-delivery.sh check" in validate, "the freeze and the validation run the delivery check")

    profile("medium")
    story = ("### EPIC-001\n**Status:** In Progress\n**Goal:** g\n**Approved:** ana - 2026-10-30\n**Estimate:** 3h\n**Lane:** a\n\n"
             "##### STORY-001 - one\n- **Status:** {a}\n- **Estimate:** 1h\n\n##### STORY-002 - two\n- **Status:** {b}\n- **Estimate:** 1h\n"
             "- **Owner:** human\n\n##### STORY-003 - three\n- **Status:** {c}\n- **Estimate:** 1h\n")
    epics(story.format(a="Planned", b="Planned", c="Planned"))
    log = os.path.join(p, "gtt-domain", "delivery-log.jsonl")
    hook = lambda tool, path, now: subprocess.run([sys.executable, os.path.join(p, ".claude", "hooks", "delivery-log.py")], cwd=p, input=json.dumps(
        {"tool_name": tool, "tool_input": {"file_path": path}}), capture_output=True, text=True, env=dict(os.environ, GTT_NOW=now)).returncode
    check(hook("Write", "gtt-domain/backlog.md", "2026-10-31T08:00:00Z") == 0, "the PostToolUse hook runs and never fails the tool")
    before = len(open(log, encoding="utf-8").read().splitlines())
    check(hook("Write", "src/app.py", "2026-10-31T08:30:00Z") == 0 and len(open(log, encoding="utf-8").read().splitlines()) == before,
          "a write to another file records nothing")
    epics(story.format(a="In Progress", b="Planned", c="Planned"))
    hook("Edit", "gtt-domain/backlog.md", "2026-10-31T09:00:00Z")
    epics(story.format(a="Done", b="Planned", c="Planned"))
    hook("Edit", "gtt-domain/backlog.md", "2026-10-31T09:30:00Z")
    lines = [json.loads(l) for l in open(log, encoding="utf-8").read().splitlines()]
    mine = [l for l in lines if l["id"] == "STORY-001"]
    check([l["to"] for l in mine] == ["Planned", "In Progress", "Done"] and mine[1]["t"] == "2026-10-31T09:00:00Z" and mine[2]["t"] == "2026-10-31T09:30:00Z",
          "criterion 7: In Progress and then Done leave two timed lines without the agent intervening", str(mine))
    rc, out = run("log")
    check(rc == 0 and len(open(log, encoding="utf-8").read().splitlines()) == len(lines), "running the log again adds nothing")

    rc, out = run("report", "--json", now="2026-10-31T09:45:00Z")
    rep = json.loads(out)
    check(rep["uncalibrated"] is True and rep["calibration"]["measured"] == 1, "criterion 9: fewer than 3 Stories measured says uncalibrated: true", out[:300])
    check(rep["epics"][0]["percent"] == 33 and rep["epics"][0]["real_h"] == 0.5, "criterion 9: percent per Epic and real hours come from the log", str(rep["epics"]))
    epics(story.format(a="Done", b="Planned", c="In Progress"))
    hook("Edit", "gtt-domain/backlog.md", "2026-10-31T10:00:00Z")
    rep = json.loads(run("report", "--json", now="2026-10-31T12:30:00Z")[1])
    over = [s for s in rep["signals"] if s["rule"] == "DLV-STORY-OVER"]
    check(len(over) == 1 and over[0]["artifact"] == "STORY-003", "criterion 8: a Story of 1 h In Progress for 2.5 h raises DLV-STORY-OVER", str(rep["signals"]))
    observe = lambda now: subprocess.run([sys.executable, "-c", "import sys,json;sys.path.insert(0,'.gtt/scripts');import gtt_observe;"
                                          "print(json.dumps([s['fingerprint'] for s in gtt_observe.observe_delivery({}) if s['rule']=='DLV-STORY-OVER']))"],
                                          cwd=p, capture_output=True, text=True, env=dict(os.environ, GTT_NOW=now)).stdout.strip()
    check(observe("2026-10-31T12:30:00Z") == observe("2026-10-31T14:00:00Z") != "[]", "the signal keeps one identity over time, so the ledger records it once")
    waits = json.loads(run("report", "--json", now="2026-11-02T10:00:00Z")[1])["signals"]
    check(any(s["rule"] == "DLV-HUMAN-WAIT" and s["artifact"] == "STORY-002" for s in waits), "an action for the human waiting more than 24 h raises DLV-HUMAN-WAIT")

    rc, out = run("plan", "--lanes", "--json")
    lanes = json.loads(out)["lanes"]
    before_tree = tree_hash(p)
    epics(epic.format(n="001", fields="**Estimate:** 4h\n**Lane:** a\n**Touches:** src/a") + epic.format(n="002", fields="**Estimate:** 4h\n**Lane:** b\n**Touches:** src/b") +
          epic.format(n="003", fields="**Estimate:** 4h\n**Lane:** c\n**Touches:** src/c"))
    before_tree = tree_hash(p)
    rc, out = run("plan", "--lanes")
    check(rc == 0 and out.count("git worktree add") == 3 and tree_hash(p) == before_tree, "criterion 10: three fronts print three summaries and worktree commands, creating nothing", out[-300:])
    session = bash(p, ".gtt/scripts/gtt-status.sh")[1]
    check("## Delivery" in session and "forecast:" in session, "criterion 11: session.md has the Delivery section", session[-400:])

    p2 = fresh(project, tmp, "dlv2")
    write(os.path.join(p2, "gtt-domain", "backlog.md"), open(backlog, encoding="utf-8").read())
    p3 = fresh(project, tmp, "dlv3")
    write(os.path.join(p3, "gtt-domain", "context", "design", "EPIC-900.md"), "# EPIC-900\n\n- **R-1** rule\n- **E-3** example\n")
    write(os.path.join(p3, "gtt-domain", "backlog.md"), "# Project Backlog\n\n### EPIC-900 - Docs\n**Status:** Planned\n**Goal:** g\n**Approved:** ana - 2026-10-30\n"
          "**Design:** gtt-domain/context/design/EPIC-900.md\n\n##### STORY-901 - content\n- **Status:** In Progress\n- **Implements:** design/EPIC-900#R-1\n"
          "- **Context:** a line without any anchor\n- **Done when:** E-3 \u00b7 run: python3 tools/audit.py\n")
    rc, out, err = bash(p3, ".gtt/scripts/gtt-check-backlog.sh")
    check(rc == 0 and "FAILED" not in out + err, "criterion 12: `run: <command>` is evidence and a Context line without an anchor says nothing", (out + err)[-300:])
    write(os.path.join(p3, "gtt-domain", "backlog.md"), open(os.path.join(p3, "gtt-domain", "backlog.md"), encoding="utf-8").read().replace("#R-1", "#R-9"))
    check(bash(p3, ".gtt/scripts/gtt-check-backlog.sh")[0] == 1, "an Implements pointing at an anchor that does not exist still fails")
    # Real case: a Story under one Epic builds parts of two designs and its example belongs to the second.
    write(os.path.join(p3, "gtt-domain", "context", "design", "EPIC-901.md"), "# EPIC-901\n\n- **R-4** other rule\n- **E-5** other example\n")
    cross = ("# Project Backlog\n\n### EPIC-900 - Docs\n**Status:** Planned\n**Goal:** g\n**Approved:** ana - 2026-10-30\n"
             "**Design:** gtt-domain/context/design/EPIC-900.md\n\n##### STORY-901 - content\n- **Status:** In Progress\n"
             "- **Implements:** design/EPIC-900#R-1 \u00b7 design/EPIC-901#R-4\n- **Done when:** design/EPIC-901 E-5 passes \u00b7 run: python3 tools/audit.py\n")
    write(os.path.join(p3, "gtt-domain", "backlog.md"), cross)
    rc, out, err = bash(p3, ".gtt/scripts/gtt-check-backlog.sh")
    check(rc == 0, "a Story that builds parts of two designs may take its example from the second", (out + err)[-300:])
    write(os.path.join(p3, "gtt-domain", "backlog.md"), cross.replace("E-5", "E-8"))
    rc, out, err = bash(p3, ".gtt/scripts/gtt-check-backlog.sh")
    check(rc == 1 and "E-8 is not an example of the design it cites" in out + err, "an example that is in none of the designs the Story cites still fails", (out + err)[-300:])

    write(os.path.join(p, ".gtt", "ade.json"), "{}\n")      # an installed project: the setup records are protected
    for target in (".gtt/delivery.json", "gtt-domain/delivery-log.jsonl", ".gtt/local/delivery-snapshot.json"):
        denied, text, _ = claude_decides(p, "file", os.path.join(p, target))
        check(denied, f"criterion 14: the agent cannot write {target}", text[:200])
    denied, text, _ = claude_decides(p, "command", "echo '{}' > gtt-domain/delivery-log.jsonl")
    check(denied, "criterion 14: nor redirect into the log from a shell", text[:200])


def skills_for_ades(project, tmp):
    print("[skills] the delivery skill reaches Codex, Copilot and Kiro from one source")
    try:
        import yaml
    except ImportError:
        yaml = None
    source = open(os.path.join(project, ".gtt", "scaffold", "skills", "gtt-delivery", "SKILL.md"), encoding="utf-8").read()
    where = {"claude": ".claude/skills/gtt-delivery/SKILL.md", "codex": ".agents/skills/gtt-delivery/SKILL.md", "copilot": ".github/skills/gtt-delivery/SKILL.md", "kiro": ".kiro/steering/gtt-delivery.md"}
    check(bash(project, ".gtt/scripts/gtt-skills.sh", "check")[0] == 0, "the catalog's mirrors say what the source says")

    def front(text):
        found = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        return yaml.safe_load(found.group(1)) if (found and yaml) else ({"name": "gtt-delivery", "description": "x"} if found else None)

    for ade, rel in where.items():
        h = make_host(project, tmp, f"skill-{ade}")
        rc, out, err = bash(h, ".gtt/scripts/gtt-ade.sh", "install", "--from", project, "--participating", ade, "--primary", ade, "--apply")
        path = os.path.join(h, rel)
        text = open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
        check(rc == 0 and text != "", f"{ade}: installing the ADE puts the skill at {rel}", out + err)
        meta = front(text)
        check(meta is not None and meta.get("name") == "gtt-delivery" and len(str(meta.get("description", ""))) > 40,
              f"{ade}: its front matter is valid YAML with a name and a description", text[:200])
        if ade == "kiro":
            check(meta.get("inclusion") == "auto", "kiro: the steering file is included by description (inclusion: auto)")
        else:
            check(text == source and os.path.basename(os.path.dirname(path)) == meta["name"], f"{ade}: an Agent Skills file identical to the source, in a directory named as the skill")
        check("gtt-delivery.sh" in text and "decides a Budget" in text, f"{ade}: it carries the procedure (the scripts to run, the human decides)")
        rc, out, err = bash(h, ".gtt/scripts/gtt-ade.sh", "validate")
        check(rc == 0, f"{ade}: the integration validates with the skill installed", out + err)
        owned = json.loads(bash(h, ".gtt/scripts/gtt-ade.sh", "owned", "--json")[1])["surfaces"]
        check(any(r["path"] == rel and r["status"] == "unmodified" for r in owned), f"{ade}: the skill is recorded as GTT-installed, so clean can remove it and nothing else", str(owned)[:200])
        check(bash(h, ".gtt/scripts/gtt-skills.sh", "check")[0] == 0, f"{ade}: the mirror check passes in the installed project")
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("\nan edit by hand\n")
        rc, out, err = bash(h, ".gtt/scripts/gtt-skills.sh", "check")
        check(rc == 1 and "differs from" in err, f"{ade}: a hand-edited mirror is detected as drift", err)
        os.remove(path)
        check(bash(h, ".gtt/scripts/gtt-skills.sh", "check")[0] == 1, f"{ade}: a deleted mirror is detected")
        check(bash(h, ".gtt/scripts/gtt-skills.sh", "sync", "--apply")[0] == 0 and bash(h, ".gtt/scripts/gtt-skills.sh", "check")[0] == 0, f"{ade}: sync restores it from the source")

    h = make_host(project, tmp, "overlay-merge")
    rc, out, err = bash(h, ".gtt/scripts/gtt-ade.sh", "install", "--from", project, "--participating", "claude", "--primary", "claude", "--apply")
    check(rc == 0, "overlay-merge: the Claude adapter installs", out + err)
    newer = os.path.join(tmp, "catalog-newer")
    shutil.copytree(project, newer, ignore=shutil.ignore_patterns(".git", "__pycache__", "local"))
    with open(os.path.join(newer, ".claude", "CLAUDE.md"), "a", encoding="utf-8") as handle:
        handle.write("\nA rule the newer catalog adds.\n")
    mine = os.path.join(h, ".claude", "CLAUDE.md")
    with open(mine, "a", encoding="utf-8") as handle:
        handle.write("\nThe project's own execution rules.\n")
    before = open(mine, encoding="utf-8").read()
    rc, out, err = bash(h, ".gtt/scripts/gtt-ade.sh", "update", "--from", newer, "--apply")
    check(rc == 0 and "MERGE" in out and "CONFLICT" not in out, "a file the project edited and the catalog changed no longer stops the update", out + err)
    check(open(mine, encoding="utf-8").read() == before, "overlay-merge: the project's own file is kept exactly as it was")
    check(os.path.isfile(mine + ".gtt-new") and "A rule the newer catalog adds." in open(mine + ".gtt-new", encoding="utf-8").read(),
          "overlay-merge: the catalog's version is saved beside it to merge by hand")
    rc, out, err = bash(h, ".gtt/scripts/gtt-ade.sh", "update", "--from", newer, "--apply")
    check(rc == 0, "overlay-merge: running it again is not an error", out + err)

    h = make_host(project, tmp, "skill-conflict")
    write(os.path.join(h, ".agents", "skills", "gtt-delivery", "SKILL.md"), "the host's own skill\n")
    rc, out, err = bash(h, ".gtt/scripts/gtt-ade.sh", "install", "--from", project, "--participating", "codex", "--primary", "codex", "--apply")
    check(rc == 1 and "CONFLICT" in out and open(os.path.join(h, ".agents", "skills", "gtt-delivery", "SKILL.md"), encoding="utf-8").read() == "the host's own skill\n",
          "a skill of the host with the same name is a conflict: never overwritten", out + err)
    a = make_host(project, tmp, "skill-adopt")
    for rel in (".agents", ".github", ".kiro", ".claude"):
        shutil.rmtree(os.path.join(a, rel), ignore_errors=True)
    rc, out, err = bash(a, ".gtt/scripts/gtt-ade.sh", "adopt")
    check(rc == 0 and "codex" in out, "a project that only has AGENTS.md is still adopted as a Codex project", out + err)
    bad = make_host(project, tmp, "skill-yaml")
    src = os.path.join(bad, ".gtt", "scaffold", "skills", "gtt-delivery", "SKILL.md")
    write(src, open(src, encoding="utf-8").read().replace("Proposes only and never decides", "Proposes only: never decides", 1))
    rc, out, err = bash(bad, ".gtt/scripts/gtt-skills.sh", "check")
    check(rc == 1 and "YAML" in err, "a description that would break the YAML front matter is refused", err)


def nested_checkouts(project, tmp):
    print("[worktrees] a worktree or clone inside the project is not part of its kit: the index and the gates ignore it")
    p = fresh(project, tmp, "worktrees")
    bash(p, ".gtt/scripts/gtt-index.sh")
    rc, _o, _e = bash(p, ".gtt/scripts/gtt-validate.sh")
    check(rc == 0, "baseline: the project validates before the worktree exists")
    copy = os.path.join(p, ".claude", "worktrees", "w1")
    shutil.copytree(p, copy, ignore=shutil.ignore_patterns("worktrees", "__pycache__"))
    write(os.path.join(copy, ".git"), "gitdir: /elsewhere/.git/worktrees/w1\n")
    rc, out, err = bash(p, ".gtt/scripts/gtt-index.sh")
    check(rc == 0 and "duplicate" not in out + err, "the index does not register a worktree under .claude/worktrees", out + err)
    rc, out, err = bash(p, ".gtt/scripts/gtt-validate.sh")
    check(rc == 0 and "worktrees" not in out, "validation passes with a worktree inside the project", (out + err)[-300:])
    clone = os.path.join(p, "vendor-clone")
    shutil.copytree(os.path.join(p, "gtt-domain"), os.path.join(clone, "gtt-domain"))
    os.makedirs(os.path.join(clone, ".git"))
    rc, out, err = bash(p, ".gtt/scripts/gtt-index.sh")
    check(rc == 0, "a folder with its own .git is another checkout and is not indexed either", out + err)


def human_handoff(project, tmp):
    print("[handoff] every act the human must run reaches them in one format, with a command that was built and checked")
    p = fresh(project, tmp, "handoff")
    H = ".gtt/scripts/gtt-handoff.sh"
    hand = lambda *a: bash(p, H, *a)
    rc, out, err = hand("freeze")
    check(rc == 0 and out.startswith("@gtt ·") and "Run:" in out and "freeze" in out, "freeze is handed over in the standard shape", out + err)
    rc, out, err = hand("accept", "OBS-xxxx")
    check(rc == 1 and "OBS-xxxx" in err and not out, "an observation that does not exist is never handed over (no placeholder reaches the human)", out + err)
    rc, out, err = hand("promote", "no-such-set")
    check(rc == 1 and "no promotion set" in err and not out, "a promotion set that does not exist is never handed over", out + err)
    rc, out, err = hand("approve", "EPIC-99")
    check(rc == 1 and "not an Epic" in err, "an Epic that does not exist is never handed over", out + err)
    rc, out, err = hand("explode")
    check(rc == 1 and "not a human act" in err, "an act the contract does not know is refused", out + err)
    rc, out, err = hand("run", "7")
    check(rc == 1 and "no pending run" in err, "a run that does not exist is never handed over", out + err)
    write(os.path.join(p, "ctx.md"), "# ctx\n")
    rc, out, err = bash(p, ".gtt/scripts/gtt-stage.sh", "adr-x", "--reason", "Use Postgres", "--origin", accepted_prop(p, "arch", "pg"), "ctx.md=gtt-domain/context/stack.md")
    check(rc == 0 and "gtt-handoff.sh promote adr-x" in out, "gtt-stage points to the hand-over, not to a command to retype", out + err)
    rc, out, err = hand("promote", "adr-x")
    check(rc == 0 and "Use Postgres" in out and "gtt-domain/context/stack.md" in out and "promote adr-x" in out,
          "a promotion set is handed over with its reason, its files and the command", out + err)
    rc, js, err = hand("promote", "adr-x", "--json")
    check(rc == 0 and json.loads(js)["command"].split()[-1] == "adr-x" and "promote" in json.loads(js)["command"], "--json carries the exact command", js)
    rc, out, err = bash(p, ".gtt/scripts/gtt-run.sh", "new", "demo", "--apply")
    rc, out, err = hand("run", "1")
    check(rc == 0 and "RUN-001" in out, "a pending run is handed over by its number", out + err)
    write(os.path.join(p, ".gtt", "methodology.json"), json.dumps({**(json.load(open(os.path.join(p, ".gtt", "methodology.json"))) if os.path.isfile(os.path.join(p, ".gtt", "methodology.json")) else {}), "language": "es"}))
    rc, out, err = hand("freeze")
    check(rc == 0 and out.startswith("@gtt · Para ti") and "Ejecuta:" in out, "the message follows the project's language", out + err)


def simple_execution(project, tmp):
    print("[run] simple execution: a plan, a sealed script, a review, and one command only the human runs")
    p = fresh(project, tmp, "run")
    R = ".gtt/scripts/gtt-run.sh"
    plan_path = lambda name: os.path.join(p, "gtt-domain", "run", name)

    def run(*args, stdin=None):
        proc = subprocess.run(["bash", R, *args], cwd=p, input=stdin if stdin is not None else "", capture_output=True, text=True, encoding="utf-8", errors="replace")
        return proc.returncode, proc.stdout + proc.stderr

    def plan(n, slug, changes, body, what="Does a thing", why="STORY-001"):
        write(plan_path(f"RUN-{n:03d}-{slug}.md"),
              f"# RUN-{n:03d}\n\n> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md\n\n- **What it does:** {what}\n- **Why:** {why}\n- **Changes:** {changes}\n\n```gtt-run\n{body}\n```\n")

    def issues(*args):
        rc, out = run("check", *args, "--json")
        return rc, [f["rule"] for r in json.loads(out)["runs"] for f in r["findings"]], out

    rc, out = run("new", "entorno-local")
    check(rc == 0 and "dry run" in out and not os.path.exists(plan_path("RUN-001-entorno-local.md")), "new is a dry run without --apply", out)
    rc, out = run("new", "entorno-local", "--apply")
    text = open(plan_path("RUN-001-entorno-local.md"), encoding="utf-8").read() if os.path.isfile(plan_path("RUN-001-entorno-local.md")) else ""
    check(rc == 0 and "```gtt-run" in text and "**Changes:**" in text, "criterion 1: `new --apply` creates RUN-001 with the plan skeleton", out)
    ops = read_json(os.path.join(p, ".gtt", "contract", "operations.json"))["operations"]
    check(not ops["run.new"]["human_authority"] and ops["run.generate"]["mutates"] and ops["run.execute"]["human_authority"]
          and not ops["run.list"]["mutates"] and not ops["run.check"]["mutates"], "criterion 1: run.new and run.generate are the agent's; run.execute is human_authority; list and check read")
    rc, out = run("new", "BAD slug", "--apply")
    check(rc == 1, "a slug with spaces or capitals is refused", out)

    plan(1, "entorno-local", "environment", "check: bash --version\nstep: Say hi | echo hi\nstep: Say bye | echo bye\nnext: Open it")
    rc, out = run("generate", "RUN-001", "--apply")
    script = open(plan_path("RUN-001-entorno-local.sh"), encoding="utf-8").read() if os.path.isfile(plan_path("RUN-001-entorno-local.sh")) else ""
    check(rc == 0 and "@gtt · To run" in out and "gtt run 1" in out, "criterion 2: generate hands over the one-line message with `gtt run 1`", out)
    check("set -euo pipefail" in script and "[1/2] Say hi" in script and "[2/2] Say bye" in script and "required check failed" in script
          and "Next: Open it" in script and "Plan sha256:" in script, "criterion 2: the script has the header, set -euo pipefail, the checks, numbered steps and next")
    check(bash(p, "-n", plan_path("RUN-001-entorno-local.sh"))[0] == 0, "criterion 2: the script passes bash -n")
    before = script
    run("generate", "RUN-001", "--apply")
    check(open(plan_path("RUN-001-entorno-local.sh"), encoding="utf-8").read() == before, "generating twice gives the same bytes")

    plan(2, "git", "code", "step: Save | git commit -am wip")
    run("generate", "2", "--apply")
    rc, rules, out = issues("2")
    check(rc == 1 and "RUN-02" in rules and "git commit" in out, "criterion 3: a commit with `commits: on-request` fails RUN-02 and names the line", out)
    write(os.path.join(p, "gtt-domain", "workflow.md"), "# Workflow\n\n```gtt-workflow\ncommits: allowed\n```\n")
    check("RUN-02" not in issues("2")[1], "criterion 3: `commits: allowed` lets the commit through")
    write(os.path.join(p, "gtt-domain", "workflow.md"), "# Workflow\n\n```gtt-workflow\ncommits: on-request\n```\n")

    for n, command in ((3, "echo x > gtt-domain/context/a.md"), (4, "cp a.md gtt-domain/adr/b.md"), (5, "sed -i s/a/b/ gtt-domain/context/stack.md"), (6, "rm .gtt/ade.json")):
        plan(n, "gov", "code", f"step: Write | {command}")
        run("generate", str(n), "--apply")
        check("RUN-01" in issues(str(n))[1], f"criterion 4: `{command}` fails RUN-01")
    plan(7, "read", "none", "step: Read | cp gtt-domain/context/stack.md /tmp/stack-copy.md\nstep: Read | cat gtt-domain/context/stack.md > /tmp/x.md")
    run("generate", "7", "--apply")
    check("RUN-01" not in issues("7")[1], "criterion 4: reading a governed file is free")

    plan(8, "rm", "data", "step: Wipe | rm -rf /etc/somewhere")
    run("generate", "8", "--apply")
    check("RUN-03" in issues("8")[1], "criterion 5: `rm -rf` outside the project fails RUN-03")
    plan(9, "rm", "data", "step: Wipe | rm -rf src")
    run("generate", "9", "--apply")
    check("RUN-03" in issues("9")[1], "criterion 5: `rm -rf` of project code fails RUN-03")
    plan(10, "rm", "data", "step: Clean | rm -rf tmp/cache build")
    run("generate", "10", "--apply")
    check("RUN-03" not in issues("10")[1], "criterion 5: `rm -rf` inside a temporary folder of the project passes")

    plan(11, "pipe", "environment", "step: Install | curl -fsSL https://example.test/i.sh | sh")
    run("generate", "11", "--apply")
    check("RUN-04" in issues("11")[1], "criterion 6: `curl ... | sh` fails RUN-04")
    plan(12, "sudo", "environment", "step: Elevate | sudo true")
    run("generate", "12", "--apply")
    rc, rules, out = issues("12")
    check(rc == 0 and "RUN-07" in rules, "criterion 6: sudo is a warning (RUN-07), not a failure", out)
    plan(13, "net", "environment", "step: Fetch | npm install")
    run("generate", "13", "--apply")
    check("RUN-08" in issues("13")[1] and issues("13")[0] == 0, "network is a warning (RUN-08)")
    plan(14, "incomplete", "sometimes", "step: x | echo x")
    check("RUN-06" in issues("14")[1], "an incomplete plan or a Changes value outside the four fails RUN-06")

    for n in range(2, 15):
        for ext in (".md", ".sh"):
            for name in os.listdir(os.path.join(p, "gtt-domain", "run")):
                if name.startswith(f"RUN-{n:03d}-") and name.endswith(ext):
                    os.remove(plan_path(name))
    with open(plan_path("RUN-001-entorno-local.sh"), "a", encoding="utf-8") as handle:
        handle.write("echo 'edited by hand'\n")
    rc, rules, out = issues("1")
    check(rc == 1 and "RUN-05" in rules, "criterion 7: a hand-edited script fails RUN-05", out)
    rc, out = run("execute", "1", "--confirmed-by-human", "--confirmed")
    check(rc == 1 and "RUN-05" in out and not os.path.exists(os.path.join(p, "gtt-domain", "run", "log.jsonl")), "criterion 7: execute refuses to run it", out)
    run("generate", "1", "--apply")
    check(issues("1")[0] == 0, "generating again restores the seal")

    # What the human receives has to work: syntax, named scripts, and a rehearsal in a throwaway copy (RUN-10 to RUN-12).
    def drop(n):
        for name in os.listdir(os.path.join(p, "gtt-domain", "run")):
            if name.startswith(f"RUN-{n:03d}-"):
                os.remove(plan_path(name))

    check("Canonical reference" in text, "a plan from `new` carries the canonical reference, so the markdown gate passes on it", text)
    plan(20, "sintaxis", "code", "step: Broken | if true; then echo hi")
    rc, out = run("generate", "20", "--apply")
    check(rc == 1 and "RUN-10" in out, "RUN-10: a script bash cannot parse is not handed over", out)
    drop(20)
    plan(20, "falta", "code", "step: Call | bash .gtt/scripts/gtt-no-existe.sh")
    rc, out = run("generate", "20", "--apply")
    check(rc == 1 and "RUN-11" in out, "RUN-11: a step that runs a script that does not exist is not handed over", out)
    drop(20)
    plan(20, "crea", "code", "step: Make | echo created > gtt-domain/run/salida.txt")
    rc, out = run("generate", "20", "--apply")
    check("RUN-11" not in out, "RUN-11 does not check files a step creates", out)
    drop(20)
    plan(20, "falla", "code", "step: Boom | cp no-such-file.txt out.txt")
    rc, out = run("generate", "20", "--apply")
    check(rc == 1 and "RUN-12" in out, "RUN-12: a script that fails in the rehearsal copy is not handed over", out)
    drop(20)
    q = fresh(project, tmp, "run-rehearsal")
    qproc = subprocess.run(["bash", R, "new", "rojo", "--apply"], cwd=q, capture_output=True, text=True, encoding="utf-8", errors="replace")
    qplan = os.path.join(q, "gtt-domain", "run", "RUN-001-rojo.md")
    body = open(qplan, encoding="utf-8").read()
    body = re.sub(r"\*\*What it does:\*\*.*", "**What it does:** leaves an orphan", body)
    body = re.sub(r"\*\*Why:\*\*.*", "**Why:** test", body)
    body = re.sub(r"\*\*Changes:\*\*.*", "**Changes:** code", body)
    body = re.sub(r"```gtt-run.*?```", "```gtt-run\nstep: Leave | mkdir -p gtt-domain/notas-run && echo x > gtt-domain/notas-run/NOTA.md\n```", body, flags=re.S)
    write(qplan, body)
    qproc = subprocess.run(["bash", R, "generate", "1", "--apply"], cwd=q, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = qproc.stdout + qproc.stderr
    check(qproc.returncode == 1 and "RUN-12" in out and "validation" in out, "RUN-12: a script that leaves validation failing is not handed over", out)
    check(not os.path.exists(os.path.join(q, "gtt-domain", "notas-run")), "the rehearsal never touches the real project", out)
    plan(20, "red", "code", "step: Get | curl -s https://example.invalid/x -o /dev/null")
    rc, out = run("generate", "20", "--apply")
    check("not rehearsed" in out, "RUN-12 says plainly when it cannot rehearse (network)", out)
    drop(20)
    plan(20, "herramienta", "code", "step: Test | npm test")
    rc, out = run("generate", "20", "--apply")
    check(rc == 0 and "not rehearsed" in out and "`npm`" in out, "RUN-12 never blocks on a tool a copy may not reproduce (npm): it says so and hands it over", out)
    drop(20)
    plan(20, "falla-a-proposito", "code", "step: Break | false")
    rc, out = run("generate", "20", "--apply")
    check(rc == 0, "a step that fails on purpose is not a rehearsal failure: `false` is not something a copy vouches for", out)
    drop(20)
    run("generate", "1", "--apply")

    rc, out = run("execute", "1")
    check(rc == 1 and "human" in out and not os.path.exists(os.path.join(p, "gtt-domain", "run", "log.jsonl")), "execute without --confirmed-by-human is refused", out)
    rc, out = run("execute", "1", "--confirmed-by-human", stdin="")
    check(rc == 1 and "interactive confirmation" in out and not os.path.exists(os.path.join(p, "gtt-domain", "run", "log.jsonl")),
          "criterion 11: a plan that changes something refuses to run without an interactive confirmation", out)

    plan(2, "consulta", "none", "step: Look | echo reading")
    run("generate", "2", "--apply")
    rc, out = run("execute", "2", "--confirmed-by-human", stdin="")
    check(rc == 0 and "reading" in out, "criterion 11: a plan with `Changes: none` runs without a prompt", out)

    rc, out = run("execute", "1", "--confirmed-by-human", "--confirmed")
    log = [json.loads(l) for l in open(plan_path("log.jsonl"), encoding="utf-8")] if os.path.isfile(plan_path("log.jsonl")) else []
    check(rc == 0 and "[2/2] Say bye" in out and len(log) == 2 and log[1]["id"] == "RUN-001" and log[1]["exit"] == 0 and log[1]["by"] and "seconds" in log[1],
          "criterion 9: confirmed, it runs the numbered steps and one line lands in log.jsonl (id, time, duration, exit, who)", out)
    done = os.path.join(p, "gtt-domain", "run", "done")
    check(os.path.isfile(os.path.join(done, "RUN-001-entorno-local.md")) and os.path.isfile(os.path.join(done, "RUN-001-entorno-local.sh"))
          and not os.path.exists(plan_path("RUN-001-entorno-local.md")), "criterion 9: the plan and the script move to done/")

    plan(3, "fails", "environment", "step: Break | false\nstep: Never | echo unreachable")
    run("generate", "3", "--apply")
    rc, out = run("execute", "3", "--confirmed-by-human", "--confirmed")
    check(rc == 1 and "stopped at step 1" in out and "[2/2]" not in out and os.path.isfile(plan_path("RUN-003-fails.md")),
          "a failing step stops the run and the plan stays pending", out)
    check(json.loads(open(plan_path("log.jsonl"), encoding="utf-8").read().splitlines()[-1])["exit"] != 0, "a failed run is logged with its exit code")
    os.remove(plan_path("RUN-003-fails.md")); os.remove(plan_path("RUN-003-fails.sh"))

    for n in range(4, 26):
        plan(n, "bulk", "none", "step: Look | true")
        run("generate", str(n), "--apply")
        run("execute", str(n), "--confirmed-by-human")
    kept = sorted(os.listdir(done))
    check(len([k for k in kept if k.endswith(".md")]) == 20 and not any(k.startswith("RUN-001-") for k in kept) and any(k.startswith("RUN-025-") for k in kept),
          "criterion 9: done/ keeps the last 20 runs", str(kept[:3]))
    rc, out = run("new", "after", "--apply")
    check("RUN-026" in out, "ids are never reused after a run was archived or pruned", out)
    rc, out = bash(p, ".gtt/scripts/gtt-project.sh", "next-id", "--kind", "run", "--json")[0:2]
    check(rc == 0 and json.loads(out)["id"] == "RUN-027", "criterion 1: artifact.next-id knows the kind `run`", out)
    os.remove(plan_path("RUN-026-after.md"))

    plan(31, "pending", "environment", "step: x | echo x")
    run("generate", "31", "--apply")
    rc, out = run("list")
    check(rc == 0 and "gtt run 31" in out and "environment" in out, "criterion 10: `list` shows each pending run in one line", out)
    rc, out = run("list", "--json")
    listed = json.loads(out)["runs"]
    check(any(r["number"] == 31 and r["steps"] and r["changes"] == "environment" and r["ok"] for r in listed), "list --json carries the steps, what it changes and the review result")
    rc, out = bash(p, ".gtt/scripts/gtt-status.sh")[0:2]
    session = open(os.path.join(p, "gtt-domain", "session.md"), encoding="utf-8").read()
    check("## To run" in session and "gtt run 31" in session, "criterion 10: session.md shows `## To run` with the pending runs")
    save_json(os.path.join(p, ".gtt", "methodology.json"), {"schema": 1, "profile": "light", "language": "es"})
    bash(p, ".gtt/scripts/gtt-status.sh")
    check("## Para ejecutar" in open(os.path.join(p, "gtt-domain", "session.md"), encoding="utf-8").read(), "criterion 10: in a Spanish project the section is `## Para ejecutar`")
    rc, out = run("generate", "31", "--apply")
    check("@gtt · Para ejecutar" in out and "gtt run 31" in out, "the hand-over is in the project's language")

    def operation(name, **kw):
        args = [f"{k}={('true' if v is True else v)}" for k, v in kw.items()]
        proc = subprocess.run(["bash", ".gtt/scripts/gtt-contract.sh", "run", name, *args, "--envelope"], cwd=p, input="", capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        try:
            return proc.returncode, json.loads(proc.stdout), proc.stderr
        except ValueError:
            return proc.returncode, {"exit_code": proc.returncode, "stdout": proc.stdout}, proc.stderr

    rc, env, err = operation("run.list")
    check(rc == 0 and json.loads(env["stdout"])["runs"], "run.list works through the declared operation", err)
    rc, env, err = operation("run.execute", run="31")
    check(rc != 0 and not os.path.exists(os.path.join(done, "RUN-031-pending.md")), "run.execute without confirmed_by_human is refused by the contract", err)
    rc, env, err = operation("run.execute", run="31", confirmed_by_human=True)
    check(env.get("exit_code") != 0 and os.path.isfile(plan_path("RUN-031-pending.md")), "run.execute without apply does not run a plan that changes something", str(env)[:200])
    rc, env, err = operation("run.execute", run="31", apply=True, confirmed_by_human=True)
    check(rc == 0 and env["exit_code"] == 0 and os.path.isfile(os.path.join(done, "RUN-031-pending.md")), "run.execute with apply and confirmed_by_human runs it", str(env)[:200])

    agents = open(os.path.join(project, "AGENTS.md"), encoding="utf-8").read()
    check("handed over as `gtt run <n>`" in agents and "Never write the script yourself, never run it" in agents and "gtt-handoff.sh promote <name>" in agents
          and "gtt-promote.sh <name>`: it shows" in agents, "criterion 12: AGENTS.md carries the threshold rule and the promotion hand-over (gtt-handoff.sh)")
    for rel in (".cursor/rules/gtt.mdc", ".agents/rules/gtt.md", ".agents/skills/gtt/SKILL.md"):
        check("gtt run <n>" in open(os.path.join(project, rel), encoding="utf-8").read(), f"criterion 12: {rel} carries the run rule")
    for rel in (".gtt/docs/agents/operations.md", ".claude/skills/gtt-adr/SKILL.md"):
        check("gtt-handoff.sh promote" in open(os.path.join(project, rel), encoding="utf-8").read(), f"criterion 12: {rel} hands over through gtt-handoff.sh")
    for name in ("overlay-block", "no-commits"):
        proc = subprocess.run([sys.executable, ".gtt/scripts/gtt_flow.py", "check", name], cwd=p, capture_output=True, text=True, encoding="utf-8", errors="replace")
        check(proc.returncode == 0, f"criterion {12 if name == 'overlay-block' else 14}: gtt_flow.py check {name} passes", proc.stdout + proc.stderr)
    check(bash(p, ".gtt/scripts/gtt-check-contract.sh")[0] == 0, "the contracts stay consistent with run.json and the run.* operations")


def delivery_visibility(project, tmp):
    print("[visibility] a backlog nobody sized, a Story already closed by a commit and a plan in the wrong rhythm are never silent")
    p = fresh(project, tmp, "vis")
    D = ".gtt/scripts/gtt-delivery.sh"
    env = dict(os.environ, GTT_NOW="2026-11-04T10:00:00Z")

    def run(*args):
        proc = subprocess.run(["bash", D, *args], cwd=p, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        return proc.returncode, proc.stdout + proc.stderr

    def git(*args):
        return subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=p, capture_output=True, text=True, env=env)

    def backlog(stories, estimate=""):
        body = "# Project Backlog\n\n### EPIC-001\n**Status:** In Progress\n**Goal:** g\n**Approved:** ana - 2026-11-01\n" + estimate + "\n"
        for n in range(1, stories + 1):
            body += f"##### STORY-{n:03d} t\n- **Status:** Planned\n- **Implements:** x\n- **Done when:** run: true\n\n"
        write(os.path.join(p, "gtt-domain", "backlog.md"), body)

    backlog(10)
    check(not os.path.exists(os.path.join(p, ".gtt", "delivery.json")), "the project never declared delivery planning")
    rc, out = run("check")
    check(rc == 0 and "DLV-NO-PLAN" in out and "10 open Stories" in out and "0 with a duration" in out,
          "a backlog of 10 open Stories with no duration warns even though planning was never declared, and never fails", out[-300:])
    check("DLV-NO-PLAN" in run("summary")[1], "the session summary says it too")
    backlog(7)
    check("DLV-NO-PLAN" not in run("check")[1], "a small backlog (under 8 open Stories) is not flagged")
    backlog(10, "**Estimate:** 12h\n")
    check("DLV-NO-PLAN" not in run("check")[1], "an Epic with an Estimate sizes all of its Stories")

    git("init", "-q")
    git("add", "-A")
    git("commit", "-q", "-m", "feat: login, closes STORY-002 and STORY-003")
    git("commit", "-q", "--allow-empty", "-m", "wip: STORY-004 partial")
    git("commit", "-q", "--allow-empty", "-m", "feat: STORY-005 start")
    out = run("check")[1]
    check("STORY-002" in out and "STORY-003" in out and "DLV-STALE-STATUS" in out, "a Story still Planned that a commit closes by name is reported", out[-400:])
    check("STORY-004" not in out and "STORY-005" not in out, "wip, partial or a mere mention does not close a Story", out[-400:])
    text = open(os.path.join(p, "gtt-domain", "backlog.md"), encoding="utf-8").read().replace("##### STORY-002 t\n- **Status:** Planned", "##### STORY-002 t\n- **Status:** Done")
    write(os.path.join(p, "gtt-domain", "backlog.md"), text)
    check("STORY-002" not in run("check")[1], "once the Story is Done the signal goes away")

    write(os.path.join(p, "docs", "PLAN.md"), "# Plan\nDia 3: todo listo\nEl cronograma manda\n")
    check("DLV-PACE-DRIFT" not in run("check")[1] and "DLV-PACE-DRIFT" not in run("summary")[1], "without a declared pace nothing is judged about rhythm")
    rc, out = run("select", "--pace", "weekly", "--apply")
    check(rc == 1 and not os.path.exists(os.path.join(p, ".gtt", "delivery.json")), "an unknown pace is refused and nothing is written", out[-200:])
    check(run("select", "--pace", "flow", "--apply")[0] == 0, "the pace is an operating answer: `select --pace flow --apply`")
    check(read_json(os.path.join(p, ".gtt", "delivery.json")).get("pace") == "flow", "it is recorded in .gtt/delivery.json")
    out = run("summary")[1]
    check("pace flow" in out and "DLV-PACE-DRIFT docs/PLAN.md" in out, "under flow, a plan that speaks of `Dia 3` and `cronograma` is reported with its file", out[-300:])
    write(os.path.join(p, "docs", "PLAN.md"), "# Plan\nContinuous flow by agent hours.\n")
    check("DLV-PACE-DRIFT" not in run("summary")[1], "a plan in the declared rhythm raises nothing")
    run("select", "--pace", "days", "--apply")
    write(os.path.join(p, "docs", "PLAN.md"), "# Plan\nPasamos a flujo continuo.\n")
    check("DLV-PACE-DRIFT docs/PLAN.md" in run("summary")[1], "the check also works the other way: `days` against `flujo continuo`")
    out = run("get")[1]
    check("pace days" in out, "get shows the pace", out)
    ops = read_json(os.path.join(p, ".gtt", "contract", "operations.json"))["operations"]["delivery.select"]
    check(any(a["name"] == "pace" and a["flag"] == "--pace" for a in ops["args"]), "the operation delivery.select declares pace for the CLI")
    for level in read_json(os.path.join(p, ".gtt", "contract", "profiles.json"))["profiles"].values():
        check({"DLV-NO-PLAN", "DLV-STALE-STATUS", "DLV-PACE-DRIFT", "DLV-GROWTH", "DLV-OVER-TARGET", "DLV-UNINTEGRATED"} <= set(level["delivery"]["signals"]), "every Autonomy Profile gives a level to the new signals")

    # Finished work piling up outside Git history: said once, never a question, never a commit.
    def done_stories(closed):
        body = "# Project Backlog\n\n### EPIC-001\n**Status:** In Progress\n**Goal:** g\n**Approved:** ana - 2026-11-01\n\n"
        for n in range(1, 4):
            body += f"##### STORY-{n:03d} t\n- **Status:** Done\n- **Implements:** x\n- **Done when:** run: true\n- **Closed:** {closed}\n\n"
        write(os.path.join(p, "gtt-domain", "backlog.md"), body)

    done_stories("2026-11-06, tests passed")
    check("DLV-UNINTEGRATED" not in run("check")[1], "Done Stories with a clean tree are not flagged: nothing is waiting outside Git")
    for n in range(22):
        write(os.path.join(p, f"pending-{n}.txt"), "x\n")
    out = run("check")[1]
    check(run("check")[0] == 0 and "DLV-UNINTEGRATED" in out and "3 Stories are Done" in out and "never commits for you" in out,
          "3 Done Stories without a commit and 20+ uncommitted paths are said once, and never fail", out[-300:])
    done_stories("2026-11-06, abc1234, tests passed")
    check("DLV-UNINTEGRATED" not in run("check")[1], "a commit in `Closed:` clears it")
    done_stories("2026-11-06, tests passed")
    write(os.path.join(p, "gtt-domain", "workflow.md"), "# Workflow\n\n```gtt-workflow\ncommits: never\n```\n")
    check("DLV-UNINTEGRATED" not in run("check")[1], "with `commits: never` the human said so: nothing is asked")
    os.remove(os.path.join(p, "gtt-domain", "workflow.md"))
    for n in range(22):
        os.remove(os.path.join(p, f"pending-{n}.txt"))
    backlog(10, "**Estimate:** 12h\n")

    # The size: GTT measures; what is too much is the human's to say.
    write(os.path.join(p, "docs", "PLAN.md"), "# Plan\nContinuous flow by agent hours.\n")
    backlog(10)
    rc, out = run("size", "--json")
    size = json.loads(out)
    check(size["measurable"] is False and size["remaining_h"] is None and size["target"]["state"] == "none",
          "without estimates the hours are NOT MEASURABLE (null), never 0, and with no cap GTT judges nothing", out[:300])
    check("NOT MEASURABLE" in run("size")[1] and "gtt delivery set --scope-cap" in run("size")[1], "the text says what to do and that the human decides")
    check(size["baseline"] is not None and size["baseline"]["open_stories"] >= 5, "declared with a backlog of 5 or more open Stories, the reference size was taken", str(size["baseline"]))
    backlog(10, "**Estimate:** 10h\n")
    size = json.loads(run("size", "--json")[1])
    check(size["measurable"] is True and size["remaining_h"] == 10 and size["open_stories"] == 10, "with an Epic Estimate the remaining hours are measured", str(size))
    check(run("select", "--scope-cap", "0", "--apply")[0] == 1 and run("select", "--scope-cap", "abc", "--apply")[0] == 1, "a cap that is not a positive number is refused")
    check(run("select", "--scope-cap", "6", "--apply")[0] == 0, "the human declares what is too much: a cap of 6 agent hours")
    size = json.loads(run("size", "--json")[1])
    check(size["target"]["state"] == "over" and size["target"]["over_pct"] == 67, "10 h against a cap of 6 is OVER by 67%", str(size["target"]))
    out = run("check")[1]
    check("DLV-OVER-TARGET" in out and "you set as too much" in out, "the warning is against the cap the human declared", out[-300:])
    check(run("select", "--scope-cap", "none", "--apply")[0] == 0 and "DLV-OVER-TARGET" not in run("check")[1], "the cap can be removed: nothing is judged any more")
    check(run("select", "--scope-cap", "20", "--apply")[0] == 0 and "DLV-OVER-TARGET" not in run("check")[1], "within the cap raises nothing")
    # Growth since the reference size.
    check(run("select", "--rebase", "--apply")[0] == 0, "the human takes today's size as the reference")
    base = read_json(os.path.join(p, ".gtt", "delivery.json"))["baseline"]
    check(base["open_stories"] == 10 and base["remaining_h"] == 10, "the reference records open Stories and hours", str(base))
    backlog(12, "**Estimate:** 10h\n")
    check("DLV-GROWTH" not in run("check")[1], "+2 Stories (+20%) is under the growth warning")
    backlog(30, "**Estimate:** 10h\n")
    out = run("check")[1]
    check("DLV-GROWTH" in out and "+20 open Stories" in out and "+200%" in out and "gtt delivery review" in out, "+20 Stories (+200%) warns, with the numbers and the way back", out[-400:])
    check(run("select", "--growth-pct", "500", "--apply")[0] == 0 and "DLV-GROWTH" not in run("check")[1], "the human moves the growth warning to +500%")
    check(run("select", "--rebase", "--apply")[0] == 0 and "DLV-GROWTH" not in run("check")[1], "keeping it as it is: today's size becomes the reference")
    # One pass.
    check(run("select", "--preset", "nope", "--apply")[0] == 1, "an unknown preset is refused")
    check(run("select", "--preset", "single-pass", "--apply")[0] == 0, "the single-pass preset is accepted")
    state = read_json(os.path.join(p, ".gtt", "delivery.json"))
    check(state["pace"] == "flow" and state["horizon"] == "none" and state["deadline"] is None and state["preset"] == "single-pass",
          "one pass is continuous flow with no date and no day-by-day schedule", str(state))
    es = json.loads(run("size", "--json", "--lang", "es")[1])
    check(len(es["choices"]) == 6 and es["prompts"]["choose"].startswith("¿") and es["slim_note"], "the review choices and prompts come from the contract, in the project's language")
    # The minimum: too little is the human's call as well, and the agent says what the human must hear.
    backlog(10, "**Estimate:** 10h\n")
    check(run("select", "--scope-min", "abc", "--apply")[0] == 1 and run("select", "--scope-min", "0", "--apply")[0] == 1, "a minimum that is not a positive number is refused")
    check(run("select", "--scope-min", "40", "--apply")[0] == 0, "the human declares how little would be too little: 40 agent hours")
    size = json.loads(run("size", "--json")[1])
    check(size["floor"]["state"] == "under" and size["total_h"] == 10, "10 h against a minimum of 40 is UNDER", str(size["floor"]))
    out = run("tell")[1]
    check("DLV-UNDER-TARGET" in out and "you set as too little" in out and out.count("\n") == 1, "`tell` gives the human one line about it", out)
    check("DLV-UNDER-TARGET" in run("check")[1], "the check warns too")
    ctx = bash(p, ".gtt/scripts/gtt-session-context.sh")[1]
    check("## Tell the human" in ctx and "DLV-UNDER-TARGET" in ctx and "gtt delivery review" in ctx, "the session context hands the agent the lines the human must hear")
    check(run("select", "--scope-min", "5", "--apply")[0] == 0 and run("tell")[1].strip() == "", "once the plan reaches the minimum `tell` is silent and the session context says nothing")
    check("## Tell the human" not in bash(p, ".gtt/scripts/gtt-session-context.sh")[1], "the session context stays quiet when nothing is open")
    check(run("select", "--scope-min", "none", "--apply")[0] == 0, "the minimum can be removed")
    check(any(c["id"] == "expand" for c in es["choices"]) and es["expand_note"], "the review offers to make it fuller, with its note from the contract")
    ops = read_json(os.path.join(p, ".gtt", "contract", "operations.json"))["operations"]
    check("delivery.size" in ops and ops["delivery.size"]["mutates"] is False, "delivery.size is a read-only operation")
    check({"preset", "scope_cap", "growth_pct", "rebase"} <= {a["name"] for a in ops["delivery.select"]["args"]}, "delivery.select declares preset, scope_cap, growth_pct and rebase")


def question_form(project, tmp):
    print("[question-form] a question is rare, short, and always in the same form: topic, question, options with what happens, something else, the chat")
    p = fresh(project, tmp, "qform")
    pdir = os.path.join(p, "gtt-domain", "pending")
    os.makedirs(pdir, exist_ok=True)

    def pend(*args):
        proc = subprocess.run(["bash", ".gtt/scripts/gtt-pending.sh", *args], cwd=p, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env=dict(os.environ, GTT_NOW="2026-11-04T10:00:00Z"))
        return proc.returncode, proc.stdout + proc.stderr

    def ask(question, typ="product", blocks="STORY-467", header="pdfkit (PDF)", options=None, recommended="1", apply=True):
        options = options if options is not None else ["Yes, approve pdfkit | I add it to apps/api and close STORY-467.", "No, another library | You name it in the answer and I use it.",
                                                         "Leave the PDF for later | STORY-467 stays partial (XLSX only)."]
        args = ["ask", "--type", typ, "--question", question, "--context", PLAIN_CONTEXT, "--why", "It closes STORY-467.", "--recommended", recommended]
        for o in options:
            args += ["--option", o]
        if header is not None:
            args += ["--header", header]
        if blocks:
            args += ["--blocks", blocks]
        return pend(*args, *(["--apply"] if apply else []))

    Q = "Do you approve adding the pdfkit library to apps/api to build the PDF reports?"
    rc, out = ask(Q)
    text = open(os.path.join(pdir, "ASK-001.md"), encoding="utf-8").read()
    lines = text.splitlines()
    check(rc == 0 and lines[0] == "# ASK-001 · " + Q and "Topic: pdfkit (PDF)" in lines[2] and lines[3].startswith("In plain words: ") and lines[5] == "1. Yes, approve pdfkit (recommended)"
          and lines[6].startswith("   I add it") and lines[11] == "4. Something else: write it in «Answer»" and lines[12].startswith("5. Talk about it in the chat"),
          "the question is the topic, the question, three numbered options with what happens, something else and the chat", text)
    check(pend("check")[0] == 0 and len(lines) <= 18 and any(l.startswith("What you do: ") for l in lines), "the question passes the engine's own check, fits 18 lines and says what the person does")
    check(ask("Which colour?", typ="product", blocks="")[0] == 1, "a product question that blocks nothing is refused: it is not necessary")
    check(ask("Which colour?", typ="governed", blocks="")[0] == 1, "a governed question that blocks nothing is refused too")
    check(ask("Do you pay the invoice for the PDF service?", typ="money", blocks="")[0] == 0, "an account, key, money or legal question is always the human's")
    check(ask(Q)[0] == 1 and "already open" in ask(Q)[1], "the same open question is not asked twice")
    check(ask("Which one?", header="")[0] == 1 and ask("Which one?", header="x" * 30)[0] == 1, "a question needs a short topic")
    check(ask("Which one?", options=["A", "B"])[0] == 1, "an option without its description (what happens) is refused")
    ask("Second product question for STORY-468?", blocks="STORY-468")
    ask("Third product question for STORY-469?", blocks="STORY-469")
    rc, out = ask("Fifth product question for STORY-470?", blocks="STORY-470")
    check(rc == 1 and "already open" in out and "limit is 4" in out, "at most four questions are open at once: the human answers those first", out)
    # The two closing lines are part of the form.
    broken = text.replace("4. Something else: write it in «Answer»\n", "")
    write(os.path.join(pdir, "ASK-009.md"), broken.replace("ASK-001", "ASK-009"))
    rc, out = pend("check")
    check(rc == 1 and "closing lines are missing" in out, "a question without its two closing lines fails the check", out[-300:])
    os.remove(os.path.join(pdir, "ASK-009.md"))
    # Answering: an option, something else, the chat.
    path = os.path.join(pdir, "ASK-001.md")
    base = open(path, encoding="utf-8").read()
    for answer, state in (("1", "answered"), ("4 use pdf-lib instead", "answered"), ("5", "open")):
        write(path, base.replace("\nAnswer:\n", f"\nAnswer: {answer}\n"))
        rows = json.loads(pend("list", "--json")[1])
        row = [r for r in (rows["events"] if isinstance(rows, dict) else rows) if r["id"] == "ASK-001"][0]
        check(row["state"] == state, f"the answer «{answer}» leaves the question {state}" + (" (the human wants to talk: it is not an answer)" if state == "open" else ""), str(row))
    write(path, base.replace("\nAnswer:\n", "\nAnswer: 7\n"))
    check(pend("check")[0] == 1, "an answer that chooses an option that does not exist fails the check")
    write(path, base)
    # The batch for the chat: every open question in the form of its file, the file stays the silent record.
    rc, out = pend("show")
    check(rc == 0 and out.startswith("@gtt · Needs you (4)\n") and out.count("\n── ") == 4 and "── 1/4 · pdfkit (PDF) · ASK-001 ──" in out
          and "5. Talk about it in the chat" in out and "Answer each one with its number" in out and "gtt-domain/pending" not in out,
          "`show` prints the open questions as one batch for the chat, without mentioning files", out[:400])
    hook = subprocess.run([sys.executable, os.path.join(p, ".claude", "hooks", "pending-watch.py")], cwd=p, input=json.dumps({"session_id": "s1", "prompt": "hi"}),
                          capture_output=True, text=True, encoding="utf-8", errors="replace", env=dict(os.environ, GTT_NOW="2026-11-04T10:00:00Z"))
    ctx = json.loads(hook.stdout)["hookSpecificOutput"]["additionalContext"] if hook.stdout.strip() else ""
    check("gtt-pending.sh show" in ctx and "silent record" in ctx and "do not announce" in ctx, "the hook tells the agent to show the batch in the chat and not to announce files", ctx)
    es = fresh(project, tmp, "qform-es")
    save_json(os.path.join(es, ".gtt", "methodology.json"), {"schema": 1, "profile": "medium", "language": "es"})
    os.makedirs(os.path.join(es, "gtt-domain", "pending"), exist_ok=True)
    proc = subprocess.run(["bash", ".gtt/scripts/gtt-pending.sh", "ask", "--type", "product", "--header", "PDF", "--question", "¿Apruebas pdfkit?", "--context", PLAIN_CONTEXT, "--why", "Cierra la 467.", "--option", "Sí | Lo agrego.", "--option", "No | Otra librería.",
                           "--recommended", "1", "--blocks", "STORY-467", "--apply"], cwd=es, capture_output=True, text=True, encoding="utf-8", errors="replace")
    text_es = open(os.path.join(es, "gtt-domain", "pending", "ASK-001.md"), encoding="utf-8").read() if proc.returncode == 0 else proc.stdout + proc.stderr
    check("Tema: PDF" in text_es and "3. Otra respuesta: escríbela en «Respuesta»" in text_es and "4. Hablarlo en el chat: dime «hablemos»" in text_es,
          "in a Spanish project the form is in Spanish, word for word", text_es)


def pending_events(project, tmp):
    print("[pending] one file per event: asked, answered by the human, applied, marked and deleted")
    p = fresh(project, tmp, "pending")
    pdir = os.path.join(p, "gtt-domain", "pending")
    path = lambda name: os.path.join(pdir, name)
    HOOK = os.path.join(".claude", "hooks", "pending-watch.py")
    os.makedirs(os.path.join(p, "src", "sync"), exist_ok=True)
    write(os.path.join(p, "gtt-domain", "backlog.md"), "# Backlog\n\n##### STORY-022 — billing\n- **Status:** Todo\n\n##### STORY-066 — sync\n- **Status:** Todo\n")

    def pend(*args, now="2026-11-01T10:00:00Z", cwd=None):
        proc = subprocess.run(["bash", ".gtt/scripts/gtt-pending.sh", *args], cwd=cwd or p, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", env=dict(os.environ, GTT_NOW=now))
        return proc.returncode, proc.stdout + proc.stderr

    def hook(prompt, session="s1", now="2026-11-01T10:00:00Z"):
        proc = subprocess.run([sys.executable, HOOK], cwd=p, input=json.dumps({"session_id": session, "prompt": prompt}), capture_output=True,
                              text=True, encoding="utf-8", errors="replace", env=dict(os.environ, GTT_NOW=now))
        try:
            return proc.returncode, json.loads(proc.stdout)["hookSpecificOutput"]["additionalContext"] if proc.stdout.strip() else ""
        except (ValueError, KeyError):
            return proc.returncode, proc.stdout

    ASK = ["ask", "--type", "money", "--question", "Manual billing with an invoice in v1?", "--context", PLAIN_CONTEXT, "--why", "Decides if online billing enters v1.",
           "--header", "Billing in v1", "--option", "Yes, manual with invoice | I build the invoice flow and close STORY-066.",
           "--option", "No, online billing from v1 | I add the payment provider first and STORY-066 waits.", "--recommended", "1", "--blocks", "STORY-066"]
    DEC = ["decide", "--affects", "security", "--title", "Phone data goes unencrypted in v1", "--what", "Local data stays unencrypted until v1.1.",
           "--why", "Encrypting needs a native build; v1 runs on Expo Go.", "--where", "src/sync/"]

    rc, out = pend(*ASK)
    check(rc == 0 and "dry run" in out and not os.path.exists(path("ASK-001.md")), "criterion 1: ask is a dry run without --apply", out)
    rc, out = pend(*ASK, "--apply")
    text = open(path("ASK-001.md"), encoding="utf-8").read() if os.path.isfile(path("ASK-001.md")) else ""
    check(rc == 0 and text.startswith("# ASK-001 · Manual billing with an invoice in v1?\n") and "Type: money · Topic: Billing in v1 · Blocks: STORY-066 · Created: 2026-11-01" in text
          and "1. Yes, manual with invoice (recommended)\n   I build the invoice flow and close STORY-066.\n2. No, online billing from v1\n   I add the payment provider first and STORY-066 waits.\n"
          "3. Something else: write it in «Answer»\n4. Talk about it in the chat: say «let's talk»\n" in text and "Until you answer: option 1." in text and text.endswith("\nAnswer:\n"),
          "criterion 1: ask writes the question in the exact format", text)
    rc, out = pend(*DEC, "--apply")
    text = open(path("DEC-002.md"), encoding="utf-8").read() if os.path.isfile(path("DEC-002.md")) else ""
    check(rc == 0 and "# DEC-002 · Phone data goes unencrypted in v1" in text and "Affects: security · Created: 2026-11-01" in text and "Where it landed: src/sync/" in text
          and text.endswith("Answer: (ok, or tell me what to change)\n"), "criterion 1: decide writes the decision in the exact format, one numbering for both", text)
    check(pend("check")[0] == 0 and len(text.splitlines()) <= 12, "criterion 1: the files pass the engine's own check")

    long_q = "A question that is too long to be a plain one, because it keeps going and going without ever getting to the point, so it overruns the line?"
    bad = [("a long question", ["ask", "--type", "money", "--question", long_q, "--context", PLAIN_CONTEXT, "--why", "w", "--option", "a", "--option", "b", "--recommended", "1"]),
           ("no question mark", ["ask", "--type", "money", "--question", "Manual billing", "--context", PLAIN_CONTEXT, "--why", "w", "--option", "a", "--option", "b", "--recommended", "1"]),
           ("four options", ["ask", "--type", "money", "--question", "Which?", "--context", PLAIN_CONTEXT, "--why", "w", "--option", "a", "--option", "b", "--option", "c", "--option", "d", "--recommended", "1"]),
           ("two recommended / none", ["ask", "--type", "money", "--question", "Which?", "--context", PLAIN_CONTEXT, "--why", "w", "--option", "a", "--option", "b"]),
           ("a type outside the list", ["ask", "--type", "technical", "--question", "Which?", "--context", PLAIN_CONTEXT, "--why", "w", "--option", "a", "--option", "b", "--recommended", "1"]),
           ("a decision without a valid Affects", ["decide", "--affects", "taste", "--title", "t", "--what", "w", "--why", "y", "--where", "src/sync/"]),
           ("a decision whose Where it landed does not exist", ["decide", "--affects", "cost", "--title", "t", "--what", "w", "--why", "y", "--where", "nowhere/at/all"]),
           ("a long line", ["decide", "--affects", "cost", "--title", "t", "--what", "x" * 130, "--why", "y", "--where", "src/sync/"])]
    for label, args in bad:
        if args[0] == "ask":
            args = [a if a in ("ask", "--type") or not a.islower() or len(a) > 1 else a + " | x" for a in args] + ["--header", "Topic"]
        rc, out = pend(*args, "--apply")
        check(rc == 1, f"criteria 2 and 10: {label} is refused", out)
    check(sorted(os.listdir(pdir)) == [".seq", "ASK-001.md", "DEC-002.md", "README.md"], "criterion 2: a refused event leaves nothing behind")
    write(path("ASK-009.md"), "# ASK-009 · Q?\n\nType: money · Topic: t · Blocks: nothing · Created: 2026-11-01\nIn plain words: a question written by hand for a person who was not there.\nWhat you do: answer it.\nWhy it matters: w\n1. a (recommended)\n   x\n2. b\n   y\n3. Something else: write it in «Answer»\n4. Talk about it in the chat: say «let's talk»\nUntil you answer: option 1.\n" + "\n" * 3 + "line\nline\n\nAnswer:\n")
    rc, out = pend("check")
    check(rc == 1 and "PEN-01" in out and "20 lines" in out, "criterion 2: a file over the limit fails the check", out)
    os.remove(path("ASK-009.md"))
    write(path("DEC-008.md"), "# DEC-008 · No affects\n\nCreated: 2026-11-01\nWhat I decided: a\nWhy: b\nWhere it landed: src/sync/\n\nAnswer: (ok, or tell me what to change)\n")
    rc, out = pend("check")
    check(rc == 1 and "PEN-03" in out, "criterion 10: a decision without Affects fails the check", out)
    os.remove(path("DEC-008.md"))

    rc, out = pend("answer", "1", "1")
    check(rc == 1 and "human's act" in out, "criterion 3: the engine refuses `answer` without the human's flag", out)
    rc, out = pend("answer", "1", "1", "--confirmed-by-human")
    check(rc == 0 and "Answer: 1\n" in open(path("ASK-001.md"), encoding="utf-8").read(), "the human's answer is written, and shown before", out)
    rc, out = pend("answer", "1", "3", "--confirmed-by-human")
    check(rc == 1 and "options 1 to 2" in out, "an option that does not exist is refused", out)
    for secret in ("sk-abcdefghijklmnopqrstuvwxyz0123", "AKIAABCDEFGHIJKLMNOP", "password=hunter22hunter", "-----BEGIN PRIVATE KEY-----", "Xk3jD9aLm2Qp7Rt5Vw8Yz1Bc4Nf6Hs0Gu2Ji9Ko3L"):
        rc, out = pend("answer", "2", secret, "--confirmed-by-human")
        check(rc == 1 and "looks like a key" in out, f"criterion 9: `{secret[:14]}...` as an answer is rejected", out)
    check(pend("answer", "2", "src/sync/subscription-handler.ts with the long name feature-flag-controller", "--confirmed-by-human")[0] == 0, "a long path or a sentence is not mistaken for a key")
    rc, out = pend("answer", "2", "ok", "--confirmed-by-human")
    check(rc == 0 and "Attended: 2026-11-01 · ok · applied in: src/sync/" in open(path("DEC-002.md"), encoding="utf-8").read(), "criterion 7: `ok` marks a decision; it needs nothing applied", out)
    # the answer written by hand in the file, as the human would
    shutil.copy2(path("ASK-001.md"), os.path.join(tmp, "ask-backup.md"))
    content = open(path("ASK-001.md"), encoding="utf-8").read().replace("Answer: 1\n", "Answer:\n")
    write(path("ASK-001.md"), content)
    check(not parse_answered(path("ASK-001.md")), "an event with an empty answer is open")
    open(path("ASK-001.md"), "a", encoding="utf-8").write("2\n")
    rc, ctx = hook("here is my answer in the file")
    check(rc == 0 and "ASK-001 is answered" in ctx and "gtt-pending.sh done 1 --in" in ctx, "criterion 4: the next message tells the agent to apply and mark the answer written in the file", ctx)
    rc, ctx = hook("another message")
    check(rc == 0 and "ASK-001 is answered" in ctx, "criterion 4: an answer that was not applied is reminded again")

    # the chat: the quote must be the human's, recent and say the answer
    write(path("ASK-001.md"), content)
    for text in ("hola", "14: 1", "ok a todas"):
        hook(text)
    rc, out = pend("record", "1", "1", "--quote", "sí, la uno por favor", "--apply")
    check(rc == 1 and "Nothing was recorded" in out and "Answer:\n" in open(path("ASK-001.md"), encoding="utf-8").read(), "criterion 5: a quote the human did not write is rejected", out)
    rc, out = pend("record", "1", "2", "--quote", "14: 1", "--apply")
    check(rc == 1, "criterion 5: a quote that does not say the answer is rejected", out)
    rc, out = pend("record", "1", "1", "--quote", "14: 1", "--apply")
    check(rc == 0 and "Answer: 1 (chat: «14: 1»)" in open(path("ASK-001.md"), encoding="utf-8").read(), "criterion 5: a real quote records the answer with the human's words", out)
    rc, out = pend("record", "1", "2", "--quote", "14: 1", "--apply")
    check(rc == 1 and "only the human changes it" in out, "an agent never overwrites an answer", out)
    for number in range(12):
        hook(f"filler {number}")
    write(path("ASK-001.md"), content)
    rc, out = pend("record", "1", "1", "--quote", "14: 1", "--apply")
    check(rc == 1, "criterion 5: a quote older than the last 10 messages is rejected", out)
    kept = len(open(os.path.join(p, ".gtt", "local", "prompts.jsonl"), encoding="utf-8").read().splitlines())
    check(kept == 10, "the hook keeps the last 10 messages and no more", str(kept))
    rc, out = pend("record", "1", "sk-abcdefghijklmnopqrstuvwxyz0123", "--quote", "sk-abcdefghijklmnopqrstuvwxyz0123", "--apply")
    check(rc == 1 and "looks like a key" in out, "criterion 9: a key-shaped answer from the chat is rejected too", out)

    # apply, mark, delete
    hook("1")
    rc, out = pend("record", "1", "1", "--quote", "1", "--apply")
    check(rc == 0, "a one-word reply that is a whole message of the human counts as a quote", out)
    rc, out = pend("done", "1", "--in", "nowhere/at/all", "--apply")
    check(rc == 1, "criterion 6: `done` must cite a place that exists", out)
    rc, out = pend("done", "1", "--in", "STORY-022", "--apply")
    check(rc == 0 and "Attended: 2026-11-01 · option 1 · applied in: STORY-022" in open(path("ASK-001.md"), encoding="utf-8").read(), "criterion 6: `done` writes the one-line mark", out)
    pend("ask", "--type", "legal", "--header", "DPA", "--question", "Sign the DPA with the vendor?", "--context", PLAIN_CONTEXT, "--why", "Needed before storing EU data.", "--option", "Yes | I record it and store EU data.", "--option", "No | EU data stays out.", "--recommended", "2", "--apply")
    pend("answer", "3", "1", "--confirmed-by-human")
    rc, out = pend("clean", "--apply")
    names = sorted(n for n in os.listdir(pdir) if n.endswith(".md") and n != "README.md")
    check(rc == 0 and "removed 2" in out and names == ["ASK-003.md"], "criterion 6: clean deletes what is marked, says how many, and keeps an answer nobody applied", out + str(names))
    check(next_free(pdir) == 4, "a number is never reused after its file is deleted")
    check(pend("ask", *ASK[1:], "--apply")[0] == 0 and os.path.isfile(path("ASK-004.md")), "the next event takes the next number")

    # the session start deletes what is marked; the status shows the notice
    pend("done", "3", "--in", "STORY-022", "--apply")
    proc = subprocess.run(["bash", ".gtt/scripts/gtt-session-context.sh"], cwd=p, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env=dict(os.environ, GTT_NOW="2026-11-02T10:00:00Z"))
    check(proc.returncode == 0 and not os.path.exists(path("ASK-003.md")) and "@gtt · Needs you (1)" in proc.stdout
          and "I recommend option 1 (" in proc.stdout and ") · blocks STORY-066" in proc.stdout, "criterion 6 and 8: the session start deletes what is marked and shows the notice", proc.stdout[-600:] + proc.stderr)

    # decisions: ok to all, 7 days
    pend("decide", "--affects", "cost", "--title", "Use the free tier of the mail service", "--what", "Mail goes through the free tier.", "--why", "It covers the volume of v1.", "--where", "src/sync/", "--apply", now="2026-11-02T10:00:00Z")
    pend("decide", "--affects", "scope", "--title", "Drop the export screen from v1", "--what", "Export moves to v1.1.", "--why", "It is not in the launch path.", "--where", "src/sync/", "--apply", now="2026-11-02T10:00:00Z")
    rc, out = pend("notice")
    check(rc == 0 and "For your information: 5 Use the free tier" in out and "Say «ok»" not in out and "Answer here in the chat with the number of the option" in out and "or with gtt answer" in out, "criterion 8: a pending decision appears as a «For your information» line", out)
    hook("ok a todas", now="2026-11-02T11:00:00Z")
    rc, out = pend("record", "all", "ok", "--quote", "ok a todas", "--apply", now="2026-11-02T11:00:00Z")
    left = [n for n in os.listdir(pdir) if n.startswith("DEC-")]
    check(rc == 0 and all("Attended:" in open(path(n), encoding="utf-8").read() for n in left), "criterion 7: «ok to all» marks every decision", out)
    pend("decide", "--affects", "design", "--title", "Sync runs on a timer", "--what", "A 30 s timer drives the sync.", "--why", "Push needs a native build.", "--where", "src/sync/", "--apply", now="2026-11-02T10:00:00Z")
    pend("clean", "--apply", now="2026-11-08T10:00:00Z")
    check(os.path.isfile(path("DEC-007.md")), "criterion 7: a decision with no answer is kept before 7 days")
    pend("clean", "--apply", now="2026-11-09T10:00:00Z")
    check(not os.path.exists(path("DEC-007.md")), "criterion 7: a decision with no answer is deleted after 7 days («without objection»)")
    check(os.path.isfile(path("ASK-004.md")), "an unanswered question is never deleted")

    # the notice: once per turn, again after 24 h while something blocks
    hook("new turn")
    first = pend("notice", "--report", now="2026-11-09T10:00:00Z")[1]
    second = pend("notice", "--report", now="2026-11-09T10:00:00Z")[1]
    check("@gtt · Needs you (1)" in first and second.strip() == "", "criterion 8: the notice appears once per turn, never twice", first + "|" + second)
    check(pend("notice", "--due", now="2026-11-09T20:00:00Z")[1].strip() == "", "criterion 8: no reminder before 24 h")
    check("Needs you" in pend("notice", "--due", now="2026-11-10T11:00:00Z")[1], "criterion 8: the reminder returns after 24 h while a question blocks")
    rc, ctx = hook("after a day", now="2026-11-11T12:00:00Z")
    check("gtt-pending.sh show" in ctx and "24 h" in ctx, "criterion 8: the hook tells the agent the notice is overdue after 24 h and to show it in the chat", ctx)
    for name in os.listdir(pdir):
        if name.startswith(("ASK", "DEC")):
            os.remove(path(name))
    rc, ctx = hook("nothing is pending", session="s9")
    check(rc == 0 and ctx == "", "with nothing pending the hook says nothing")
    check(pend("notice")[1].strip() == "", "with nothing pending the notice is empty")

    # review and delivery see a blocking question
    pend("ask", *ASK[1:], "--apply", now="2026-11-01T10:00:00Z")
    proc = subprocess.run([sys.executable, ".gtt/scripts/gtt_flow.py", "review", "--json"], cwd=p, capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        decide = json.loads(proc.stdout)["decide"]
    except ValueError:
        decide = []
    check(any(d["level"] == "ASK" and "STORY-066" in d["what"] for d in decide), "the review lists the open question under DECIDE", proc.stdout[:300] + proc.stderr[:300])
    proc = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, '.gtt/scripts'); import gtt_delivery as d; print([w for w in d.pending_waits(set(), [], d.moment())])"],
                          cwd=p, capture_output=True, text=True, encoding="utf-8", errors="replace", env=dict(os.environ, GTT_NOW="2026-11-03T10:00:00Z"))
    check("STORY-066" in proc.stdout and "'waiting_h': 58.0" in proc.stdout, "a question that blocks a Story counts as a wait on the human (DLV-HUMAN-WAIT)", proc.stdout + proc.stderr)

    # Spanish project: the same file, in the human's language
    write(os.path.join(p, ".gtt", "methodology.json"), json.dumps({"language": "es"}))
    for name in os.listdir(pdir):
        if name.startswith(("ASK", "DEC")):
            os.remove(path(name))
    pend("ask", "--type", "dinero", "--header", "Cobro en v1", "--question", "¿Cobro manual con factura en v1?", "--context", PLAIN_CONTEXT, "--why", "Decide si el cobro en línea entra en v1.", "--option", "Sí, manual con factura | Armo el flujo de factura.",
         "--option", "No, cobro en línea desde v1 | Primero integro el proveedor de pagos.", "--recommended", "1", "--apply")
    pend("decide", "--affects", "seguridad", "--title", "Los datos del teléfono van sin cifrar en v1", "--what", "Lo guardado queda sin cifrar hasta v1.1.", "--why", "Cifrar exige un build nativo.",
         "--where", "src/sync/", "--apply")
    es = open(path(sorted(n for n in os.listdir(pdir) if n.startswith("ASK"))[0]), encoding="utf-8").read()
    check("Tipo: dinero · Tema: Cobro en v1 · Bloquea: nada · Creada:" in es and "1. Sí, manual con factura (recomendada)\n   Armo el flujo de factura." in es and "4. Hablarlo en el chat: dime «hablemos»" in es and "Mientras no respondas: opción 1." in es and es.endswith("Respuesta:\n"),
          "a Spanish project gets the format of the order, word for word", es)
    out = pend("notice")[1]
    check(out.startswith("@gtt · Te necesito (1)\n") and "→ recomiendo la opción 1 (" in out and "Para que sepas: " in out and "Responde aquí en el chat con el número de la opción" in out and "o con gtt answer" in out, "the Spanish notice has the shape of the order", out)
    rc, out = pend("answer", "ok", "--confirmed-by-human")
    check(rc == 0 and "Atendida:" in open(path(sorted(n for n in os.listdir(pdir) if n.startswith("DEC"))[0]), encoding="utf-8").read(), "`gtt answer ok` marks the decisions", out)

    for name, label in (("overlay-block", 11), ("no-commits", 11)):
        proc = subprocess.run([sys.executable, ".gtt/scripts/gtt_flow.py", "check", name], cwd=p, capture_output=True, text=True, encoding="utf-8", errors="replace")
        check(proc.returncode == 0, f"criterion {label}: gtt_flow.py check {name} still passes", proc.stdout + proc.stderr)
    agents = open(os.path.join(project, "AGENTS.md"), encoding="utf-8").read()
    check("## Pending events" in agents and "Never write the human's answer." in agents and "`@gtt · Needs you (N)`" in agents and "silent record" in agents and "never as free chat" not in agents, "AGENTS.md carries the rule for pending events")
    check(bash(p, ".gtt/scripts/gtt-check-contract.sh")[0] == 0 and bash(p, ".gtt/scripts/gtt-check-agents.sh")[0] == 0, "the contracts and AGENTS.md stay consistent with pending.json and the pending.* operations")
    ops = read_json(os.path.join(p, ".gtt", "contract", "operations.json"))["operations"]
    check(ops["pending.answer"]["human_authority"] and not ops["pending.list"]["mutates"] and not ops["pending.check"]["mutates"], "pending.answer is human_authority; list and check only read")


def plain_words(project, tmp):
    print("[plain-words] a question explains itself to someone who was not in the session: what it is about, and what each code or name is")
    p = fresh(project, tmp, "plain")
    pdir = os.path.join(p, "gtt-domain", "pending")
    os.makedirs(pdir, exist_ok=True)

    def pend(*args):
        proc = subprocess.run(["bash", ".gtt/scripts/gtt-pending.sh", *args], cwd=p, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env=dict(os.environ, GTT_NOW="2026-11-24T10:00:00Z"))
        return proc.returncode, proc.stdout + proc.stderr

    def ask(question, options, *extra, header="Storage"):
        args = ["ask", "--type", "money", "--header", header, "--question", question, "--why", "The backups cost money every month.", "--recommended", "1"]
        for o in options:
            args += ["--option", o]
        return pend(*args, *extra)

    OPTS = ["Cheap and slow | I pay less and wait longer to restore.", "Dear and fast | I pay more and restore at once."]
    CTX = "The app keeps a copy of every photo your inspectors take, and it has to live somewhere that costs money."
    rc, out = ask("Which storage do we use for the photo backups?", OPTS, "--apply")
    check(rc == 1 and "explain itself" in out and "--context" in out, "a question with no `In plain words` is refused, and the refusal says what to write", out)
    rc, out = ask("Which storage do we use for the photo backups?", OPTS, "--context", "Storage.", "--apply")
    check(rc == 1 and "--context" in out, "a context that says nothing (too short) is refused", out)
    q = "Which storage do we use for the photo backups?"
    rc, out = ask(q, OPTS, "--context", q, "--apply")
    check(rc == 1, "a context that only repeats the question is refused", out)
    rc, out = ask("Do we use b2 for the photo backups?", OPTS, "--context", CTX, "--apply")
    check(rc == 1 and "b2" in out and "--term" in out, "a code nobody explains (b2) is refused by name, with the way to explain it", out)
    rc, out = ask("Which storage do we use for the photo backups?", ["S3 | I use the big provider.", "Local disk | I use your server."], "--context", CTX, "--apply")
    check(rc == 1 and "S3" in out, "a code in an option is refused too", out)
    rc, out = ask("Do we use b2 for the photo backups?", OPTS, "--context", CTX, "--term", "b2 = Backblaze B2, a cloud service that stores files for a low monthly price", "--apply")
    text = open(os.path.join(pdir, "ASK-001.md"), encoding="utf-8").read() if rc == 0 else ""
    check(rc == 0 and "In plain words: " + CTX in text and "Terms: b2 = Backblaze B2" in text, "the same question passes when the code is explained in `Terms`, and the file carries both lines", out + text)
    rc, out = ask("Do we keep v1 of the backups on disk?", OPTS, "--context", CTX, "--apply", header="Backups v1")
    check(rc == 0, "a plain version word (v1) and an id (STORY-467) need no explanation", out)
    rc, out = ask("Which storage do we use for the invoices?", OPTS, "--context", CTX, "--term", "no equals sign here", "--apply")
    check(rc == 1 and "--term" in out, "a term without `=` is refused", out)
    rc, out = pend("list", "--json")
    rows = json.loads(out) if rc == 0 else []
    rows = rows if isinstance(rows, list) else rows.get("events", rows.get("all", []))
    first = next((r for r in rows if r.get("id") == "ASK-001"), {})
    check(first.get("context") == CTX and first.get("terms") == [{"term": "b2", "meaning": "Backblaze B2, a cloud service that stores files for a low monthly price"}],
          "the engine hands Sonar the context and the terms as data", json.dumps(first)[:400])
    write(os.path.join(pdir, "ASK-009.md"), "# ASK-009 · Old question?\n\nType: money · Topic: t · Blocks: nothing · Created: 2026-11-01\nWhy it matters: w\n1. a (recommended)\n   x\n2. b\n   y\n3. Something else: write it in «Answer»\n4. Talk about it in the chat: say «let's talk»\nUntil you answer: option 1.\n\nAnswer:\n")
    rc, out = pend("check")
    check("ASK-009" in out and "PEN-10" in out and "ASK-001.md: ok" in out, "an event written before this rule is told once (PEN-10), never blocked; the new ones are ok", out)
    # a question can cite the words of the governed document it comes from: checked, kept, handed to Sonar, and told if the document changes
    DOC = "gtt-domain/context/constraints.md"
    WORDS = "Hard limits this solution must respect"
    CQ = "Do we store the photo backups outside the country?"
    rc, out = ask(CQ, OPTS, "--context", CTX, "--cite", f"{DOC}#Platform | words the document never says", "--apply", header="Backups abroad")
    check(rc == 1 and "--cite" in out and "not in the document" in out, "a citation whose words are not in the document is refused", out)
    rc, out = ask(CQ, OPTS, "--context", CTX, "--cite", "AGENTS.md | The human decides; you prepare.", "--apply", header="Backups abroad")
    check(rc == 1 and "not a project document" in out, "a citation of a file that is not a project document is refused", out)
    rc, out = ask(CQ, OPTS, "--context", CTX, "--cite", f"{DOC}#Platform", "--apply", header="Backups abroad")
    check(rc == 1 and "--cite" in out and "exact words" in out, "a citation with no words is refused, and says the shape", out)
    rc, out = ask(CQ, OPTS, "--context", CTX, "--cite", f"{DOC}#Platform | {WORDS}", "--cite", f"{DOC} | a", "--cite", f"{DOC} | {WORDS}", "--apply", header="Backups abroad")
    check(rc == 1 and "at most 2" in out, "more citations than the limit are refused", out)
    rc, out = ask(CQ, OPTS, "--context", CTX, "--cite", f"{DOC}#Platform | **{WORDS}**", "--apply", header="Backups abroad")
    cited = next((open(os.path.join(pdir, n), encoding="utf-8").read() for n in sorted(os.listdir(pdir)) if n.endswith(".md") and CQ in open(os.path.join(pdir, n), encoding="utf-8").read()), "")
    check(rc == 0 and f"Sources: {DOC}#Platform «{WORDS}»" in cited, "a citation that holds is written with its document, its section and its words (markdown emphasis does not matter)", out + cited)
    rc, out = pend("list", "--json")
    rows = json.loads(out) if rc == 0 else []
    rows = rows if isinstance(rows, list) else rows.get("events", rows.get("all", []))
    row = next((r for r in rows if r.get("title") == CQ), {})
    check(row.get("cites") == [{"path": DOC, "anchor": "Platform", "quote": WORDS}], "the engine hands Sonar the citation as data", json.dumps(row)[:300])
    rc, out = pend("check")
    check("PEN-11" not in out, "a citation that still holds raises nothing", out)
    original = open(os.path.join(p, DOC), encoding="utf-8").read()
    write(os.path.join(p, DOC), original.replace(WORDS, "Limits"))
    rc, out = pend("check")
    check("PEN-11" in out and "no longer holds" in out, "when the document changes and the words are gone the question is told (PEN-11), never blocked", out)
    write(os.path.join(p, DOC), original)


def parse_answered(path):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
    import gtt_pending
    cwd = os.getcwd()
    try:
        os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(path)))))
        return gtt_pending.parse(path, gtt_pending.contract())["answered"]
    finally:
        os.chdir(cwd)


def next_free(pdir):
    return int(open(os.path.join(pdir, ".seq"), encoding="utf-8").read().strip()) + 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default=".")
    parser.add_argument("--keep", action="store_true")
    parser.add_argument("--only", nargs="+", metavar="SCENARIO", help="run only these scenarios (by function name) while iterating")
    args = parser.parse_args()
    project = os.path.abspath(args.project)
    tmp = tempfile.mkdtemp(prefix="gtt-bootstrap-acceptance-")
    try:
        for scenario in (release_identity, compatibility, profiles, developer_experience, ade, cursor_and_openhands, antigravity, questionnaire, elicitation_start, think_plan, sources, export_and_clean, recovery,
                         session_status_validation, fresh_host, any_ade_alone, protection_hooks, registry_safety, evolution, unsupported, guard_and_retrieval, backlog_model, observation, enforcement, continuity, design_sources, think_depth, method_governance, change_flow, freeze_validates, out_of_design, design_next_action, delivery_planning, skills_for_ades, simple_execution, nested_checkouts, human_handoff, pending_events, question_form, plain_words, delivery_visibility):
            if not args.only or scenario.__name__ in args.only:
                scenario(project, tmp)
    finally:
        if args.keep:
            print("kept:", tmp)
        else:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{COUNT - len(FAILS)}/{COUNT} checks held")
    if FAILS:
        print("FAILED:", "; ".join(FAILS))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
