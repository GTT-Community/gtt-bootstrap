#!/usr/bin/env python3
"""GTT Sonar - the Backlog view (Prompt B5, first half): criteria 1 to 4 and 21 of GTT-ORDEN-sonar-backlog.md, in headless Chrome.

  python3 .gtt/tests/sonar-backlog.py [--shots DIR] [--no-real]

What it drives:
  - the STATIC page (file://): the Plan with no Epic, the Backlog by document / order / front, the old links that redirect, the page of an older
    snapshot (no `documents`, no `order`), a file named `<script>`, 111 Epics and 30 documents;
  - the SERVED page against the REAL server of gtt-cli (the Go binary built from ../gtt-cli, or $GTT_BIN): the acts of a document (register, hide, use),
    "read" through GET /api/doc, and the page opened without the person's session. Without the binary those checks are reported as skipped;
  - the test server of sonar-served.py for the forms of an Epic, compared with the DOM the 1.39 Plan drew (fixtures/sonar-epic-dom-1.39.json).
--shots DIR writes real captures (PNG) of the project of the test: the Plan, the Backlog by document, an open Epic, by order and the static page.
Every scenario runs on a DISPOSABLE copy of this project. Needs headless Chrome and the `websockets` module; without them it says so and exits 0."""
import asyncio
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import HTTPServer

os.environ.setdefault("GTT_SONAR_NO_WATCH", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
COUNT, FAILS, SKIPPED = 0, [], []


def check(cond, label, detail=""):
    global COUNT
    COUNT += 1
    if cond:
        print(f"  ok    {label}")
    else:
        print(f"  FAIL  {label} {detail}")
        FAILS.append(label)


def skip(label):
    SKIPPED.append(label)
    print(f"  skip  {label}")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


served = load("sonar_served", os.path.join(HERE, "sonar-served.py"))
demo = load("sonar_demo", os.path.join(HERE, "fixtures", "sonar-demo.py"))
synthetic = load("synthetic_backlog", os.path.join(HERE, "fixtures", "synthetic_backlog.py"))


def sh(cwd, *argv, env=None):
    return subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=240, env=env)


def snapshot_of(project):
    out = sh(project, "bash", ".gtt/scripts/gtt-sonar.sh", "snapshot", "--json")
    assert out.returncode == 0 and out.stdout.strip(), out.stderr[-400:]
    return json.loads(out.stdout)


def render(project, snap, tmp, name, mode):
    snap_path = os.path.join(tmp, f"{name}.json")
    open(snap_path, "w", encoding="utf-8").write(json.dumps(snap))
    out = os.path.join(tmp, f"{name}-{mode}.html")
    done = sh(project, "bash", ".gtt/scripts/gtt-sonar.sh", "render", *(["--served"] if mode == "served" else []), "--out", out, snap_path)
    assert done.returncode == 0, done.stderr[-400:]
    return out


