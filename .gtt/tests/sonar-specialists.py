#!/usr/bin/env python3
"""GTT Sonar - the Specialists view: the snapshot block, the page (headless Chrome when installed), hostile text as text, and the act's closed door.

Every scenario runs on a DISPOSABLE project built from the demo fixture.

  python .gtt/tests/sonar-specialists.py

Exit 0 = every check held, 1 = at least one failed.
"""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS, COUNT = [], 0
HOSTILE = '<img src=x onerror="window.PWNED=1"><script>window.PWNED=2</script>'


def check(cond, label, detail=""):
    global COUNT
    COUNT += 1
    print(("  ok    " if cond else "  FAIL  ") + label + ("" if cond else " " + str(detail)))
    if not cond:
        FAILS.append(label)


def sh(cwd, *argv):
    return subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=180)


def main():
    spec = importlib.util.spec_from_file_location("sonar_demo", os.path.join(HERE, "fixtures", "sonar-demo.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    tmp = tempfile.mkdtemp(prefix="gtt-sonar-spec-")
    try:
        p = mod.build()
        json.dump({"schema": 1, "primary": "claude", "participating": ["claude", "codex", "kiro"], "excluded": [], "installed": {}}, open(os.path.join(p, ".gtt", "ade.json"), "w"))
        spx = ".gtt/scripts/gtt-specialists.sh"
        print("before the specialists are built, the page has no view")
        snap = json.loads(sh(p, "bash", ".gtt/scripts/gtt-sonar.sh", "snapshot").stdout)
        check(snap.get("specialists") is None, "no specialists block until they are adopted")
        check(sh(p, "bash", spx, "build", "--apply").returncode == 0, "build")
        print("the snapshot")
        open(os.path.join(p, "d.md"), "w").write("Cita el archivo y la sección. " + HOSTILE + "\n")
        check(sh(p, "bash", spx, "propose", "inspector", "--file", "d.md", "--apply").returncode == 0, "a draft is staged")
        snap = json.loads(sh(p, "bash", ".gtt/scripts/gtt-sonar.sh", "snapshot").stdout)
        sp = snap.get("specialists")
        check(bool(sp) and len(sp["roles"]) == 6, "six roles in the snapshot")
        ins = [r for r in sp["roles"] if r["id"] == "inspector"][0]
        check(bool(ins["draft"]) and re.fullmatch(r"[0-9a-f]{64}", ins["draft"]["sha"] or "") is not None, "the draft comes with the sha of its dry run")
        check(all(r["draft"] is None for r in sp["roles"] if r["id"] != "inspector"), "only the role with a draft has one")
        check({a["id"] for a in sp["ades"]} == {"claude", "codex", "kiro"} and [a for a in sp["ades"] if a["id"] == "codex"][0]["restricts_tools"] is False,
              "each engine says whether it restricts tools (codex does not)")
        check(set(ins["base"]) == {"es", "en"} and ins["base"]["es"]["body"], "the base text is there in both languages")
        print("recording a verdict shows up by ref and goes stale when the work changes")
        need = json.loads(sh(p, "bash", spx, "need", "inspector", "STORY-002", "--json").stdout)
        rec = sh(p, "bash", spx, "record", "inspector", "STORY-002", "--verdict", "APPROVED", "--sha", need["sha"], "--apply")
        snap = json.loads(sh(p, "bash", ".gtt/scripts/gtt-sonar.sh", "snapshot").stdout)
        mine = (snap["specialists"]["by_ref"].get("STORY-002") or {}).get("inspector")
        check(rec.returncode == 0 and bool(mine) and mine["holds"] is True, "the verdict is listed and holds", rec.stderr[-200:])
        open(os.path.join(p, "new_work.txt"), "w").write("x\n")
        snap = json.loads(sh(p, "bash", ".gtt/scripts/gtt-sonar.sh", "snapshot").stdout)
        mine = (snap["specialists"]["by_ref"].get("STORY-002") or {}).get("inspector")
        check(bool(mine) and mine["holds"] is False, "after the work changes it is marked as of an earlier version")
        print("the page")
        chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
        made = sh(p, "bash", ".gtt/scripts/gtt-sonar.sh", "render")
        out = os.path.join(p, ".gtt", "local", "sonar.html")
        check(made.returncode == 0 and os.path.exists(out), "the page renders", made.stderr[-200:])
        if not chrome or not os.path.exists(out):
            print("  skip  headless Chrome not installed: the DOM checks were not run")
        else:
            dom = sh(p, chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=3000", "--dump-dom", f"file://{out}#/view=specialists").stdout
            body = dom.split('id="app"', 1)[-1].split("<script", 1)[0]
            check("Inspector" in body and "Challenger" in body or "Retador" in body, "the roles are on the page")
            check("&lt;img src=x" in dom, "the hostile text of the draft is text")
            check("<img" not in body and "<script" not in body, "and created no element")
            check("Apply to this project" not in body and "Aplicar a este proyecto" not in body, "a read-only page offers no apply button")
            check("especialistas" in dom.lower() or "specialists" in dom.lower(), "the tab is in the bar")
            check("APPROVED" in body and "undefined" not in body, "a recorded verdict is shown with the word the reviewer said, never `undefined`")
            check("How to use them" in body or "Cómo se usan" in body, "the page explains in four steps how they are used")
            check(body.count("Request review of") + body.count("Pedir revisión de") >= 6, "every reviewer has its request button, named with what it reviews")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{COUNT - len(FAILS)}/{COUNT} checks held")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