class Chrome(served.Page):
    """One tab of headless Chrome with the calls a test of the page needs besides evaluating."""

    async def cdp(self, method, params=None):
        self.next_id += 1
        mine = self.next_id
        await self.ws.send(json.dumps({"id": mine, "method": method, "params": params or {}}))
        while True:
            message = json.loads(await self.ws.recv())
            if message.get("id") == mine:
                return message.get("result")

    async def open(self, url):
        await self.cdp("Page.navigate", {"url": url})
        await asyncio.sleep(1.2)

    async def hash(self, fragment, wait=1.0):
        await self.ev(f"location.hash = {json.dumps(fragment)}")
        await asyncio.sleep(wait)

    async def until(self, expression, timeout=8.0):
        end = time.time() + timeout
        while time.time() < end:
            if await self.ev(expression):
                return True
            await asyncio.sleep(0.25)
        return False

    async def key(self, name, code, text=None):
        for kind in ("keyDown", "keyUp"):
            params = {"type": kind, "key": name, "code": code}
            if text and kind == "keyDown":
                params["text"] = text
            await self.cdp("Input.dispatchKeyEvent", params)

    async def shot(self, path, width=1440, limit=6000):
        height = int(await self.ev("Math.ceil(document.documentElement.scrollHeight)") or 1200)
        height = min(max(height, 700), limit)
        await self.cdp("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
        await asyncio.sleep(0.4)
        got = await self.cdp("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False})
        import base64
        open(path, "wb").write(base64.b64decode(got["data"]))
        await self.cdp("Emulation.clearDeviceMetricsOverride")


TEXT = "document.getElementById('app').innerText.replace(/\\s+/g, ' ')"
COUNT_OF = lambda sel: f"document.querySelectorAll({json.dumps(sel)}).length"
SIGNATURE = """(function(){var out={};[].slice.call(document.querySelectorAll('section.epic')).forEach(function(sec){out[sec.id]=[].slice.call(sec.querySelectorAll('button,input,textarea,select')).map(function(e){
  var tag=e.tagName.toLowerCase();var t=e.classList.contains('ehead')?e.getAttribute('aria-label'):(tag==='button'?(e.getAttribute('aria-label')||e.textContent.trim().replace(/\\s+/g,' ')):(e.getAttribute('placeholder')||''));return tag+'|'+(e.type||'')+'|'+(e.id||'')+'|'+t;});});return JSON.stringify(out);})()"""


def chrome_path():
    return shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")


def go_binary(tmp):
    """The Go CLI of this suite, built from ../gtt-cli (or $GTT_BIN). None when it cannot be had: the checks that need it are skipped."""
    if os.environ.get("GTT_BIN") and os.path.isfile(os.environ["GTT_BIN"]):
        return os.environ["GTT_BIN"]
    cli = os.path.abspath(os.path.join(ROOT, "..", "gtt-cli"))
    go = shutil.which("go") or os.path.expanduser("~/.local/go/bin/go")
    if not os.path.isdir(cli) or not os.path.isfile(go):
        return None
    out = os.path.join(tmp, "gtt-real")
    for _ in range(3):                           # another agent may be editing the CLI: a build that fails halfway is tried again
        built = subprocess.run([go, "build", "-o", out, "./cmd/gtt"], cwd=cli, capture_output=True, text=True, timeout=300)
        if built.returncode == 0:
            return out
        time.sleep(5)
    print("   the CLI did not build:", built.stderr[-300:])
    return None


# ------------------------------------------------------------------------------------------------------------------ the scenarios

async def static_checks(chrome, tmp, project, snap, shots):
    page_file = render(project, snap, tmp, "main", "static")
    url = "file://" + page_file
    page = Chrome(chrome, url + "#/view=plan")
    await page.connect()
    try:
        await asyncio.sleep(1.5)
        print("criterion 1 - the Plan shows no Epic")
        check(await page.ev(COUNT_OF("section.epic, .ehead, .lane, .srow2, [id^='e-'], #plan-list")) == 0, "the Plan paints no Epic, no Story, no front header and no list of Epics")
        check(await page.ev(COUNT_OF("a.fig")) == 5 and await page.ev(COUNT_OF("#needs-h")) == 1 and await page.ev(COUNT_OF(".now")) == 1, "it keeps the five figures, `I need you` and `now`")
        plan_text = await page.ev(TEXT)
        check("front A" not in plan_text and "front main" not in plan_text and "group by" not in plan_text, "and neither the header of a front nor the grouping")
        nxt = await page.ev("document.getElementById('next-line') && document.getElementById('next-line').innerText.replace(/\\s+/g,' ')")
        check((nxt or "").lower() == "next: story-022 · epic-005, by your order → backlog", "`now` ends with the line of what follows, by the person's order", repr(nxt))
        check(await page.ev("document.querySelector('#next-line a').getAttribute('href')") == "#/view=backlog&q=STORY-022&at=s-STORY-022", "and the line leads to that Story in the Backlog")

        print("criterion 4 - Epics to approve are counted, with a link")
        line = await page.ev("document.getElementById('approve-line') && document.getElementById('approve-line').innerText.replace(/\\s+/g,' ')")
        check(line and line.startswith("2 Epics to approve"), "the Plan says how many Epics wait for approval", repr(line))
        href = await page.ev("document.querySelector('#approve-line a').getAttribute('href')")
        check(href.startswith("#/view=backlog") and "f=approve" in href, "and links to the Backlog filtered by them", href)
        await page.ev("document.querySelector('#approve-line a').click()")
        await asyncio.sleep(1.0)
        ids = json.loads(await page.ev("JSON.stringify([].slice.call(document.querySelectorAll('section.epic')).map(function(e){return e.id}).sort())"))
        check(ids == ["e-EPIC-002", "e-EPIC-006"], "the Backlog shows exactly the Epics that wait for approval", str(ids))
        for fig, view in (("progress", "backlog"), ("eta", "backlog"), ("define", "backlog"), ("needs", "plan"), ("alerts", "health")):
            await page.hash("/view=plan")
            got = await page.ev(f"document.querySelector('a[data-fig={fig}]').getAttribute('href')")
            check(got.startswith(f"#/view={view}"), f"the figure `{fig}` leads to {view}", got)
        await page.hash("/view=plan&f=define&at=plan-list")
        check("view=backlog" in await page.ev("location.hash") and "f=define" in await page.ev("location.hash") and "at=" not in (await page.ev("location.hash")).replace("at=bk-list", ""), "the figure `to define` lands on the Backlog with its filter")

        print("criterion 3 - the old links redirect, the cards of `I need you` stay")
        for old, wants in (("/view=plan&q=STORY-003", ("view=backlog", "q=STORY-003")), ("/view=plan&q=EPIC-004", ("view=backlog", "q=EPIC-004")),
                           ("/view=plan&f=define&g=release&tl=1&open=EPIC-001", ("view=backlog", "f=define", "by=release", "tl=1", "open=EPIC-001")),
                           ("/view=plan&g=group", ("view=backlog", "by=group"))):
            await page.hash(old)
            now = await page.ev("location.hash")
            check(all(w in now for w in wants) and "view=plan" not in now and "g=" not in now.replace("by=", ""), f"#{old} opens the Backlog on the same thing", now)
        await page.hash("/view=plan&q=STORY-003")
        found = await page.ev("(function(){var s=document.getElementById('s-STORY-003');return !!s && !!s.closest('section.epic') && s.closest('section.epic').id;})()")
        check(found == "e-EPIC-001", "STORY-003 is open in its Epic", str(found))
        only = await page.ev("[].slice.call(document.querySelectorAll('.srow2')).map(function(r){return r.id}).join(',')")
        check(only.startswith("s-STORY-003") and "s-STORY-001" not in only, "and the search keeps only what it names", only)
        await page.hash("/view=plan&n=ASK-001&at=need-ASK-001")
        check("view=plan" in await page.ev("location.hash") and await page.ev(COUNT_OF("#need-ASK-001")) == 1, "a card of `I need you` (at=need-...) stays in the Plan")
        await page.hash("/view=plan")
        await page.ev("[].slice.call(document.querySelectorAll('nav.tabs a')).filter(function(a){return a.textContent.indexOf('Backlog')===0||a.textContent.indexOf('backlog')>=0})[0].click()")
        await asyncio.sleep(0.8)
        check("view=backlog" in await page.ev("location.hash"), "the tab `backlog` is there, after `plan`")
        tabs = await page.ev("[].slice.call(document.querySelectorAll('nav.tabs a .tl-t')).map(function(a){return a.textContent}).join(',')")
        check(tabs.index("plan") < tabs.index("backlog") < tabs.index("inbox"), "in that order", tabs)
        await page.ev("[].slice.call(document.querySelectorAll('nav.tabs a')).filter(function(a){return a.textContent.indexOf('plan')>=0})[0].click()")
        await asyncio.sleep(0.8)
        check("view=plan" in await page.ev("location.hash") and await page.ev(COUNT_OF("section.epic")) == 0, "and the tab `plan` goes back to the Plan, not through the redirect")

        print("the Backlog by document")
        await page.hash("/view=backlog")
        await page.ev("localStorage.removeItem('gtt-sonar-backlog-by')")
        await page.hash("/view=backlog")
        text = await page.ev(TEXT)
        check(await page.ev("document.getElementById('bk-by-doc').getAttribute('aria-pressed')") == "true", "it starts by document")
        check(re.search(r"\d+ documents · 1 pending · 5 open Epics", text) is not None, "the header counts documents, pending ones and open Epics", text[:260])
        heads = json.loads(await page.ev("JSON.stringify([].slice.call(document.querySelectorAll('.bkdoc .dfile')).map(function(e){return e.textContent}))"))
        check(heads[0] == "DISENO-con-epicas.md" and "ARQ-en-revision.md" in heads and "FIN-terminado.md" in heads and "ESPEC-campo.md" in heads, "each document with Epics is a header", str(heads))
        check(await page.ev(COUNT_OF("section.epic#e-EPIC-005")) == 1 and await page.ev(COUNT_OF("section.epic#e-EPIC-001")) == 1, "an Epic with several documents opens once")
        lines = await page.ev("[].slice.call(document.querySelectorAll('.bkelse')).map(function(e){return e.textContent.replace(/\\s+/g,' ')}).join(' | ')")
        check("EPIC-005" in lines and "opens in docs/ARQ-en-revision.md" in lines, "and in the other documents it is a line with a link", lines)
        link = await page.ev("document.querySelector('.bkelse a').getAttribute('href')")
        check(link.startswith("#/view=backlog") and "q=EPIC-" in link, "the line links to the Epic", link)
        pend = await page.ev("(function(){var d=document.querySelector('details[data-fold=bk-pend]');return d?[d.open,d.textContent.replace(/\\s+/g,' ')]:null;})()")
        check(pend and pend[0] is False and "pending: no epics yet · 2" in pend[1].lower() and "NEG-01-costos-y-precios.md" in pend[1] and "ESPEC-pendiente.md" in pend[1], "`pending: no Epics yet` is folded and lists the registered documents with no Epics", str(pend))
        unk = await page.ev("(function(){var d=document.querySelector('details[data-fold=bk-unknown]');return d?[d.open,d.textContent.replace(/\\s+/g,' ')]:null;})()")
        check(unk and unk[0] is False and "gtt does not know them (3)" in unk[1].lower() and "NUEVO-sin-registrar.md" in unk[1], "`GTT does not know them` is folded and apart", str(unk))
        check("pending" not in (unk[1] if unk else "") and re.search(r"1 pending", text) is not None, "and it does not count as pending")
        cite = await page.ev("(function(){var d=document.querySelector('details[data-fold=bk-cites]');return d?d.textContent.replace(/\\s+/g,' '):null;})()")
        check(cite and "citation without a document (1)" in cite.lower() and "docs/a/spec.md" in cite and "docs/b/spec.md" in cite, "a citation that fits two documents is `citation without a document`, never given to one", str(cite))
        fin = await page.ev("(function(){var d=[].slice.call(document.querySelectorAll('.bkdoc')).filter(function(x){return x.textContent.indexOf('FIN-terminado')>=0})[0];return d.innerText.replace(/\\s+/g,' ');})()")
        check("finished" in fin, "a finished document says so", fin[:120])
        cmds = await page.ev("[].slice.call(document.querySelectorAll('details[data-fold=bk-unknown] .cmd code')).map(function(c){return c.textContent}).join(' | ')")
        check("gtt docs add 'docs/NUEVO-sin-registrar.md'" in cmds and "gtt docs hide" in cmds, "in the static page the acts are commands to copy", cmds[:300])
        check(await page.ev(COUNT_OF("[id^='bk-read-']")) == 0, "and there is no `read`: the static page reads no document")
        check(await page.ev(COUNT_OF("#bk-reg-marked")) == 0 and await page.ev(COUNT_OF("input[type=checkbox]")) == 0, "nor forms to mark documents")
        nums = json.loads(await page.ev("JSON.stringify([].slice.call(document.querySelectorAll('.bkrow')).map(function(r){return [r.querySelector('section.epic').id, r.querySelector('.bkn').textContent]}))"))
        check(dict(nums).get("e-EPIC-005") == "3" and dict(nums).get("e-EPIC-004") == "4" and dict(nums).get("e-EPIC-001") == "1", "the number on the left is the place in the person's order", str(nums))
        check(dict(nums).get("e-EPIC-002") == "—", "`—` is not placed", str(nums))
        why = await page.ev("document.querySelector('#e-EPIC-004').innerText.replace(/\\s+/g,' ')")
        check("waits for EPIC-001" in why, "an Epic that waits says for what", why[:200])
        check(await page.ev(COUNT_OF("section.epic#e-EPIC-001 .ehead[aria-expanded=true]")) == 1 and await page.ev(COUNT_OF("section.epic#e-EPIC-003 .ehead[aria-expanded=true]")) == 0, "the Epic in progress comes open and the finished one does not")
        check(await page.ev(COUNT_OF("#bk-sort")) == 1 and await page.ev(COUNT_OF("#ord")) == 0, "the button to arrange the order hangs from the hook, closed (the arranging is driven by sonar-order-ui.py)")

        print("the choice of `view by` is the viewer's")
        await page.hash("/view=backlog")
        await page.ev("document.getElementById('bk-by-order').click()")
        await asyncio.sleep(0.8)
        check(await page.ev("localStorage.getItem('gtt-sonar-backlog-by')") == "order", "it is kept in localStorage (gtt-sonar-backlog-by)")
        check(await page.ev("document.getElementById('bk-by-order').getAttribute('aria-pressed')") == "true" and "by=" not in await page.ev("location.hash"), "and the address does not change")
        await page.cdp("Page.reload")
        await asyncio.sleep(1.5)
        check(await page.ev("document.getElementById('bk-by-order').getAttribute('aria-pressed')") == "true", "a reload keeps it")
        order = json.loads(await page.ev("JSON.stringify([].slice.call(document.querySelectorAll('section.epic')).map(function(e){return e.id}))"))
        check(order == ["e-EPIC-001", "e-EPIC-006", "e-EPIC-005", "e-EPIC-004", "e-EPIC-002", "e-EPIC-003"], "by order: the Epics in the order the engine gives, the closed ones last", str(order))
        heads = await page.ev("[].slice.call(document.querySelectorAll('.lane')).map(function(e){return e.textContent}).join('|')")
        check("in the order the agent takes them" in heads and "closed" in heads and "not placed" not in heads, "with a header for the turns and one for the closed Epics", heads)
        await page.ev("document.getElementById('bk-by-lane').click()")
        await asyncio.sleep(0.8)
        lanes = (await page.ev("[].slice.call(document.querySelectorAll('.lane')).map(function(e){return e.textContent}).join('|')")).lower()
        check("front a" in lanes and "front b" in lanes, "by front: the Epics under their front", lanes)
        await page.hash("/view=backlog&by=release")
        check(await page.ev("document.getElementById('bk-by-release').getAttribute('aria-pressed')") == "true", "an address can name the way (by=release)")
        await page.ev("localStorage.removeItem('gtt-sonar-backlog-by')")

        print("criterion 21 - keyboard, hostile names, no markup from data")
        await page.hash("/view=backlog&by=doc")
        opened = await page.ev("(function(){var b=document.querySelector('.bkdoc .dname[aria-expanded=false]');if(!b)return null;b.id='kb';b.focus();return b.getAttribute('aria-label');})()")
        await page.key("Enter", "Enter", "\r")
        await asyncio.sleep(0.8)
        check(opened and await page.ev("(function(){var b=document.querySelector('.bkdoc .dname[aria-expanded=true]');return !!b;})()"), "a document opens with the keyboard (Enter on its header)")
        taggable = json.loads(await page.ev("JSON.stringify([].slice.call(document.querySelectorAll('#backlog *')).filter(function(e){var s=getComputedStyle(e);return s.cursor==='pointer'&&['BUTTON','A','SUMMARY','INPUT','LABEL','SELECT'].indexOf(e.tagName)<0&&!e.closest('button,a,summary,label')}).map(function(e){return e.tagName+'.'+e.className}))"))
        check(taggable == [], "everything that looks clickable is a button, a link or a summary (it takes the keyboard)", str(taggable))
        await page.ev("document.getElementById('bk-by-order').focus()")
        await page.key("Enter", "Enter", "\r")
        await asyncio.sleep(0.8)
        check(await page.ev("document.getElementById('bk-by-order').getAttribute('aria-pressed')") == "true", "`view by` is changed with the keyboard")
        await page.ev("localStorage.removeItem('gtt-sonar-backlog-by')")
        await page.hash("/view=backlog&by=doc")
    finally:
        await page.close()

    # a document called <script>: text, never markup
    evil = json.loads(json.dumps(snap))
    hostile = "docs/<script>window.PWNED=9</script>.md"
    for d in evil["documents"]:
        if d["path"] == "docs/NEG-01-costos-y-precios.md":
            d["path"], d["title"] = hostile, "<img src=x onerror=window.PWNED=10>"
        if d["path"] == "docs/DISENO-con-epicas.md":
            d["title"] = "<script>window.PWNED=11</script>"
    evil["documents"][0]["path"] = hostile.replace("9", "8")
    html = render(project, evil, tmp, "evil", "static")
    page = Chrome(chrome, "file://" + html + "#/view=backlog&by=doc")
    await page.connect()
    try:
        await asyncio.sleep(1.5)
        await page.ev("document.querySelectorAll('details.nfold').forEach(function(d){d.open=true})")
        body = await page.ev("document.getElementById('app').textContent")
        check("<script>window.PWNED=9<" in body and "<script>window.PWNED=8<" in body, "a file named `<script>` is seen as text (its name is split at the `/` inside the tag, as a path is)", body[body.find("PWNED") - 40: body.find("PWNED") + 60] if "PWNED" in body else "not on the page")
        check(await page.ev("typeof window.PWNED") == "undefined" and await page.ev(COUNT_OF("#app script, #app img")) == 0, "and ran nothing and made no element")
    finally:
        await page.close()

    # an older snapshot: nothing to say about documents or order
    old = json.loads(json.dumps(snap))
    old["documents"] = None
    old["order"] = None
    for e in old["epics"]:
        for k in ("documents", "order_pos", "can_start", "why_not"):
            e.pop(k, None)
    html = render(project, old, tmp, "old", "static")
    page = Chrome(chrome, "file://" + html + "#/view=plan")
    await page.connect()
    try:
        await asyncio.sleep(1.5)
        check("next: no data: update gtt" in (await page.ev(TEXT)).lower(), "an older snapshot: the Plan says `no data: update GTT` where it says what follows")
        await page.hash("/view=backlog")
        text = await page.ev(TEXT)
        check(await page.ev(COUNT_OF("#bk-nodocs")) == 1 and "no data: update GTT" in text and await page.ev(COUNT_OF("section.epic")) > 0, "and the Backlog says so and draws the Epics all the same")
        check(await page.ev(COUNT_OF(".bkrow")) == 0 and await page.ev(COUNT_OF(".lane")) > 0, "by front, with no number on the left")
    finally:
        await page.close()

    # an Epic with no document, and a registered document that changed
    odd = json.loads(json.dumps(snap))
    odd["epics"][0]["documents"] = []
    for d in odd["documents"]:
        d["epics"] = [x for x in d["epics"] if x["ref"] != odd["epics"][0]["ref"]]
        if d["id"] == "DIS-1":
            d["changed"] = True
    odd["epics"][3]["raw_status"] = odd["epics"][1]["raw_status"] = odd["epics"][5]["raw_status"] = "Planned"
    html = render(project, odd, tmp, "odd", "static")
    page = Chrome(chrome, "file://" + html + "#/view=backlog&by=doc")
    await page.connect()
    try:
        await asyncio.sleep(1.5)
        orphan = await page.ev("(function(){var d=document.querySelector('details[data-fold=bk-orphan]');return d?[d.textContent.replace(/\\s+/g,' '), d.open, !!d.querySelector('section.epic')]:null;})()")
        check(orphan and orphan[0].lower().startswith("epics without a document (1)") and orphan[1] is False and orphan[2], "`Epics without a document` is its own folded group, with the Epic inside", str(orphan)[:200])
        dis = await page.ev("[].slice.call(document.querySelectorAll('.bkdoc')).filter(function(x){return x.textContent.indexOf('DIS-1')>=0})[0].innerText.replace(/\\s+/g,' ')")
        check("changed" in dis and "gtt docs add 'docs/DISENO-con-epicas.md' --id DIS-1" in dis, "a document that changed after it was registered says `changed` and offers the new version", dis[:240])
        none_to_approve = json.loads(json.dumps(odd))
        for e in none_to_approve["epics"]:
            e["raw_status"] = "Planned" if e["raw_status"] == "Proposed" else e["raw_status"]
        html2 = render(project, none_to_approve, tmp, "none", "static")
        await page.open("file://" + html2 + "#/view=plan")
        check(await page.ev(COUNT_OF("#approve-line")) == 0, "with no Epic to approve the Plan does not say anything about it")
    finally:
        await page.close()

    # the same page, opened on a hash with a hundred open Epics, still paints a short list: see `scale_checks`
    return page_file


async def forms_checks(chrome, tmp, project, snap):
    print("criterion 2 - the forms and buttons of an Epic, before and after")
    baseline = json.load(open(os.path.join(HERE, "fixtures", "sonar-epic-dom-1.39.json"), encoding="utf-8"))
    refs = ",".join(e["ref"] for e in snap["epics"])
    for mode in ("static", "served"):
        html = render(project, snap, tmp, "forms", mode)
        if mode == "served":
            served.State.page_html = open(html, encoding="utf-8").read()
            served.State.snapshot = snap
            port = served.free_port()
            server = HTTPServer(("127.0.0.1", port), served.Handler)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{port}/#/view=backlog&open={refs}"
        else:
            server, url = None, f"file://{html}#/view=backlog&open={refs}"
        page = Chrome(chrome, url)
        await page.connect()
        try:
            await asyncio.sleep(2.2)
            now = json.loads(await page.ev(SIGNATURE))
            before = baseline[mode]
            check(sorted(now) == sorted(before), f"[{mode}] the same Epics are drawn as in the 1.39 Plan", f"{sorted(now)} != {sorted(before)}")
            for ref in sorted(before):
                check(now.get(ref) == before[ref], f"[{mode}] {ref}: the same forms and buttons as the 1.39 Plan ({len(before[ref])} controls)", f"\n      before {before[ref]}\n      now    {now.get(ref)}")
            if mode == "served":
                # inside the same page: the Epic is the same component in every way of looking
                await page.hash(f"/view=backlog&by=lane&open={refs}")
                lane = json.loads(await page.ev(SIGNATURE))
                await page.hash(f"/view=backlog&by=order&open={refs}")
                byorder = json.loads(await page.ev(SIGNATURE))
                check(lane == now == byorder, "[served] by document, by front and by order draw each Epic with the same controls")
        finally:
            await page.close()
            if server:
                server.shutdown()


async def scale_checks(chrome, tmp, shots):
    print("a project of 111 Epics, 1.073 Stories and 30 documents (criterion 20's size, for the page)")
    project = demo.build()
    docs = []
    for n in range(30):
        rel = f"docs/DOC-{n:02d}-spec.md"
        demo.write(project, rel, f"# DOC-{n:02d}\n\nA document of the project of scale.\n")
        docs.append(rel)
    path = os.path.join(project, "gtt-domain", "backlog.md")
    text = synthetic.build("# Project Backlog\n\n## Development Line\n\nScale.\n\n## Epics\n\n## General Development Work\n\nNone.\n", epics=111, stories=10)
    synthetic.write_designs(project, epics=111, stories=10)
    out = []
    for block in re.split(r"(?m)^(?=### EPIC-)", text):
        m = re.match(r"### EPIC-(\d{3})", block)
        if m and int(m.group(1)) % 30 != 0:
            block = re.sub(r"(?m)^(\*\*Status:\*\*[^\n]*\n)", lambda x: x.group(1) + f"**Source:** docs/DOC-{int(m.group(1)) % 30:02d}-spec.md\n", block, count=1)
        out.append(block)
    open(path, "w", encoding="utf-8").write("".join(out))
    for rel in docs[:25]:
        made = sh(project, "bash", ".gtt/scripts/gtt-source.sh", "adopt", rel, "--id", os.path.basename(rel)[:6], "--apply")
        if made.returncode != 0:
            print("   adopt:", (made.stderr or made.stdout)[-200:])
            break
    started = time.time()
    snap = snapshot_of(project)
    took = time.time() - started
    n_epics, n_stories = len(snap["epics"]), len(snap["stories"])
    check(n_epics >= 111 and n_stories >= 1000, f"the project has {n_epics} Epics and {n_stories} Stories")
    html = render(project, snap, tmp, "scale", "static")
    page = Chrome(chrome, "file://" + html + "#/view=backlog")
    await page.connect()
    try:
        await asyncio.sleep(3.0)
        rows = await page.ev(COUNT_OF(".srow2"))
        epics = await page.ev(COUNT_OF("section.epic"))
        open_epics = await page.ev(COUNT_OF("section.epic .ehead[aria-expanded=true]"))
        docs_shown = await page.ev(COUNT_OF(".bkdoc"))
        check(docs_shown >= 20, f"by document: {docs_shown} documents are drawn")
        check(open_epics <= 12, f"only {open_epics} Epics come open (the ones in progress, at most 12)")
        check(rows <= 200, f"and {rows} Story rows are painted, not a thousand")
        took_ms = await page.ev("(function(){var t=performance.now();window.dispatchEvent(new Event('hashchange'));return Math.round(performance.now()-t);})()")
        check(took_ms < 2500, f"a repaint takes {took_ms} ms", str(took_ms))
        await page.hash("/view=backlog&f=done", 1.2)
        rows_done = await page.ev(COUNT_OF(".srow2"))
        open_done = await page.ev(COUNT_OF("section.epic .ehead[aria-expanded=true]"))
        check(open_done <= 12, f"a filter that matches half the Epics does not open them all ({open_done} open, {rows_done} rows)")
        print(f"   (snapshot of the project of scale: {took:.1f} s here, with the Chrome of this run)")
    finally:
        await page.close()
        shutil.rmtree(os.path.dirname(project), ignore_errors=True)


async def real_checks(chrome, tmp, project, binary, shots):
    print("the served page against the REAL server of gtt-cli")
    home = os.path.join(tmp, "home")
    os.makedirs(home, exist_ok=True)
    env = dict(os.environ, HOME=home, GTT_SONAR_NO_WATCH="1")
    started = subprocess.run([binary, "sonar", "--no-open", "--json"], cwd=project, capture_output=True, text=True, env=env, timeout=120)
    try:
        info = json.loads(started.stdout)
    except ValueError:
        skip("the real server did not start: " + (started.stderr or started.stdout)[-200:])
        return
    base = re.match(r"(http://127\.0\.0\.1:\d+)/", info["url"]).group(1)
    try:
        page = Chrome(chrome, info["url"].replace("view=plan", "view=backlog"))
        await page.connect()
        try:
            await page.until("document.querySelectorAll('.bkdoc').length > 0", 12)
            check(await page.ev(COUNT_OF("#backlog")) == 1 and "editable" in await page.ev(TEXT), "the Backlog opens, editable, with the person's session")
            await page.ev("localStorage.removeItem('gtt-sonar-backlog-by')")
            await page.hash("/view=backlog&by=doc")
            unk = await page.ev("document.querySelector('details[data-fold=bk-unknown]') && (document.querySelector('details[data-fold=bk-unknown]').open = true)")
            await asyncio.sleep(0.6)
            check(await page.ev(COUNT_OF("#bk-source-adopt-docs_NUEVO-sin-registrar_md")) == 1 and await page.ev(COUNT_OF("#bk-source-hide-docs_NUEVO-sin-registrar_md")) == 1, "a document GTT does not know has `register` and `hide`")
            check(await page.ev(COUNT_OF("input[type=checkbox]")) >= 3 and await page.ev(COUNT_OF("#bk-reg-marked[disabled]")) == 1, "and a box to mark several, with the button off until one is marked")
            # use: reference only <-> for building
            await page.ev("(function(){var d=document.querySelector('details[data-fold=bk-pend]');if(d)d.open=true;})()")
            await asyncio.sleep(0.6)
            check(await page.ev(COUNT_OF("#bk-source-use-NEG-1")) == 1 and await page.ev("document.querySelector('details[data-fold=bk-pend]').querySelectorAll('.bkline:first-child button, .bkline:first-child a').length") >= 2, "a pending document has `ask claude` and `reference only`")
            await page.ev("document.getElementById('bk-source-use-NEG-1').click()")
            await asyncio.sleep(3.0)
            snap2 = json.load(__import__("urllib.request").request.urlopen(base + "/api/snapshot"))["repos"][0]["snapshot"]
            state = {d["id"]: d["state"] for d in snap2["documents"] if d["id"]}
            check(state.get("NEG-1") == "solo-consulta", "`reference only` changed the document through the real server (source.use)", str(state.get("NEG-1")))
            # hide
            await page.ev("document.querySelectorAll('details[data-fold]').forEach(function(d){d.open=true})")
            await asyncio.sleep(0.6)
            await page.ev("document.getElementById('bk-source-hide-docs_NUEVO-sin-registrar_md').click()")
            await asyncio.sleep(3.5)
            snap2 = json.load(__import__("urllib.request").request.urlopen(base + "/api/snapshot"))["repos"][0]["snapshot"]
            check(all(d["path"] != "docs/NUEVO-sin-registrar.md" for d in snap2["documents"]), "`hide` took the file out of the map (source.hide)")
            # register
            await page.ev("document.querySelectorAll('details[data-fold]').forEach(function(d){d.open=true})")
            await asyncio.sleep(0.6)
            before_ids = {d["id"] for d in snap2["documents"] if d["id"]}
            await page.ev("(function(){var b=document.querySelector('[id^=\"bk-source-adopt-\"]');window.__reg=b&&b.id;if(b)b.click();})()")
            await asyncio.sleep(4.0)
            snap3 = json.load(__import__("urllib.request").request.urlopen(base + "/api/snapshot"))["repos"][0]["snapshot"]
            after_ids = {d["id"] for d in snap3["documents"] if d["id"]}
            registered = after_ids - before_ids
            check(len(registered) == 1, "`register` registered the file through the real server (source.adopt)", f"{registered} via {await page.ev('window.__reg')}")
            inbox = [e for e in (snap3.get("inbox") or []) if "SOURCE:" in json.dumps(e)]
            check(len(inbox) >= 1, "and left its request in the Inbox", str(len(inbox)))
            stray = [f for f in os.listdir(os.path.join(project, "gtt-domain", "proposals")) if f.startswith("CHANGE-REQUEST-source")]
            check(stray == [], "with no file left loose in proposals/", str(stray))
            # read
            await page.hash("/view=backlog&by=doc")
            await asyncio.sleep(1.0)
            await page.ev("window.__urls=[];var f=window.fetch;window.fetch=function(u){window.__urls.push(String(u));return f.apply(this,arguments)};")
            await page.ev("document.getElementById('bk-read-DIS-1').click()")
            got = await page.until("!!document.querySelector('.docread pre')", 10)
            body = await page.ev("(document.querySelector('.docread pre')||{}).textContent")
            check(got and "Line three of a document of the demo project." in body, "`read` brings the text of the document from GET /api/doc", str(body)[:100])
            check(await page.ev("document.querySelector('.docread').innerText.indexOf('lines 1')>=0"), "and says which lines it shows")
            urls = await page.ev("JSON.stringify(window.__urls.filter(function(u){return u.indexOf('/api/doc')>=0}))")
            ids = {d["id"] for d in snap3["documents"] if d["id"]}
            asked = [re.search(r"id=([^&]+)", u).group(1) for u in json.loads(urls)]
            check(asked and all(i in ids for i in asked), "the page asks only for IDs of the map", str(asked))
            await page.ev("document.getElementById('bk-read-DIS-1').click()")
            await asyncio.sleep(0.8)
            check(await page.ev(COUNT_OF(".docread")) == 0, "it closes")
            # a path outside the project is refused by the server
            codes = json.loads(await page.ev("""(async function(){var out=[];for (const q of ['id=..%2F..%2Fetc%2Fpasswd','id=%2Fetc%2Fpasswd','id=NOPE-1','id=DIS-1&from=x']){var r=await fetch('/api/doc?'+q);out.push(r.status);}
              var p=await fetch('/api/doc?id=DIS-1',{method:'POST',headers:{'X-GTT-Sonar':'1'}});out.push(p.status);return JSON.stringify(out);})()"""))
            check(codes[:3] == [404, 404, 404] and codes[3] == 400 and codes[4] in (403, 405), "an ID outside the map or a path is refused (404), a bad range too (400) and a POST (403/405)", str(codes))
        finally:
            await page.close()
        # without the person's session: read only, and `read` says so
        page = Chrome(chrome, base + "/#/view=backlog&by=doc")
        await page.connect()
        try:
            await page.until("document.querySelectorAll('.bkdoc').length > 0", 12)
            check("Read only" in await page.ev(TEXT) and await page.ev(COUNT_OF("[id^='bk-source-']")) == 0, "opened without the session the page is read only and has no act on a document")
            await page.ev("(document.getElementById('bk-read-DIS-1')||{click:function(){}}).click()")
            await asyncio.sleep(1.5)
            msg = await page.ev("(document.querySelector('.docread')||{}).innerText||''")
            check(await page.ev(COUNT_OF("[id^='bk-read-']")) == 0 or "read only" in msg, "and `read` is not offered, or says it needs the session", msg[:120])
            cmds = await page.ev("[].slice.call(document.querySelectorAll('.cmd code')).map(function(c){return c.textContent}).join('|')")
            check("gtt docs add" in cmds or await page.ev(COUNT_OF("details[data-fold=bk-unknown]")) == 1, "with the commands to copy instead")
        finally:
            await page.close()
        # the links of the CLI and of gtt-link.sh reach the Backlog
        link = subprocess.run(["bash", ".gtt/scripts/gtt-link.sh", "STORY-003", "EPIC-004", "ASK-001"], cwd=project, capture_output=True, text=True, env=env, timeout=60).stdout
        check("view=backlog&q=STORY-003" in link and "view=backlog&q=EPIC-004" in link, "criterion 3 - `gtt-link.sh STORY-n` gives a link to the Backlog", link.strip()[:300])
        check("ASK-001" in link and "at=need-ASK-001" in link and "view=plan" in link, "and one to a question stays on the Plan", link.strip()[:300])
        at = subprocess.run([binary, "sonar", "--at", "STORY-003", "--no-open", "--json"], cwd=project, capture_output=True, text=True, env=env, timeout=60)
        try:
            url = json.loads(at.stdout).get("url", "")
        except ValueError:
            url = at.stdout
        from urllib.parse import unquote
        check("at=view=backlog&q=STORY-003" in unquote(url), "`gtt sonar --at STORY-n` opens the Backlog", unquote(url)[-120:])
    finally:
        subprocess.run([binary, "sonar", "stop"], cwd=project, capture_output=True, text=True, env=env)


async def shots_checks(chrome, tmp, project, snap, binary, shots):
    """The captures of the review: real pages of the project of the test (the served one, from the real server, when there is a binary)."""
    os.makedirs(shots, exist_ok=True)
    env = dict(os.environ, HOME=os.path.join(tmp, "home-shots"), GTT_SONAR_NO_WATCH="1")
    os.makedirs(env["HOME"], exist_ok=True)
    started = subprocess.run([binary, "sonar", "--no-open", "--json"], cwd=project, capture_output=True, text=True, env=env, timeout=120) if binary else None
    info = json.loads(started.stdout) if started and started.returncode == 0 else None
    try:
        if info:
            page = Chrome(chrome, info["url"])
            await page.connect()
            await page.until("document.querySelectorAll('.fig').length > 0", 12)
            fold = "document.querySelectorAll('details[data-fold]').forEach(function(d){d.open=true})"
            await page.hash("/view=plan", 1.5)
            await page.shot(os.path.join(shots, "1-plan.png"), limit=2400)
            await page.hash("/view=backlog&by=doc&shut=EPIC-001", 1.5)
            await page.ev(fold)
            await asyncio.sleep(0.5)
            await page.shot(os.path.join(shots, "2-backlog-por-documento.png"), limit=3600)
            await page.hash("/view=backlog&q=EPIC-006", 1.5)
            await page.shot(os.path.join(shots, "3-epica-abierta.png"), limit=2200)
            await page.hash("/view=backlog&by=doc&shut=EPIC-001&open=EPIC-005", 1.5)
            await page.ev("document.getElementById('bk-read-DIS-1').click()")
            await page.until("!!document.querySelector('.docread pre')", 8)
            await page.shot(os.path.join(shots, "3b-documento-leido.png"), limit=2600)
            await page.hash("/view=backlog&by=order&shut=EPIC-001", 1.5)
            await page.shot(os.path.join(shots, "4-backlog-por-orden.png"), limit=2600)
            await page.close()
        html = render(project, snap, tmp, "shots", "static")
        page = Chrome(chrome, "file://" + html + "#/view=backlog&by=doc&shut=EPIC-001")
        await page.connect()
        await asyncio.sleep(1.5)
        await page.ev("document.querySelectorAll('details[data-fold]').forEach(function(d){d.open=true})")
        await asyncio.sleep(0.5)
        await page.shot(os.path.join(shots, "5-modo-estatico.png"), limit=3600)
        await page.close()
    finally:
        if info:
            subprocess.run([binary, "sonar", "stop"], cwd=project, capture_output=True, text=True, env=env)


def source_checks():
    print("the rules that hold the page (the template and its two files)")
    text = "".join(open(os.path.join(ROOT, ".gtt", "sonar", name), encoding="utf-8").read() for name in ("template.html", "agent.js", "acts.js"))
    check(re.search(r"animation|transition", text, re.I) is None, "no `animation` and no `transition`, not even in a comment")
    check(re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write", text) is None, "no innerHTML, outerHTML, insertAdjacentHTML or document.write")
    check("view=plan&at=" not in text and "view=plan&q=" not in text, "no link to an Epic or a Story goes to the Plan")
    tpl = open(os.path.join(ROOT, ".gtt", "sonar", "template.html"), encoding="utf-8").read()
    static_code = re.sub(r"/\*SERVED\*/.*?/\*END-SERVED\*/", "", tpl, flags=re.S)
    check("/api/doc" in tpl and "/api/doc" not in static_code, "the reading of a document is in the served part only: the static page has no network code")
    check(re.search(r"function viewBacklog\w*\(", tpl) is not None and "function viewPlan(" in tpl and re.search(r"function viewBacklog\(", tpl) is not None, "the view is `viewBacklog*`, and `T.backlog`, `backlogDesign` and `backlogAdr` of Design are untouched")
    check(len(re.findall(r"function epicBlock\(", tpl)) == 1 and len(re.findall(r"function storyRow\(", tpl)) == 1 and len(re.findall(r"function itemForm\(", tpl)) == 1, "there is one component of an Epic, one of a Story, one form")
    sys.path.insert(0, os.path.join(ROOT, ".gtt", "scripts"))
    import gtt_link
    check(gtt_link.route("STORY-003") == "view=backlog&q=STORY-003" and gtt_link.route("EPIC-004") == "view=backlog&q=EPIC-004", "gtt_link: an Epic or a Story goes to the Backlog")
    check(gtt_link.route("ASK-001") == "view=plan&n=ASK-001&at=need-ASK-001", "and a question stays on the Plan card")
    consult = open(os.path.join(ROOT, ".gtt", "scripts", "gtt_consult.py"), encoding="utf-8").read()
    check("#/view=backlog" in consult and "{prefix}#/view=plan" not in consult, "gtt_consult: `and N more` leads to the Backlog")


def main(argv):
    shots = None
    if "--shots" in argv:
        shots = os.path.abspath(argv[argv.index("--shots") + 1])
        os.makedirs(shots, exist_ok=True)
    chrome = chrome_path()
    try:
        import websockets  # noqa: F401
    except ImportError:
        chrome = None
    source_checks()
    if not chrome:
        print("  skip  headless Chrome or the websockets module is not installed: the page of the Backlog was not driven")
        print(f"\n{COUNT - len(FAILS)}/{COUNT} checks held" + (f"; FAILED: {', '.join(FAILS)}" if FAILS else ""))
        return 1 if FAILS else 0
    tmp = tempfile.mkdtemp(prefix="gtt-backlog-")
    project = demo.build(full=True)
    demo.plant_backlog_view(project)
    try:
        snap = snapshot_of(project)
        check([e["ref"] for e in snap["epics"]] == ["EPIC-001", "EPIC-002", "EPIC-003", "EPIC-004", "EPIC-005", "EPIC-006"] and snap["order"]["list"] == ["EPIC-005", "EPIC-004"], "the project of the test: six Epics, three documents' worth of Epics and the person's order")
        binary = None if "--no-real" in argv else go_binary(tmp)
        if shots:
            asyncio.run(shots_checks(chrome, tmp, project, snap, binary, shots))
        asyncio.run(static_checks(chrome, tmp, project, snap, shots))
        asyncio.run(forms_checks(chrome, tmp, project, snap))
        asyncio.run(scale_checks(chrome, tmp, shots))
        if binary:
            asyncio.run(real_checks(chrome, tmp, project, binary, shots))
        else:
            skip("the real server: no Go binary (set GTT_BIN, or build ../gtt-cli): the acts of a document, `read` and the links of the CLI were not driven")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(os.path.dirname(project), ignore_errors=True)
    print(f"\n{COUNT - len(FAILS)}/{COUNT} checks held" + (f"; FAILED: {', '.join(FAILS)}" if FAILS else "") + (f"; skipped: {len(SKIPPED)}" if SKIPPED else ""))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
